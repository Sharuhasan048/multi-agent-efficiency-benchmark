"""Bounded child-process execution with timeout, cancellation, and Windows PID-tree cleanup."""

from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .state_store import is_pid_alive


@dataclass
class ProcessOutcome:
    pid: int
    exit_code: int | None
    stdout: str
    stderr: str
    elapsed_ms: int
    timed_out: bool
    cancelled: bool
    orphans_detected: list[int]


def terminate_process_tree(pid: int) -> None:
    """Terminate ONLY the specified spawned child process tree (never unrelated processes)."""
    if pid <= 0:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            shell=False,
            check=False,
            timeout=10,
        )
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def run_bounded_subprocess(
    args: list[str],
    *,
    cwd: Path,
    timeout_sec: float,
    stdin_text: str | None = None,
    cancel_check: Callable[[], bool] | None = None,
    on_start: Callable[[int], None] | None = None,
    poll_interval_sec: float = 0.1,
) -> ProcessOutcome:
    """Run an executable with shell=False, bounded timeout, cancellation, and tree cleanup."""
    start = time.monotonic()
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP

    proc = subprocess.Popen(
        args,
        cwd=str(cwd),
        stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        creationflags=creationflags,
    )
    if on_start is not None:
        on_start(proc.pid)

    if stdin_text is not None and proc.stdin is not None:
        try:
            proc.stdin.write(stdin_text)
        except BrokenPipeError:
            pass
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

    timed_out = False
    cancelled = False
    deadline = start + max(0.1, timeout_sec)
    stdout_text = ""
    stderr_text = ""

    # Read via communicate in small slices on timeout so large outputs cannot deadlock pipes.
    while proc.poll() is None:
        if cancel_check is not None and cancel_check():
            cancelled = True
            terminate_process_tree(proc.pid)
            break
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            timed_out = True
            terminate_process_tree(proc.pid)
            break
        try:
            stdout_text, stderr_text = proc.communicate(timeout=min(poll_interval_sec, remaining))
            break
        except subprocess.TimeoutExpired:
            continue

    if timed_out or cancelled:
        try:
            out_rem, err_rem = proc.communicate(timeout=5)
            stdout_text += out_rem or ""
            stderr_text += err_rem or ""
        except subprocess.TimeoutExpired:
            terminate_process_tree(proc.pid)
    elif stdout_text == "" and stderr_text == "":
        # Process already exited before communicate ran
        try:
            out_rem, err_rem = proc.communicate(timeout=2)
            stdout_text = out_rem or ""
            stderr_text = err_rem or ""
        except subprocess.TimeoutExpired:
            pass

    elapsed_ms = int((time.monotonic() - start) * 1000)
    orphans: list[int] = []
    if (timed_out or cancelled) and is_pid_alive(proc.pid):
        orphans.append(proc.pid)

    return ProcessOutcome(
        pid=proc.pid,
        exit_code=proc.returncode,
        stdout=stdout_text,
        stderr=stderr_text,
        elapsed_ms=elapsed_ms,
        timed_out=timed_out,
        cancelled=cancelled,
        orphans_detected=orphans,
    )
