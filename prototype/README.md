# Prototype Bridge

This directory contains the sanitized one-shot Python prototype used to validate structured task execution between Codex CLI and Antigravity CLI (`agy`).

## Contents

- `bridge/models.py`: task validation, JSON schema enforcement, SHA-256 authorization digest checks, atomic file publication, and session duration handling.
- `bridge/security.py`: workspace-relative path validation, directory traversal blocking, UNC path blocking, Windows junction protection, and secret redaction.
- `bridge/state_store.py`: exclusive claim locks, duplicate execution prevention, crash recovery, and `UNKNOWN_OUTCOME` handling without automatic retry.
- `bridge/process_ctl.py`: subprocess timeout handling, cancellation, and child process tree cleanup.
- `bridge/adapters.py`: CLI wrappers for Codex CLI (`codex exec`), Antigravity CLI (`agy -p`), and a deterministic `FakeAdapter` for offline tests.
- `bridge/runner.py`: end-to-end one-shot task runner that enforces handoff limits, allowed tools, and output validation.
- `schemas/task.schema.json` and `schemas/result.schema.json`: JSON schemas defining the task and result contracts.

## Runtime discovery

Tool paths are discovered via `PATH` or standard user-local environment variables (`LOCALAPPDATA`) rather than hardcoded absolute paths. Running live provider calls is opt-in and never triggered by the unit test suite.
