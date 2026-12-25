"""Execution adapters: FakeAdapter, AgyCliAdapter, CodexCliAdapter, ManualHandoffAdapter."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Callable

from .models import TaskEnvelope, TaskState, atomic_write_json, empty_usage, make_result, utc_now_iso
from .process_ctl import run_bounded_subprocess
from .security import redact_secrets


def find_codex_exe() -> Path | None:
    on_path = shutil.which("codex")
    if on_path:
        return Path(on_path)
    if os.name == "nt":
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-AppxPackage -Name 'OpenAI.Codex' -ErrorAction SilentlyContinue | Select-Object -First 1).InstallLocation",
            ],
            capture_output=True,
            text=True,
            shell=False,
            check=False,
            timeout=10,
        )
        loc = (proc.stdout or "").strip()
        if loc:
            cand = Path(loc) / "app" / "resources" / "codex.exe"
            if cand.exists():
                return cand
    return None


def find_agy_exe() -> Path | None:
    on_path = shutil.which("agy")
    if on_path:
        return Path(on_path)
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            cand = Path(local_app) / "agy" / "bin" / "agy.exe"
            if cand.exists():
                return cand
    return None


def parse_codex_jsonl_usage(stdout_text: str) -> tuple[dict[str, Any], str]:
    """Extract usage telemetry and last agent message from `codex exec --json` JSONL output."""
    usage = empty_usage(provider="openai", model=None)
    last_message = ""
    for line in stdout_text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            evt = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = evt.get("type", "")
        if evt.get("model") and not usage["model"]:
            usage["model"] = str(evt["model"])
        if etype == "turn.completed" and isinstance(evt.get("usage"), dict):
            u = evt["usage"]
            if isinstance(u.get("input_tokens"), int):
                usage["input_tokens"] = (usage["input_tokens"] or 0) + u["input_tokens"]
            if isinstance(u.get("cached_input_tokens"), int):
                usage["cached_input_tokens"] = (usage["cached_input_tokens"] or 0) + u["cached_input_tokens"]
            if isinstance(u.get("output_tokens"), int):
                usage["output_tokens"] = (usage["output_tokens"] or 0) + u["output_tokens"]
            reasoning = u.get("reasoning_output_tokens")
            if not isinstance(reasoning, int):
                reasoning = u.get("reasoning_tokens")
            if isinstance(reasoning, int):
                usage["reasoning_tokens"] = (usage["reasoning_tokens"] or 0) + reasoning
        if etype == "item.completed" and isinstance(evt.get("item"), dict):
            item = evt["item"]
            if item.get("type") == "agent_message" and isinstance(item.get("text"), str):
                last_message = item["text"]
    return usage, last_message


class BaseAdapter(ABC):
    name: str

    @abstractmethod
    def execute(
        self,
        task: TaskEnvelope,
        workspace_root: Path,
        *,
        cancel_check: Callable[[], bool],
        on_start: Callable[[int], None],
    ) -> dict[str, Any]:
        raise NotImplementedError


class FakeAdapter(BaseAdapter):
    """Deterministic test adapter — makes zero model calls."""

    name = "fake"

    def __init__(
        self,
        *,
        mode: str = "succeed",
        sleep_sec: float = 0.0,
        summary: str = "Fake execution completed.",
        use_subprocess: bool = False,
    ) -> None:
        self.mode = mode
        self.sleep_sec = sleep_sec
        self.summary = summary
        self.use_subprocess = use_subprocess
        self.invocations = 0

    def execute(
        self,
        task: TaskEnvelope,
        workspace_root: Path,
        *,
        cancel_check: Callable[[], bool],
        on_start: Callable[[int], None],
    ) -> dict[str, Any]:
        self.invocations += 1
        started_at = utc_now_iso()
        t0 = time.monotonic()

        if self.use_subprocess:
            # Spawn a disposable Python child process to test real timeout/cancellation/tree cleanup.
            outcome = run_bounded_subprocess(
                [sys.executable, "-c", f"import time; time.sleep({float(self.sleep_sec)}); print('DONE')"],
                cwd=workspace_root,
                timeout_sec=task.max_duration_sec,
                cancel_check=cancel_check,
                on_start=on_start,
            )
            completed_at = utc_now_iso()
            if outcome.cancelled:
                return make_result(
                    session_id=task.session_id,
                    task_id=task.task_id,
                    adapter=self.name,
                    status=TaskState.CANCELLED,
                    started_at=started_at,
                    completed_at=completed_at,
                    elapsed_ms=outcome.elapsed_ms,
                    exit_code=outcome.exit_code,
                    summary="Fake subprocess cancelled cleanly.",
                    verification_passed=False,
                    verification_evidence=[f"orphans_detected={outcome.orphans_detected}"],
                    error="Task cancelled",
                )
            if outcome.timed_out:
                return make_result(
                    session_id=task.session_id,
                    task_id=task.task_id,
                    adapter=self.name,
                    status=TaskState.FAILED,
                    started_at=started_at,
                    completed_at=completed_at,
                    elapsed_ms=outcome.elapsed_ms,
                    exit_code=outcome.exit_code,
                    summary="Fake subprocess timed out.",
                    verification_passed=False,
                    verification_evidence=[f"orphans_detected={outcome.orphans_detected}"],
                    error=f"Exceeded max_duration_sec={task.max_duration_sec}",
                )
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.SUCCEEDED,
                started_at=started_at,
                completed_at=completed_at,
                elapsed_ms=outcome.elapsed_ms,
                exit_code=outcome.exit_code,
                summary=self.summary,
                verification_passed=outcome.exit_code == 0,
                verification_evidence=[f"stdout={outcome.stdout.strip()}"],
            )

        if self.mode == "crash":
            raise RuntimeError("Simulated adapter crash mid-execution")

        if self.sleep_sec > 0:
            deadline = t0 + task.max_duration_sec
            end_sleep = t0 + self.sleep_sec
            while time.monotonic() < end_sleep:
                if cancel_check():
                    return make_result(
                        session_id=task.session_id,
                        task_id=task.task_id,
                        adapter=self.name,
                        status=TaskState.CANCELLED,
                        started_at=started_at,
                        completed_at=utc_now_iso(),
                        elapsed_ms=int((time.monotonic() - t0) * 1000),
                        exit_code=None,
                        summary="Cancelled before completion.",
                        verification_passed=False,
                        error="Cancelled",
                    )
                if time.monotonic() >= deadline:
                    return make_result(
                        session_id=task.session_id,
                        task_id=task.task_id,
                        adapter=self.name,
                        status=TaskState.FAILED,
                        started_at=started_at,
                        completed_at=utc_now_iso(),
                        elapsed_ms=int((time.monotonic() - t0) * 1000),
                        exit_code=None,
                        summary="Timed out before completion.",
                        verification_passed=False,
                        error="Timeout",
                    )
                time.sleep(0.05)

        if self.mode == "fail":
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.FAILED,
                started_at=started_at,
                completed_at=utc_now_iso(),
                elapsed_ms=int((time.monotonic() - t0) * 1000),
                exit_code=1,
                summary=self.summary,
                verification_passed=False,
                error="Simulated failure",
            )

        if self.mode == "unauthorized_write":
            (workspace_root / "unauthorized_probe.txt").write_text("oops", encoding="utf-8")

        return make_result(
            session_id=task.session_id,
            task_id=task.task_id,
            adapter=self.name,
            status=TaskState.SUCCEEDED,
            started_at=started_at,
            completed_at=utc_now_iso(),
            elapsed_ms=int((time.monotonic() - t0) * 1000),
            exit_code=0,
            summary=self.summary,
            verification_passed=True,
            verification_evidence=["fake adapter deterministic check passed"],
            usage=empty_usage(provider="fake", model="fake-v1"),
        )


class AgyCliAdapter(BaseAdapter):
    """Official Antigravity headless CLI (`agy`) adapter. Never simulates success if absent."""

    name = "agy"

    def execute(
        self,
        task: TaskEnvelope,
        workspace_root: Path,
        *,
        cancel_check: Callable[[], bool],
        on_start: Callable[[int], None],
    ) -> dict[str, Any]:
        started_at = utc_now_iso()
        agy_exe = find_agy_exe()
        if agy_exe is None:
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.BLOCKED,
                started_at=started_at,
                completed_at=utc_now_iso(),
                elapsed_ms=0,
                exit_code=None,
                summary=(
                    "Official Antigravity headless CLI (`agy`) is not installed or not on PATH. "
                    "Only the Antigravity IDE (1.107.0) is installed; IDE CLI does not expose `-p` or `--output-format`."
                ),
                verification_passed=False,
                verification_evidence=["shutil.which('agy') returned None"],
                usage=empty_usage(provider="google-antigravity", model=None),
                error=(
                    "BLOCKED: agy headless CLI unavailable. Requires explicit user approval to install via "
                    "`irm https://antigravity.google/cli/install.ps1 | iex` and interactive sign-in, or use manual handoff."
                ),
            )

        # Safe invocation only (never --dangerously-skip-permissions)
        prompt = (
            f"Task ID: {task.task_id}\n"
            f"Objective: {task.objective}\n"
            f"Allowed inputs: {task.allowed_input_paths}\n"
            f"Allowed outputs: {task.allowed_output_paths}\n"
            f"Acceptance criteria: {task.acceptance_criteria}\n"
        )
        outcome = run_bounded_subprocess(
            [str(agy_exe), "-p", prompt, "--output-format", "json"],
            cwd=workspace_root,
            timeout_sec=task.max_duration_sec,
            cancel_check=cancel_check,
            on_start=on_start,
        )
        completed_at = utc_now_iso()
        if outcome.cancelled:
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.CANCELLED,
                started_at=started_at,
                completed_at=completed_at,
                elapsed_ms=outcome.elapsed_ms,
                exit_code=outcome.exit_code,
                summary="agy execution cancelled.",
                error="Cancelled",
            )
        if outcome.timed_out:
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.FAILED,
                started_at=started_at,
                completed_at=completed_at,
                elapsed_ms=outcome.elapsed_ms,
                exit_code=outcome.exit_code,
                summary="agy execution timed out.",
                error=f"Exceeded max_duration_sec={task.max_duration_sec}",
            )
        status = TaskState.SUCCEEDED if outcome.exit_code == 0 else TaskState.FAILED
        return make_result(
            session_id=task.session_id,
            task_id=task.task_id,
            adapter=self.name,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            elapsed_ms=outcome.elapsed_ms,
            exit_code=outcome.exit_code,
            summary=redact_secrets(outcome.stdout)[:4000],
            verification_passed=None,
            verification_evidence=["awaiting independent verification"],
            usage=empty_usage(provider="google-antigravity", model=None),
            error=redact_secrets(outcome.stderr)[:2000] if outcome.exit_code != 0 else None,
        )


class CodexCliAdapter(BaseAdapter):
    """Official Codex CLI (`codex exec`) adapter using safe sandboxing and ephemeral sessions."""

    name = "codex"

    def __init__(self, *, codex_exe: Path | None = None, model: str | None = None, effort: str | None = None) -> None:
        self.codex_exe = codex_exe
        self.model = model
        self.effort = effort

    def execute(
        self,
        task: TaskEnvelope,
        workspace_root: Path,
        *,
        cancel_check: Callable[[], bool],
        on_start: Callable[[int], None],
    ) -> dict[str, Any]:
        started_at = utc_now_iso()
        exe = self.codex_exe or find_codex_exe()
        if exe is None or not exe.exists():
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.BLOCKED,
                started_at=started_at,
                completed_at=utc_now_iso(),
                elapsed_ms=0,
                exit_code=None,
                summary="codex.exe not found on PATH or in OpenAI.Codex AppxPackage.",
                verification_passed=False,
                usage=empty_usage(provider="openai", model=self.model),
                error="BLOCKED: Codex CLI executable unavailable",
            )

        sandbox = "workspace-write" if "codex_exec_workspace_write" in task.allowed_tools else "read-only"
        args = [
            str(exe),
            "exec",
            "--ephemeral",
            "--no-read-memories",
            "--skip-git-repo-check",
            "--json",
            "--sandbox",
            sandbox,
            "-C",
            str(workspace_root),
        ]
        if self.model:
            args.extend(["-m", self.model])
        if self.effort:
            args.extend(["--effort", self.effort])

        prompt = (
            f"Task ID: {task.task_id}\n"
            f"Operation: {task.operation_type}\n"
            f"Objective: {task.objective}\n"
            f"Allowed inputs: {task.allowed_input_paths}\n"
            f"Allowed outputs: {task.allowed_output_paths}\n"
            f"Acceptance criteria: {task.acceptance_criteria}\n"
            "Do not touch files outside allowed outputs. Return a concise final response."
        )
        args.append("-")

        outcome = run_bounded_subprocess(
            args,
            cwd=workspace_root,
            timeout_sec=task.max_duration_sec,
            stdin_text=prompt,
            cancel_check=cancel_check,
            on_start=on_start,
        )
        completed_at = utc_now_iso()
        usage, last_message = parse_codex_jsonl_usage(outcome.stdout)
        if self.model and not usage["model"]:
            usage["model"] = self.model

        if outcome.cancelled:
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.CANCELLED,
                started_at=started_at,
                completed_at=completed_at,
                elapsed_ms=outcome.elapsed_ms,
                exit_code=outcome.exit_code,
                summary="codex exec cancelled.",
                usage=usage,
                error="Cancelled",
            )
        if outcome.timed_out:
            return make_result(
                session_id=task.session_id,
                task_id=task.task_id,
                adapter=self.name,
                status=TaskState.FAILED,
                started_at=started_at,
                completed_at=completed_at,
                elapsed_ms=outcome.elapsed_ms,
                exit_code=outcome.exit_code,
                summary="codex exec timed out.",
                usage=usage,
                error=f"Exceeded max_duration_sec={task.max_duration_sec}",
            )

        status = TaskState.SUCCEEDED if outcome.exit_code == 0 else TaskState.FAILED
        return make_result(
            session_id=task.session_id,
            task_id=task.task_id,
            adapter=self.name,
            status=status,
            started_at=started_at,
            completed_at=completed_at,
            elapsed_ms=outcome.elapsed_ms,
            exit_code=outcome.exit_code,
            summary=redact_secrets(last_message or outcome.stdout)[:4000],
            verification_passed=None,
            verification_evidence=["codex exec exited cleanly; independent verification pending"]
            if outcome.exit_code == 0
            else [f"codex exec failed with exit_code={outcome.exit_code}"],
            usage=usage,
            error=redact_secrets(outcome.stderr)[:2000] if outcome.exit_code != 0 else None,
        )


class ManualHandoffAdapter(BaseAdapter):
    """Writes a validated manual handoff packet for Antigravity IDE and returns BLOCKED awaiting human/IDE."""

    name = "manual"

    def execute(
        self,
        task: TaskEnvelope,
        workspace_root: Path,
        *,
        cancel_check: Callable[[], bool],
        on_start: Callable[[int], None],
    ) -> dict[str, Any]:
        started_at = utc_now_iso()
        handoff_path = workspace_root / "channels" / "clarifications" / f"{task.task_id}.handoff.json"
        atomic_write_json(
            handoff_path,
            {
                "task_id": task.task_id,
                "session_id": task.session_id,
                "objective": task.objective,
                "allowed_input_paths": task.allowed_input_paths,
                "allowed_output_paths": task.allowed_output_paths,
                "allowed_tools": task.allowed_tools,
                "acceptance_criteria": task.acceptance_criteria,
                "authorization_sha256": task.authorization_sha256,
                "instructions": "Run in Antigravity IDE using ANTIGRAVITY_BUILD_PROMPT.md and write result JSON to channels/results/<task_id>.result.json.",
            },
        )
        return make_result(
            session_id=task.session_id,
            task_id=task.task_id,
            adapter=self.name,
            status=TaskState.BLOCKED,
            started_at=started_at,
            completed_at=utc_now_iso(),
            elapsed_ms=0,
            exit_code=None,
            summary=f"Manual handoff packet written to {handoff_path.name}; awaiting Antigravity IDE execution.",
            verification_passed=False,
            verification_evidence=[f"handoff_packet={handoff_path.relative_to(workspace_root)}"],
            usage=empty_usage(provider="google-antigravity", model=None),
            error="BLOCKED: awaiting manual IDE execution (agy headless CLI unavailable)",
        )
