"""Local filesystem state store: sessions, exclusive claims, records, and crash recovery."""

from __future__ import annotations

import errno
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .models import (
    SessionState,
    TaskEnvelope,
    TaskState,
    atomic_write_json,
    parse_iso_utc,
    resolve_session_duration,
    utc_now_iso,
)
from .security import SecurityError, validate_safe_id


class DuplicateClaimError(RuntimeError):
    """Raised when a task has already been claimed or executed."""


class UnknownOutcomeError(RuntimeError):
    """Raised when refusing to auto-retry a task whose previous outcome is unknown."""


def is_pid_alive(pid: int | None) -> bool:
    if pid is None or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong(0)
            ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
            if not ok:
                return False
            return exit_code.value == STILL_ACTIVE
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class BridgeLayout:
    """Separate local channels under an isolated bridge root."""

    def __init__(self, root: Path) -> None:
        self.root = Path(os.path.abspath(root))
        self.channels = self.root / "channels"
        self.tasks_dir = self.channels / "tasks"
        self.results_dir = self.channels / "results"
        self.clarifications_dir = self.channels / "clarifications"
        self.control_dir = self.channels / "control"
        self.state_dir = self.channels / "state"
        self.sessions_dir = self.state_dir / "sessions"
        self.claims_dir = self.state_dir / "claims"
        self.records_dir = self.state_dir / "records"

    def ensure_dirs(self) -> None:
        for d in (
            self.tasks_dir,
            self.results_dir,
            self.clarifications_dir,
            self.control_dir,
            self.sessions_dir,
            self.claims_dir,
            self.records_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


class StateStore:
    def __init__(self, layout: BridgeLayout) -> None:
        self.layout = layout
        self.layout.ensure_dirs()

    def _session_path(self, session_id: str) -> Path:
        validate_safe_id(session_id, "session_id")
        return self.layout.sessions_dir / f"{session_id}.json"

    def _claim_path(self, task_id: str) -> Path:
        validate_safe_id(task_id, "task_id")
        return self.layout.claims_dir / f"{task_id}.lock"

    def _record_path(self, task_id: str) -> Path:
        validate_safe_id(task_id, "task_id")
        return self.layout.records_dir / f"{task_id}.json"

    def create_session(
        self,
        session_id: str,
        duration: str | int,
        *,
        owner: str = "codex",
        max_handoffs: int = 3,
        activate: bool = True,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        validate_safe_id(session_id, "session_id")
        seconds = resolve_session_duration(duration)
        ref = now or datetime.now(timezone.utc)
        expires = ref + timedelta(seconds=seconds)
        state = SessionState.ACTIVE.value if activate else SessionState.CREATED.value
        doc = {
            "session_id": session_id,
            "owner": owner,
            "state": state,
            "created_at": ref.isoformat().replace("+00:00", "Z"),
            "expires_at": expires.isoformat().replace("+00:00", "Z"),
            "duration_sec": seconds,
            "max_handoffs": max_handoffs,
            "handoffs_used": 0,
            "updated_at": ref.isoformat().replace("+00:00", "Z"),
        }
        atomic_write_json(self._session_path(session_id), doc)
        return doc

    def get_session(self, session_id: str, *, now: datetime | None = None) -> dict[str, Any] | None:
        path = self._session_path(session_id)
        if not path.exists():
            return None
        doc = json.loads(path.read_text(encoding="utf-8"))
        ref = now or datetime.now(timezone.utc)
        if doc["state"] in (SessionState.CREATED.value, SessionState.ACTIVE.value):
            if ref >= parse_iso_utc(doc["expires_at"], "session.expires_at"):
                doc["state"] = SessionState.EXPIRED.value
                doc["updated_at"] = ref.isoformat().replace("+00:00", "Z")
                atomic_write_json(path, doc)
        return doc

    def set_session_state(self, session_id: str, state: SessionState) -> dict[str, Any]:
        doc = self.get_session(session_id)
        if doc is None:
            raise SecurityError(f"Unknown session_id: {session_id}")
        doc["state"] = state.value
        doc["updated_at"] = utc_now_iso()
        atomic_write_json(self._session_path(session_id), doc)
        return doc

    def request_cancel(self, *, session_id: str | None = None, task_id: str | None = None, reason: str = "requested") -> Path:
        if not session_id and not task_id:
            raise SecurityError("Must specify session_id or task_id for cancellation")
        if session_id:
            validate_safe_id(session_id, "session_id")
            marker = self.layout.control_dir / f"{session_id}.cancel"
            if self._session_path(session_id).exists():
                self.set_session_state(session_id, SessionState.CANCELLING)
        else:
            validate_safe_id(task_id or "", "task_id")
            marker = self.layout.control_dir / f"{task_id}.cancel"
        atomic_write_json(marker, {"reason": reason, "requested_at": utc_now_iso()})
        return marker

    def is_cancel_requested(self, session_id: str, task_id: str) -> bool:
        return (
            (self.layout.control_dir / f"{session_id}.cancel").exists()
            or (self.layout.control_dir / f"{task_id}.cancel").exists()
        )

    def get_record(self, task_id: str) -> dict[str, Any] | None:
        path = self._record_path(task_id)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def claim_task(self, task: TaskEnvelope, *, now: datetime | None = None) -> dict[str, Any]:
        """Atomically claim a task using O_CREAT|O_EXCL. Blocks duplicates and unknown outcomes."""
        ref = now or datetime.now(timezone.utc)
        existing = self.get_record(task.task_id)
        if existing is not None:
            if existing["state"] == TaskState.UNKNOWN_OUTCOME.value:
                raise UnknownOutcomeError(
                    f"Task {task.task_id} is in UNKNOWN_OUTCOME and cannot be retried automatically"
                )
            raise DuplicateClaimError(f"Task {task.task_id} already recorded with state={existing['state']}")

        # Verify session is active and not expired
        session = self.get_session(task.session_id, now=ref)
        if session is not None:
            if session["state"] == SessionState.EXPIRED.value:
                raise SecurityError(f"Session {task.session_id} is EXPIRED; refusing new task {task.task_id}")
            if session["state"] == SessionState.CANCELLING.value:
                raise SecurityError(f"Session {task.session_id} is CANCELLING; refusing new task {task.task_id}")
            if session["state"] != SessionState.ACTIVE.value:
                raise SecurityError(
                    f"Session {task.session_id} is in state {session['state']}; must be ACTIVE"
                )
            if task.handoff_index > int(session.get("max_handoffs", task.max_handoffs)):
                raise SecurityError(
                    f"Task handoff_index {task.handoff_index} exceeds session max_handoffs {session['max_handoffs']}"
                )

        claim_path = self._claim_path(task.task_id)
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        try:
            fd = os.open(claim_path, flags, 0o600)
        except OSError as exc:
            if exc.errno == errno.EEXIST:
                raise DuplicateClaimError(f"Task {task.task_id} is already claimed by another worker") from exc
            raise

        claim_payload = {
            "task_id": task.task_id,
            "session_id": task.session_id,
            "authorization_sha256": task.authorization_sha256,
            "claimer_pid": os.getpid(),
            "claimed_at": ref.isoformat().replace("+00:00", "Z"),
        }
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(claim_payload, fh)
                fh.flush()
                os.fsync(fh.fileno())
        except Exception:
            try:
                claim_path.unlink()
            except OSError:
                pass
            raise

        record = {
            "task_id": task.task_id,
            "session_id": task.session_id,
            "state": TaskState.CLAIMED.value,
            "authorization_sha256": task.authorization_sha256,
            "claimer_pid": os.getpid(),
            "child_pid": None,
            "attempt": task.retry_count + 1,
            "updated_at": ref.isoformat().replace("+00:00", "Z"),
            "notes": [],
        }
        atomic_write_json(self._record_path(task.task_id), record)
        return record

    def update_record(
        self,
        task_id: str,
        *,
        state: TaskState,
        child_pid: int | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        record = self.get_record(task_id)
        if record is None:
            raise SecurityError(f"Missing execution record for task {task_id}")
        record["state"] = state.value
        if child_pid is not None:
            record["child_pid"] = child_pid
        if note:
            record.setdefault("notes", []).append(note)
        record["updated_at"] = utc_now_iso()
        atomic_write_json(self._record_path(task_id), record)
        return record

    def reconcile_task(self, task_id: str, new_state: TaskState, note: str) -> dict[str, Any]:
        """Explicit human/Codex reconciliation for UNKNOWN_OUTCOME tasks."""
        record = self.get_record(task_id)
        if record is None:
            raise SecurityError(f"Unknown task_id: {task_id}")
        if new_state not in (TaskState.FAILED, TaskState.CANCELLED, TaskState.SUCCEEDED):
            raise SecurityError(f"Invalid reconciliation target state: {new_state}")
        return self.update_record(task_id, state=new_state, note=f"reconciled: {note}")

    def recover_stale_records(self) -> list[dict[str, Any]]:
        """Transition stuck CLAIMED/RUNNING records with dead claimer+child PIDs to UNKNOWN_OUTCOME."""
        recovered: list[dict[str, Any]] = []
        for path in sorted(self.layout.records_dir.glob("*.json")):
            if path.name.startswith(".tmp."):
                continue
            record = json.loads(path.read_text(encoding="utf-8"))
            if record.get("state") in (TaskState.CLAIMED.value, TaskState.RUNNING.value):
                claimer_alive = is_pid_alive(record.get("claimer_pid"))
                child_alive = is_pid_alive(record.get("child_pid"))
                if not claimer_alive and not child_alive:
                    record["state"] = TaskState.UNKNOWN_OUTCOME.value
                    record["updated_at"] = utc_now_iso()
                    record.setdefault("notes", []).append(
                        "crash recovery: claimer and child PIDs not alive; manual reconciliation required"
                    )
                    atomic_write_json(path, record)
                    recovered.append(record)
        return recovered

    def list_ready_task_files(self) -> list[Path]:
        """Pure filesystem queue check (zero model calls). Ignores temp/partial files."""
        ready: list[Path] = []
        for path in sorted(self.layout.tasks_dir.glob("*.json")):
            name = path.name
            if name.startswith(".tmp.") or name.endswith(".partial") or name.endswith(".tmp"):
                continue
            ready.append(path)
        return ready

    def write_result(self, task_id: str, result: dict[str, Any]) -> Path:
        validate_safe_id(task_id, "task_id")
        target = self.layout.results_dir / f"{task_id}.result.json"
        atomic_write_json(target, result)
        return target
