"""Deterministic automated test suite for the Phase 2 one-shot bridge (fake adapters, zero model calls)."""

from __future__ import annotations

import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

BRIDGE_ROOT = Path(__file__).resolve().parent.parent.parent / "prototype"
sys.path.insert(0, str(BRIDGE_ROOT))

from bridge.adapters import AgyCliAdapter, FakeAdapter
from bridge.models import (
    SessionState,
    TaskState,
    atomic_write_json,
    compute_authorization_sha256,
    load_and_validate_task,
    resolve_session_duration,
)
from bridge.runner import execute_task_file
from bridge.security import SecurityError, redact_secrets, validate_workspace_relative_path
from bridge.state_store import BridgeLayout, DuplicateClaimError, StateStore, UnknownOutcomeError, is_pid_alive


def make_task_dict(
    task_id: str = "task-001",
    session_id: str = "sess-001",
    *,
    owner: str = "codex",
    target_agent: str = "fake",
    expires_in_sec: int = 300,
    max_duration_sec: int = 10,
    max_handoffs: int = 2,
    handoff_index: int = 0,
    max_retries: int = 1,
    retry_count: int = 0,
    objective: str = "Harmless deterministic test task.",
    operation_type: str = "smoke_echo",
    allowed_input_paths: list[str] | None = None,
    allowed_output_paths: list[str] | None = None,
    allowed_tools: list[str] | None = None,
    sign: bool = True,
) -> dict:
    now = datetime.now(timezone.utc)
    doc = {
        "schema_version": "1.0",
        "session_id": session_id,
        "task_id": task_id,
        "owner": owner,
        "target_agent": target_agent,
        "created_at": now.isoformat().replace("+00:00", "Z"),
        "expires_at": (now + timedelta(seconds=expires_in_sec)).isoformat().replace("+00:00", "Z"),
        "max_duration_sec": max_duration_sec,
        "max_handoffs": max_handoffs,
        "handoff_index": handoff_index,
        "max_retries": max_retries,
        "retry_count": retry_count,
        "objective": objective,
        "operation_type": operation_type,
        "allowed_input_paths": allowed_input_paths if allowed_input_paths is not None else ["fixtures"],
        "allowed_output_paths": allowed_output_paths if allowed_output_paths is not None else ["out"],
        "allowed_tools": allowed_tools if allowed_tools is not None else ["filesystem_read"],
        "acceptance_criteria": ["Deterministic check passes."],
    }
    if sign:
        doc["authorization_sha256"] = compute_authorization_sha256(doc)
    return doc


class BridgeDeterministicTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="pawm_free_bridge_test_")
        self.ws = Path(self.tmp.name)
        (self.ws / "fixtures").mkdir()
        (self.ws / "out").mkdir()
        self.layout = BridgeLayout(self.ws)
        self.store = StateStore(self.layout)
        self.store.create_session("sess-001", "10m", max_handoffs=2)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _write_task(self, doc: dict, name: str | None = None) -> Path:
        path = self.layout.tasks_dir / (name or f"{doc['task_id']}.json")
        atomic_write_json(path, doc)
        return path

    def test_01_valid_task_execution(self) -> None:
        path = self._write_task(make_task_dict("task-valid-01"))
        res = execute_task_file(path, self.ws, adapter_override=FakeAdapter())
        self.assertEqual(res["status"], "SUCCEEDED")
        self.assertTrue(res["verification"]["passed"])
        result_file = self.layout.results_dir / "task-valid-01.result.json"
        self.assertTrue(result_file.exists())
        saved = json.loads(result_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["task_id"], "task-valid-01")

    def test_02_malformed_task_rejection(self) -> None:
        bad = self.layout.tasks_dir / "bad-json.json"
        bad.write_text("{not valid json", encoding="utf-8")
        res = execute_task_file(bad, self.ws)
        self.assertEqual(res["status"], "FAILED")
        self.assertFalse(res["verification"]["passed"])

        # Missing required field
        incomplete = make_task_dict("task-incomplete")
        del incomplete["objective"]
        path2 = self._write_task(incomplete)
        res2 = execute_task_file(path2, self.ws)
        self.assertEqual(res2["status"], "FAILED")

    def test_03_embedded_shell_command_and_unauthorized_owner_rejected(self) -> None:
        doc = make_task_dict("task-shell-01", sign=False)
        doc["command"] = "whoami"
        path = self._write_task(doc)
        res = execute_task_file(path, self.ws)
        self.assertEqual(res["status"], "FAILED")
        self.assertIn("Forbidden task field", res["error"])

        doc2 = make_task_dict("task-owner-01", owner="antigravity", sign=False)
        path2 = self._write_task(doc2)
        res2 = execute_task_file(path2, self.ws)
        self.assertEqual(res2["status"], "FAILED")
        self.assertIn("Unauthorized task owner", res2["error"])

    def test_04_modified_authorization_digest_rejected(self) -> None:
        doc = make_task_dict("task-tamper-01", sign=True)
        doc["objective"] = "Tampered objective after signing."
        path = self._write_task(doc)
        res = execute_task_file(path, self.ws)
        self.assertEqual(res["status"], "FAILED")
        self.assertIn("authorization_sha256 mismatch", res["error"])

    def test_05_duplicate_delivery_blocked(self) -> None:
        path = self._write_task(make_task_dict("task-dup-01"))
        adapter = FakeAdapter()
        res1 = execute_task_file(path, self.ws, adapter_override=adapter)
        res2 = execute_task_file(path, self.ws, adapter_override=adapter)
        self.assertEqual(res1["status"], "SUCCEEDED")
        self.assertEqual(res2["status"], "BLOCKED")
        self.assertEqual(adapter.invocations, 1)

    def test_06_concurrent_claims_exactly_one_wins(self) -> None:
        doc = make_task_dict("task-race-01")
        path = self._write_task(doc)
        task = load_and_validate_task(path, self.ws)
        wins = 0
        dups = 0
        lock = threading.Lock()

        def try_claim(_: int) -> None:
            nonlocal wins, dups
            try:
                self.store.claim_task(task)
                with lock:
                    wins += 1
            except DuplicateClaimError:
                with lock:
                    dups += 1

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(try_claim, range(8)))

        self.assertEqual(wins, 1)
        self.assertEqual(dups, 7)

    def test_07_interrupted_file_publication_ignored(self) -> None:
        tmp_file = self.layout.tasks_dir / ".tmp.task-partial.json.abc123"
        tmp_file.write_text('{"schema_version": "1.0"', encoding="utf-8")
        partial_file = self.layout.tasks_dir / "task-half.json.partial"
        partial_file.write_text("{}", encoding="utf-8")
        self.assertEqual(self.store.list_ready_task_files(), [])

        with self.assertRaises(SecurityError):
            load_and_validate_task(tmp_file, self.ws)

    def test_08_stale_expired_task_rejected(self) -> None:
        now = datetime.now(timezone.utc)
        doc = make_task_dict("task-expired-01", sign=False)
        doc["created_at"] = (now - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
        doc["expires_at"] = (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
        doc["authorization_sha256"] = compute_authorization_sha256(doc)
        path = self._write_task(doc)
        res = execute_task_file(path, self.ws)
        self.assertEqual(res["status"], "EXPIRED")

    def test_09_timeout_handling_and_process_cleanup(self) -> None:
        doc = make_task_dict("task-timeout-01", max_duration_sec=1)
        path = self._write_task(doc)
        adapter = FakeAdapter(sleep_sec=15.0, use_subprocess=True)
        res = execute_task_file(path, self.ws, adapter_override=adapter)
        self.assertEqual(res["status"], "FAILED")
        self.assertIn("orphans_detected=[]", " ".join(res["verification"]["evidence"]))
        rec = self.store.get_record("task-timeout-01")
        self.assertFalse(is_pid_alive(rec["child_pid"]))

    def test_10_cancellation_stops_running_child_cleanly(self) -> None:
        doc = make_task_dict("task-cancel-01", max_duration_sec=15)
        path = self._write_task(doc)
        adapter = FakeAdapter(sleep_sec=20.0, use_subprocess=True)

        def trigger_cancel() -> None:
            time.sleep(0.4)
            self.store.request_cancel(task_id="task-cancel-01", reason="unit-test cancel")

        t = threading.Thread(target=trigger_cancel, daemon=True)
        t.start()
        res = execute_task_file(path, self.ws, adapter_override=adapter)
        t.join(timeout=5)
        self.assertEqual(res["status"], "CANCELLED")
        self.assertIn("orphans_detected=[]", " ".join(res["verification"]["evidence"]))
        rec = self.store.get_record("task-cancel-01")
        self.assertFalse(is_pid_alive(rec["child_pid"]))

    def test_11_session_expiry_and_durations(self) -> None:
        self.assertEqual(resolve_session_duration("10m"), 600)
        self.assertEqual(resolve_session_duration("1h"), 3600)
        self.assertEqual(resolve_session_duration("5h"), 18000)
        self.assertEqual(resolve_session_duration(42), 42)
        with self.assertRaises(SecurityError):
            resolve_session_duration(0)

        past = datetime.now(timezone.utc) - timedelta(minutes=20)
        self.store.create_session("sess-exp", "10m", now=past)
        sess = self.store.get_session("sess-exp")
        self.assertEqual(sess["state"], SessionState.EXPIRED.value)
        doc = make_task_dict("task-exp-sess", session_id="sess-exp")
        path = self._write_task(doc)
        res = execute_task_file(path, self.ws, adapter_override=FakeAdapter())
        self.assertEqual(res["status"], "EXPIRED")

    def test_12_crash_recovery_and_unknown_outcome_no_auto_retry(self) -> None:
        doc = make_task_dict("task-crash-01")
        path = self._write_task(doc)
        task = load_and_validate_task(path, self.ws)
        # Simulate stale RUNNING record left by a crashed dead process
        atomic_write_json(
            self.layout.records_dir / "task-crash-01.json",
            {
                "task_id": "task-crash-01",
                "session_id": "sess-001",
                "state": TaskState.RUNNING.value,
                "authorization_sha256": task.authorization_sha256,
                "claimer_pid": 999999,
                "child_pid": 999998,
                "attempt": 1,
                "updated_at": task.created_at,
                "notes": [],
            },
        )
        recovered = self.store.recover_stale_records()
        self.assertEqual(len(recovered), 1)
        self.assertEqual(recovered[0]["state"], TaskState.UNKNOWN_OUTCOME.value)

        with self.assertRaises(UnknownOutcomeError):
            self.store.claim_task(task)

        # Adapter exception also becomes UNKNOWN_OUTCOME and refuses auto-retry
        doc2 = make_task_dict("task-exc-01")
        path2 = self._write_task(doc2)
        res = execute_task_file(path2, self.ws, adapter_override=FakeAdapter(mode="crash"))
        self.assertEqual(res["status"], "UNKNOWN_OUTCOME")
        res_retry = execute_task_file(path2, self.ws, adapter_override=FakeAdapter())
        self.assertEqual(res_retry["status"], "UNKNOWN_OUTCOME")

    def test_13_unauthorized_paths_traversal_unc_and_windows_junction(self) -> None:
        bad_paths = [
            "../outside.txt",
            "fixtures/../../secret.txt",
            "C:\\Windows\\System32\\cmd.exe",
            "\\\\server\\share\\file.txt",
            "//server/share/file.txt",
            ".codex/auth.json",
            "sub/.dev.vars",
            "CON.txt",
            "fixtures\\bad\x00.txt",
        ]
        for bp in bad_paths:
            with self.assertRaises(SecurityError, msg=f"Should reject {bp!r}"):
                validate_workspace_relative_path(self.ws, bp)

        # Protected self-modification output paths
        for prot in ("tests/frozen/acceptance_manifest.json", "bridge/security.py", "schemas/task.schema.json"):
            with self.assertRaises(SecurityError, msg=f"Should reject protected output {prot!r}"):
                validate_workspace_relative_path(self.ws, prot, is_output=True)

        # Real Windows junction escape test
        if os.name == "nt":
            with tempfile.TemporaryDirectory(prefix="bridge_outside_") as outside_dir:
                junction = self.ws / "junction_escape"
                proc = subprocess.run(
                    ["cmd.exe", "/c", "mklink", "/J", str(junction), outside_dir],
                    capture_output=True,
                    text=True,
                    shell=False,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=f"mklink /J failed: {proc.stderr}")
                try:
                    with self.assertRaises(SecurityError):
                        validate_workspace_relative_path(self.ws, "junction_escape/target.txt")
                finally:
                    subprocess.run(["cmd.exe", "/c", "rmdir", str(junction)], check=False)

    def test_14_invalid_tool_requests_and_unauthorized_output_detection(self) -> None:
        doc = make_task_dict("task-bad-tool", allowed_tools=["arbitrary_shell"], sign=False)
        path = self._write_task(doc)
        res = execute_task_file(path, self.ws)
        self.assertEqual(res["status"], "FAILED")
        self.assertIn("Disallowed tool", res["error"])

        # Adapter writes outside allowed_output_paths -> caught & marked FAILED
        doc2 = make_task_dict("task-bad-write", allowed_output_paths=["out"])
        path2 = self._write_task(doc2)
        res2 = execute_task_file(path2, self.ws, adapter_override=FakeAdapter(mode="unauthorized_write"))
        self.assertEqual(res2["status"], "FAILED")
        self.assertIn("Unauthorized file modifications", res2["error"])

    def test_15_max_handoff_enforcement(self) -> None:
        doc = make_task_dict("task-handoff-over", max_handoffs=2, handoff_index=3, sign=False)
        path = self._write_task(doc)
        res = execute_task_file(path, self.ws)
        self.assertEqual(res["status"], "FAILED")
        self.assertIn("exceeds max_handoffs", res["error"])

    def test_16_secret_redaction(self) -> None:
        fake_openai = "sk-" + "1234567890" + "abcdefghijklmnop"
        fake_google = "AIza" + "SyABCDEFGHIJKLMNOPQRSTU" + "1234567"
        raw = (
            "Authorization: Bearer abcdef1234567890SECRETTOKEN "
            f"OPENAI_API_KEY={fake_openai} "
            f"{fake_google} "
            "BACKUP_ENCRYPTION_KEY=supersecretbase64key=="
        )
        cleaned = redact_secrets(raw)
        self.assertNotIn("abcdef1234567890SECRETTOKEN", cleaned)
        self.assertNotIn(fake_openai, cleaned)
        self.assertNotIn(fake_google, cleaned)
        self.assertNotIn("supersecretbase64key==", cleaned)

    def test_17_idle_monitoring_zero_model_calls(self) -> None:
        adapter = FakeAdapter()
        ready = self.store.list_ready_task_files()
        self.assertEqual(ready, [])
        self.assertEqual(adapter.invocations, 0)

    def test_18_agy_adapter_reports_blocked_honestly_when_missing(self) -> None:
        from bridge.adapters import find_agy_exe

        if find_agy_exe() is not None:
            self.skipTest("agy CLI is installed on this host")
        doc = make_task_dict("task-agy-check", target_agent="agy")
        path = self._write_task(doc)
        res = execute_task_file(path, self.ws, adapter_override=AgyCliAdapter())
        self.assertEqual(res["status"], "BLOCKED")
        self.assertFalse(res["verification"]["passed"])
        self.assertIsNone(res["usage"]["input_tokens"])

    def test_19_parse_real_codex_jsonl_telemetry(self) -> None:
        from bridge.adapters import parse_codex_jsonl_usage

        sample = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "test-thread"}),
                json.dumps({"type": "turn.started"}),
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"id": "item_0", "type": "agent_message", "text": '{"bridge_status":"smoke_ok"}'},
                    }
                ),
                json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {
                            "input_tokens": 19667,
                            "cached_input_tokens": 11136,
                            "cache_write_input_tokens": 0,
                            "output_tokens": 26,
                            "reasoning_output_tokens": 7,
                        },
                    }
                ),
            ]
        )
        usage, msg = parse_codex_jsonl_usage(sample)
        self.assertEqual(msg, '{"bridge_status":"smoke_ok"}')
        self.assertEqual(usage["input_tokens"], 19667)
        self.assertEqual(usage["cached_input_tokens"], 11136)
        self.assertEqual(usage["output_tokens"], 26)
        self.assertEqual(usage["reasoning_tokens"], 7)
        self.assertIsNone(usage["credits"])
        self.assertIsNone(usage["cost_usd"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
