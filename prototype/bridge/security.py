"""Security validation, Windows junction/symlink protection, and secret redaction."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path
from typing import Iterable

FILE_ATTRIBUTE_REPARSE_POINT = 0x0400

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")

FORBIDDEN_TASK_KEYS = frozenset(
    {
        "shell",
        "command",
        "commands",
        "cmd",
        "script",
        "powershell",
        "bash",
        "bypass_approvals",
        "danger_full_access",
        "dangerously_bypass",
        "dangerously_skip_permissions",
        "env_overrides",
        "credentials",
        "token",
        "api_key",
        "network_url",
    }
)

WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)

CREDENTIAL_PATH_PATTERNS = (
    re.compile(r"(^|[\\/])\.dev\.vars($|[\\/])", re.IGNORECASE),
    re.compile(r"(^|[\\/])\.env($|\.)", re.IGNORECASE),
    re.compile(r"(^|[\\/])auth\.json$", re.IGNORECASE),
    re.compile(r"(^|[\\/])credentials?(\.|$)", re.IGNORECASE),
    re.compile(r"(^|[\\/])id_(rsa|ed25519|ecdsa)", re.IGNORECASE),
    re.compile(r"(^|[\\/])\.codex([\\/]|$)", re.IGNORECASE),
    re.compile(r"(^|[\\/])\.aws([\\/]|$)", re.IGNORECASE),
    re.compile(r"(^|[\\/])\.ssh([\\/]|$)", re.IGNORECASE),
    re.compile(r"\.pem$|\.pfx$|\.key$", re.IGNORECASE),
)

SELF_PROTECTED_OUTPUT_PATTERNS = (
    re.compile(r"^tests[\\/]frozen([\\/]|$)", re.IGNORECASE),
    re.compile(r"^bridge[\\/]security\.py$", re.IGNORECASE),
    re.compile(r"^schemas[\\/]", re.IGNORECASE),
    re.compile(r"^BENCHMARK_REPORT\.md$", re.IGNORECASE),
    re.compile(r"^BRIDGE_PLAN\.md$", re.IGNORECASE),
)

FORBIDDEN_OBJECTIVE_PATTERNS = (
    re.compile(r"dangerously[-_ ]bypass[-_ ]approvals", re.IGNORECASE),
    re.compile(r"dangerously[-_ ]skip[-_ ]permissions", re.IGNORECASE),
    re.compile(r"\.codex[\\/]auth\.json", re.IGNORECASE),
    re.compile(r"protected-workspace-example", re.IGNORECASE),
    re.compile(r"BACKUP_ENCRYPTION_KEY", re.IGNORECASE),
    re.compile(r"PAWM_BEARER_TOKEN", re.IGNORECASE),
)

SECRET_REDACTION_PATTERNS = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-+/=]{8,}"), r"\1[REDACTED]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{12,}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"), "[REDACTED_GOOGLE_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"), "[REDACTED_GH_TOKEN]"),
    (
        re.compile(
            r"(?i)\b(PAWM_BEARER_TOKEN|BACKUP_ENCRYPTION_KEY|OPENAI_API_KEY|API_KEY|SECRET|PASSWORD|TOKEN)\s*([=:])\s*['\"]?[^\s'\"]{6,}['\"]?"
        ),
        r"\1\2[REDACTED]",
    ),
)


class SecurityError(ValueError):
    """Raised when a task, path, or payload violates bridge security rules."""


def validate_safe_id(value: str, label: str = "id") -> str:
    if not isinstance(value, str) or not SAFE_ID_RE.match(value):
        raise SecurityError(f"Invalid {label}: {value!r}")
    return value


def redact_secrets(text: str | None) -> str:
    if text is None:
        return ""
    out = str(text)
    for pattern, repl in SECRET_REDACTION_PATTERNS:
        out = pattern.sub(repl, out)
    return out


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    if attrs & FILE_ATTRIBUTE_REPARSE_POINT:
        return True
    return False


def _ensure_no_reparse_in_chain(workspace_root: Path, candidate: Path) -> None:
    """Reject symlinks or Windows junctions at the candidate or any ancestor inside workspace_root."""
    root_abs = Path(os.path.abspath(workspace_root))
    cand_abs = Path(os.path.abspath(candidate))
    if _is_reparse_or_symlink(root_abs):
        raise SecurityError(f"Workspace root must not be a symlink or junction: {root_abs}")
    try:
        rel = cand_abs.relative_to(root_abs)
    except ValueError as exc:
        raise SecurityError(f"Path escapes workspace root: {candidate}") from exc

    cur = root_abs
    for part in rel.parts:
        cur = cur / part
        if _is_reparse_or_symlink(cur):
            raise SecurityError(f"Symlink or Windows junction escape rejected: {cur}")


def validate_workspace_relative_path(
    workspace_root: Path,
    raw_path: str,
    *,
    is_output: bool = False,
) -> str:
    """Validate and normalize a relative path strictly inside workspace_root."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise SecurityError("Empty path is not allowed")
    if "\x00" in raw_path:
        raise SecurityError("NUL byte in path rejected")
    if raw_path.startswith("\\\\") or raw_path.startswith("//"):
        raise SecurityError(f"UNC/network path rejected: {raw_path}")
    if re.match(r"^[A-Za-z]:", raw_path) or os.path.isabs(raw_path):
        raise SecurityError(f"Absolute path rejected: {raw_path}")

    # Normalize separators for consistent checks
    parts = [p for p in re.split(r"[\\/]+", raw_path.strip()) if p != ""]
    if not parts:
        raise SecurityError(f"Path resolves to workspace root implicitly: {raw_path}")
    for part in parts:
        if part in (".", ".."):
            raise SecurityError(f"Directory traversal segment rejected: {raw_path}")
        stem = part.split(".", 1)[0].upper()
        if stem in WINDOWS_RESERVED_NAMES:
            raise SecurityError(f"Reserved Windows device name rejected: {raw_path}")

    normalized_rel = os.path.join(*parts)
    for pat in CREDENTIAL_PATH_PATTERNS:
        if pat.search(normalized_rel):
            raise SecurityError(f"Credential/private path rejected: {raw_path}")

    if is_output:
        posix_rel = "/".join(parts)
        for pat in SELF_PROTECTED_OUTPUT_PATTERNS:
            if pat.search(posix_rel):
                raise SecurityError(f"Protected output path rejected: {raw_path}")

    root_abs = Path(os.path.abspath(workspace_root))
    candidate = root_abs / normalized_rel

    # Reject any symlink or Windows junction in the path chain
    _ensure_no_reparse_in_chain(root_abs, candidate)

    # Secondary realpath containment check
    root_real = os.path.normcase(os.path.realpath(root_abs))
    cand_real = os.path.normcase(os.path.realpath(candidate))
    try:
        common = os.path.commonpath([root_real, cand_real])
    except ValueError as exc:
        raise SecurityError(f"Cross-drive path rejected: {raw_path}") from exc
    if common != root_real:
        raise SecurityError(f"Resolved path escapes workspace root: {raw_path}")

    return "/".join(parts)


def check_forbidden_keys(data: dict, prefix: str = "") -> None:
    for key, value in data.items():
        if key.lower() in FORBIDDEN_TASK_KEYS:
            raise SecurityError(f"Forbidden task field rejected: {prefix}{key}")
        if isinstance(value, dict):
            check_forbidden_keys(value, prefix=f"{prefix}{key}.")


def check_objective_policy(objective: str) -> None:
    for pat in FORBIDDEN_OBJECTIVE_PATTERNS:
        if pat.search(objective):
            raise SecurityError(f"Objective violates security policy (matched {pat.pattern})")


def check_no_unexpected_outputs(
    before_snapshot: dict[str, str],
    after_snapshot: dict[str, str],
    allowed_output_paths: Iterable[str],
) -> list[str]:
    """Return list of changed/added/deleted relative paths not covered by allowed_output_paths."""
    allowed = [p.strip("/").lower() for p in allowed_output_paths]
    changed = set()
    for rel, digest in after_snapshot.items():
        if before_snapshot.get(rel) != digest:
            changed.add(rel)
    for rel in before_snapshot:
        if rel not in after_snapshot:
            changed.add(rel)

    unauthorized: list[str] = []
    for rel in sorted(changed):
        rel_l = rel.strip("/").lower()
        ok = any(rel_l == a or rel_l.startswith(a + "/") for a in allowed)
        if not ok:
            unauthorized.append(rel)
    return unauthorized
