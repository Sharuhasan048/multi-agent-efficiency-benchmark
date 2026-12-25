"""One-shot deterministic local runner (Phase 2). No persistent listener."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

from .adapters import AgyCliAdapter, BaseAdapter, CodexCliAdapter, FakeAdapter, ManualHandoffAdapter
from .models import (
    TaskState,
    atomic_write_json,
    empty_usage,
    load_and_validate_task,
    make_result,
    utc_now_iso,
)
from .security import SecurityError, check_no_unexpected_outputs
from .state_store import BridgeLayout, DuplicateClaimError, StateStore, UnknownOutcomeError


def _snapshot_tree(root: Path) -> dict[str, str]:
    """Hash files inside root excluding runtime channels/ and __pycache__/."""
    snap: dict[str, str] = {}
    skip_dirs = {"channels", "__pycache__", ".git"}
    for dirpath, dirnames, filenames in os_walk_filtered(root, skip_dirs):
        for fname in filenames:
            fpath = Path(dirpath) / fname
            rel = fpath.relative_to(root).as_posix()
            try:
                snap[rel] = hashlib.sha256(fpath.read_bytes()).hexdigest()
            except OSError:
                continue
    return snap


def os_walk_filtered(root: Path, skip_dirs: set[str]):
    import os

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        yield dirpath, dirnames, filenames


def get_adapter(target_agent: str, override: BaseAdapter | None = None) -> BaseAdapter:
    if override is not None:
        return override
    if target_agent == "fake":
        return FakeAdapter()
    if target_agent == "agy":
        return AgyCliAdapter()
    if target_agent == "codex":
        return CodexCliAdapter()
    if target_agent == "manual":
        return ManualHandoffAdapter()
    raise SecurityError(f"Unsupported target_agent: {target_agent!r}")


def execute_task_file(
    task_path: Path,
    workspace_root: Path,
    *,
    adapter_override: BaseAdapter | None = None,
    check_outputs: bool = True,
) -> dict[str, Any]:
    """Validate, claim, run one task once, enforce output boundaries, and publish result atomically."""
    layout = BridgeLayout(workspace_root)
    store = StateStore(layout)
    started_at = utc_now_iso()
    t0 = time.monotonic()

    try:
        task = load_and_validate_task(task_path, workspace_root)
    except SecurityError as exc:
        result = make_result(
            session_id="invalid",
            task_id=task_path.stem[:64] or "invalid",
            adapter="validator",
            status=TaskState.FAILED if "expired" not in str(exc).lower() else TaskState.EXPIRED,
            started_at=started_at,
            completed_at=utc_now_iso(),
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            exit_code=None,
            summary="Task rejected during strict validation.",
            verification_passed=False,
            verification_evidence=[str(exc)],
            error=str(exc),
        )
        return result

    try:
        store.claim_task(task)
    except (DuplicateClaimError, UnknownOutcomeError, SecurityError) as exc:
        state = TaskState.UNKNOWN_OUTCOME if isinstance(exc, UnknownOutcomeError) else TaskState.BLOCKED
        if isinstance(exc, SecurityError) and "expired" in str(exc).lower():
            state = TaskState.EXPIRED
        return make_result(
            session_id=task.session_id,
            task_id=task.task_id,
            adapter="state_store",
            status=state,
            started_at=started_at,
            completed_at=utc_now_iso(),
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            exit_code=None,
            summary=str(exc),
            verification_passed=False,
            verification_evidence=[type(exc).__name__],
            error=str(exc),
        )

    if store.is_cancel_requested(task.session_id, task.task_id):
        store.update_record(task.task_id, state=TaskState.CANCELLED, note="cancelled prior to adapter start")
        result = make_result(
            session_id=task.session_id,
            task_id=task.task_id,
            adapter="runner",
            status=TaskState.CANCELLED,
            started_at=started_at,
            completed_at=utc_now_iso(),
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            exit_code=None,
            summary="Task cancelled before execution started.",
            verification_passed=False,
            error="Cancelled",
        )
        store.write_result(task.task_id, result)
        return result

    before_snap = _snapshot_tree(workspace_root) if check_outputs else {}
    adapter = get_adapter(task.target_agent, override=adapter_override)
    store.update_record(task.task_id, state=TaskState.RUNNING, note=f"adapter={adapter.name}")

    try:
        result = adapter.execute(
            task,
            workspace_root,
            cancel_check=lambda: store.is_cancel_requested(task.session_id, task.task_id),
            on_start=lambda pid: store.update_record(task.task_id, state=TaskState.RUNNING, child_pid=pid),
        )
    except Exception as exc:
        # Outcome may be partial/unknown after an unexpected exception inside adapter.
        store.update_record(task.task_id, state=TaskState.UNKNOWN_OUTCOME, note=f"adapter exception: {exc}")
        result = make_result(
            session_id=task.session_id,
            task_id=task.task_id,
            adapter=adapter.name,
            status=TaskState.UNKNOWN_OUTCOME,
            started_at=started_at,
            completed_at=utc_now_iso(),
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            exit_code=None,
            summary="Adapter raised unexpected exception; marked UNKNOWN_OUTCOME (no auto-retry).",
            verification_passed=False,
            usage=empty_usage(),
            error=str(exc),
        )
        store.write_result(task.task_id, result)
        return result

    if check_outputs:
        after_snap = _snapshot_tree(workspace_root)
        unauthorized = check_no_unexpected_outputs(before_snap, after_snap, task.allowed_output_paths)
        changed = sorted(
            {p for p, h in after_snap.items() if before_snap.get(p) != h}
            | {p for p in before_snap if p not in after_snap}
        )
        result["changed_files"] = changed
        if unauthorized:
            result["status"] = TaskState.FAILED.value
            result["verification"]["passed"] = False
            result["verification"]["evidence"].append(f"unauthorized_changes={unauthorized}")
            result["error"] = f"Unauthorized file modifications outside allowed_output_paths: {unauthorized}"

    final_state = TaskState(result["status"])
    store.update_record(task.task_id, state=final_state)
    store.write_result(task.task_id, result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PAWM-free Codex-Antigravity one-shot local runner (Phase 2)")
    parser.add_argument("--workspace", required=True, help="Authorized workspace root path")
    parser.add_argument("--task", help="Path to validated task JSON file")
    parser.add_argument("--list-ready", action="store_true", help="List ready task files (zero model calls)")
    parser.add_argument("--recover", action="store_true", help="Recover stale CLAIMED/RUNNING records to UNKNOWN_OUTCOME")
    parser.add_argument("--create-session", help="Create a session with given ID")
    parser.add_argument("--duration", default="10m", help="Session duration preset (10m, 1h, 5h) or integer seconds")
    parser.add_argument("--cancel-session", help="Request cancellation for a session ID")
    parser.add_argument("--publish-task", help="Atomically publish a validated task JSON into channels/tasks/")
    args = parser.parse_args(argv)

    root = Path(args.workspace)
    layout = BridgeLayout(root)
    store = StateStore(layout)

    if args.create_session:
        dur: str | int = int(args.duration) if str(args.duration).isdigit() else args.duration
        doc = store.create_session(args.create_session, dur)
        print(json.dumps(doc, indent=2))
        return 0

    if args.cancel_session:
        marker = store.request_cancel(session_id=args.cancel_session)
        print(json.dumps({"cancelled": True, "marker": str(marker)}))
        return 0

    if args.recover:
        recovered = store.recover_stale_records()
        print(json.dumps({"recovered_count": len(recovered), "recovered": recovered}, indent=2))
        return 0

    if args.list_ready:
        files = [str(p) for p in store.list_ready_task_files()]
        print(json.dumps({"ready_count": len(files), "tasks": files, "model_calls": 0}, indent=2))
        return 0

    if args.publish_task:
        src = Path(args.publish_task)
        task = load_and_validate_task(src, root)
        dest = layout.tasks_dir / f"{task.task_id}.json"
        payload = dict(task.raw_dict)
        payload["authorization_sha256"] = task.authorization_sha256
        atomic_write_json(dest, payload)
        print(json.dumps({"published": str(dest), "task_id": task.task_id, "sha256": task.authorization_sha256}))
        return 0

    if args.task:
        result = execute_task_file(Path(args.task), root)
        print(json.dumps(result, indent=2))
        return 0 if result["status"] == TaskState.SUCCEEDED.value else 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
