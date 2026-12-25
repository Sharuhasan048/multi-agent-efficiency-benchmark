"""Task/result models, state enums, strict stdlib validation, and atomic JSON I/O."""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from .security import (
    SecurityError,
    check_forbidden_keys,
    check_objective_policy,
    redact_secrets,
    validate_safe_id,
    validate_workspace_relative_path,
)

MAX_TASK_BYTES = 64 * 1024
MAX_RESULT_BYTES = 256 * 1024

ALLOWED_OWNERS = frozenset({"codex", "human"})
ALLOWED_TARGET_AGENTS = frozenset({"fake", "agy", "codex", "manual"})
ALLOWED_OPERATIONS = frozenset(
    {"smoke_echo", "implement_patch", "analyze_readonly", "kicad_erc_validate", "benchmark_task"}
)
ALLOWED_TOOLS = frozenset(
    {
        "filesystem_read",
        "filesystem_write",
        "python_test",
        "kicad_cli_erc",
        "codex_exec_readonly",
        "codex_exec_workspace_write",
    }
)
ALLOWED_SESSION_PRESETS = {
    "10m": 600,
    "1h": 3600,
    "5h": 18000,
}

REQUIRED_TASK_KEYS = frozenset(
    {
        "schema_version",
        "session_id",
        "task_id",
        "owner",
        "target_agent",
        "created_at",
        "expires_at",
        "max_duration_sec",
        "max_handoffs",
        "handoff_index",
        "max_retries",
        "retry_count",
        "objective",
        "operation_type",
        "allowed_input_paths",
        "allowed_output_paths",
        "allowed_tools",
        "acceptance_criteria",
    }
)
OPTIONAL_TASK_KEYS = frozenset({"authorization_sha256"})


class SessionState(str, Enum):
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    CANCELLING = "CANCELLING"
    EXPIRED = "EXPIRED"
    STOPPED = "STOPPED"
    FAILED = "FAILED"


class TaskState(str, Enum):
    PENDING = "PENDING"
    CLAIMED = "CLAIMED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"
    UNKNOWN_OUTCOME = "UNKNOWN_OUTCOME"


RESULT_TERMINAL_STATES = frozenset(
    {
        TaskState.SUCCEEDED.value,
        TaskState.FAILED.value,
        TaskState.BLOCKED.value,
        TaskState.CANCELLED.value,
        TaskState.EXPIRED.value,
        TaskState.UNKNOWN_OUTCOME.value,
    }
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_iso_utc(raw: str, label: str) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise SecurityError(f"Invalid timestamp for {label}: {raw!r}")
    norm = raw.strip()
    if norm.endswith("Z"):
        norm = norm[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(norm)
    except ValueError as exc:
        raise SecurityError(f"Malformed ISO-8601 timestamp for {label}: {raw!r}") from exc
    if dt.tzinfo is None:
        raise SecurityError(f"Timestamp for {label} must include timezone: {raw!r}")
    return dt.astimezone(timezone.utc)


def resolve_session_duration(preset_or_seconds: str | int) -> int:
    if isinstance(preset_or_seconds, str):
        if preset_or_seconds in ALLOWED_SESSION_PRESETS:
            return ALLOWED_SESSION_PRESETS[preset_or_seconds]
        raise SecurityError(f"Invalid session duration preset: {preset_or_seconds!r}")
    if isinstance(preset_or_seconds, bool) or not isinstance(preset_or_seconds, int):
        raise SecurityError(f"Custom session duration must be positive int: {preset_or_seconds!r}")
    if preset_or_seconds < 1 or preset_or_seconds > 86400:
        raise SecurityError(f"Session duration out of bounds (1..86400s): {preset_or_seconds}")
    return preset_or_seconds


def compute_authorization_sha256(task_dict: dict[str, Any]) -> str:
    payload = {k: v for k, v in task_dict.items() if k != "authorization_sha256"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def atomic_write_json(target: Path, payload: dict[str, Any]) -> None:
    """Write JSON to same-directory temp file, flush, fsync, close, then os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.parent / f".tmp.{target.name}.{uuid.uuid4().hex}"
    data = json.dumps(payload, indent=2, ensure_ascii=True).encode("utf-8")
    try:
        with open(tmp_path, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target)
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


def _check_int_range(value: Any, low: int, high: int, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SecurityError(f"{label} must be an integer, got {type(value).__name__}")
    if value < low or value > high:
        raise SecurityError(f"{label} must be in [{low}, {high}], got {value}")
    return value


def _check_str_list(value: Any, label: str, max_items: int, min_items: int = 0) -> list[str]:
    if not isinstance(value, list):
        raise SecurityError(f"{label} must be a list")
    if len(value) < min_items or len(value) > max_items:
        raise SecurityError(f"{label} length must be in [{min_items}, {max_items}]")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip() or len(item) > 512:
            raise SecurityError(f"{label} contains invalid entry: {item!r}")
        out.append(item)
    return out


@dataclass(frozen=True)
class TaskEnvelope:
    schema_version: str
    session_id: str
    task_id: str
    owner: str
    target_agent: str
    created_at: str
    expires_at: str
    max_duration_sec: int
    max_handoffs: int
    handoff_index: int
    max_retries: int
    retry_count: int
    objective: str
    operation_type: str
    allowed_input_paths: list[str]
    allowed_output_paths: list[str]
    allowed_tools: list[str]
    acceptance_criteria: list[str]
    authorization_sha256: str
    raw_dict: dict[str, Any] = field(repr=False)

    def is_expired(self, now: datetime | None = None) -> bool:
        ref = now or datetime.now(timezone.utc)
        return ref >= parse_iso_utc(self.expires_at, "expires_at")


def load_and_validate_task(
    task_path: Path,
    workspace_root: Path,
    *,
    now: datetime | None = None,
) -> TaskEnvelope:
    if task_path.name.startswith(".tmp."):
        raise SecurityError(f"Refusing to process incomplete temp file: {task_path.name}")
    size = task_path.stat().st_size
    if size == 0 or size > MAX_TASK_BYTES:
        raise SecurityError(f"Task file size out of bounds (1..{MAX_TASK_BYTES}): {size}")
    try:
        raw = json.loads(task_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SecurityError(f"Malformed task JSON: {exc}") from exc
    return validate_task_dict(raw, workspace_root, now=now)


def validate_task_dict(
    raw: Any,
    workspace_root: Path,
    *,
    now: datetime | None = None,
) -> TaskEnvelope:
    if not isinstance(raw, dict):
        raise SecurityError("Task payload must be a JSON object")

    check_forbidden_keys(raw)

    keys = set(raw.keys())
    unknown = keys - REQUIRED_TASK_KEYS - OPTIONAL_TASK_KEYS
    if unknown:
        raise SecurityError(f"Unexpected task fields: {sorted(unknown)}")
    missing = REQUIRED_TASK_KEYS - keys
    if missing:
        raise SecurityError(f"Missing required task fields: {sorted(missing)}")

    if raw["schema_version"] != "1.0":
        raise SecurityError(f"Unsupported schema_version: {raw['schema_version']!r}")

    session_id = validate_safe_id(raw["session_id"], "session_id")
    task_id = validate_safe_id(raw["task_id"], "task_id")

    owner = raw["owner"]
    if owner not in ALLOWED_OWNERS:
        raise SecurityError(f"Unauthorized task owner {owner!r}; only codex/human may authorize tasks")

    target_agent = raw["target_agent"]
    if target_agent not in ALLOWED_TARGET_AGENTS:
        raise SecurityError(f"Unsupported target_agent: {target_agent!r}")

    created_dt = parse_iso_utc(raw["created_at"], "created_at")
    expires_dt = parse_iso_utc(raw["expires_at"], "expires_at")
    if expires_dt <= created_dt:
        raise SecurityError("expires_at must be strictly after created_at")

    max_duration_sec = _check_int_range(raw["max_duration_sec"], 1, 18000, "max_duration_sec")
    max_handoffs = _check_int_range(raw["max_handoffs"], 0, 10, "max_handoffs")
    handoff_index = _check_int_range(raw["handoff_index"], 0, 10, "handoff_index")
    if handoff_index > max_handoffs:
        raise SecurityError(f"handoff_index ({handoff_index}) exceeds max_handoffs ({max_handoffs})")

    max_retries = _check_int_range(raw["max_retries"], 0, 3, "max_retries")
    retry_count = _check_int_range(raw["retry_count"], 0, 3, "retry_count")
    if retry_count > max_retries:
        raise SecurityError(f"retry_count ({retry_count}) exceeds max_retries ({max_retries})")

    objective = raw["objective"]
    if not isinstance(objective, str) or not objective.strip() or len(objective) > 4000:
        raise SecurityError("objective must be a non-empty string <= 4000 chars")
    check_objective_policy(objective)

    operation_type = raw["operation_type"]
    if operation_type not in ALLOWED_OPERATIONS:
        raise SecurityError(f"Disallowed operation_type: {operation_type!r}")

    in_paths_raw = _check_str_list(raw["allowed_input_paths"], "allowed_input_paths", 64)
    out_paths_raw = _check_str_list(raw["allowed_output_paths"], "allowed_output_paths", 64)
    in_paths = [validate_workspace_relative_path(workspace_root, p, is_output=False) for p in in_paths_raw]
    out_paths = [validate_workspace_relative_path(workspace_root, p, is_output=True) for p in out_paths_raw]

    tools = _check_str_list(raw["allowed_tools"], "allowed_tools", 16)
    for t in tools:
        if t not in ALLOWED_TOOLS:
            raise SecurityError(f"Disallowed tool requested: {t!r}")

    criteria = _check_str_list(raw["acceptance_criteria"], "acceptance_criteria", 32, min_items=1)

    expected_digest = compute_authorization_sha256(raw)
    provided_digest = raw.get("authorization_sha256")
    if provided_digest is not None:
        if not isinstance(provided_digest, str) or provided_digest != expected_digest:
            raise SecurityError("authorization_sha256 mismatch: task payload may have been modified")

    env = TaskEnvelope(
        schema_version="1.0",
        session_id=session_id,
        task_id=task_id,
        owner=owner,
        target_agent=target_agent,
        created_at=raw["created_at"],
        expires_at=raw["expires_at"],
        max_duration_sec=max_duration_sec,
        max_handoffs=max_handoffs,
        handoff_index=handoff_index,
        max_retries=max_retries,
        retry_count=retry_count,
        objective=objective,
        operation_type=operation_type,
        allowed_input_paths=in_paths,
        allowed_output_paths=out_paths,
        allowed_tools=tools,
        acceptance_criteria=criteria,
        authorization_sha256=expected_digest,
        raw_dict=dict(raw),
    )

    if env.is_expired(now):
        raise SecurityError(f"Task {task_id} is expired (expires_at={env.expires_at})")

    return env


def empty_usage(provider: str | None = None, model: str | None = None) -> dict[str, Any]:
    return {
        "provider": provider,
        "model": model,
        "input_tokens": None,
        "cached_input_tokens": None,
        "output_tokens": None,
        "reasoning_tokens": None,
        "credits": None,
        "cost_usd": None,
    }


def make_result(
    *,
    session_id: str,
    task_id: str,
    adapter: str,
    status: TaskState,
    started_at: str,
    completed_at: str,
    elapsed_ms: int,
    exit_code: int | None,
    summary: str,
    changed_files: list[str] | None = None,
    verification_passed: bool | None = None,
    verification_evidence: list[str] | None = None,
    usage: dict[str, Any] | None = None,
    error: str | None = None,
    proposed_followups: list[str] | None = None,
) -> dict[str, Any]:
    result = {
        "schema_version": "1.0",
        "session_id": session_id,
        "task_id": task_id,
        "adapter": adapter,
        "status": status.value,
        "started_at": started_at,
        "completed_at": completed_at,
        "elapsed_ms": max(0, int(elapsed_ms)),
        "exit_code": exit_code,
        "summary": redact_secrets(summary)[:4000],
        "changed_files": list(changed_files or []),
        "verification": {
            "passed": verification_passed,
            "evidence": [redact_secrets(e)[:512] for e in (verification_evidence or [])],
        },
        "usage": usage or empty_usage(),
        "error": redact_secrets(error)[:2000] if error is not None else None,
        "proposed_followups": [redact_secrets(f)[:512] for f in (proposed_followups or [])],
    }
    validate_result_dict(result)
    return result


def validate_result_dict(data: dict[str, Any]) -> None:
    encoded = json.dumps(data, ensure_ascii=True).encode("utf-8")
    if len(encoded) > MAX_RESULT_BYTES:
        raise SecurityError(f"Result payload exceeds size limit ({MAX_RESULT_BYTES} bytes)")
    required = {
        "schema_version",
        "session_id",
        "task_id",
        "adapter",
        "status",
        "started_at",
        "completed_at",
        "elapsed_ms",
        "exit_code",
        "summary",
        "changed_files",
        "verification",
        "usage",
        "error",
        "proposed_followups",
    }
    if set(data.keys()) != required:
        raise SecurityError(f"Result keys mismatch: {sorted(set(data.keys()) ^ required)}")
    if data["status"] not in RESULT_TERMINAL_STATES:
        raise SecurityError(f"Invalid result status: {data['status']!r}")
    if not isinstance(data["elapsed_ms"], int) or data["elapsed_ms"] < 0:
        raise SecurityError("elapsed_ms must be non-negative int")
