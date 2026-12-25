# 04. Implementation

Before running comparative benchmarks, I built a one-shot local Python bridge prototype (`prototype/bridge/`) to enforce strict validation, isolation, and failure handling.

## Prototype safeguards

- **Task and schema validation**: incoming tasks must match `prototype/schemas/task.schema.json`, declare an authorized owner, and carry a matching SHA-256 authorization digest.
- **Duplicate and concurrent execution control**: exclusive claim locks prevent duplicate delivery and ensure exactly one worker claims a task under concurrency.
- **Atomic publication**: task and result files are written atomically so interrupted temporary files are ignored.
- **Process lifecycle**: timeouts and cancellation signals terminate child process trees cleanly. Crash recovery transitions interrupted runs to `UNKNOWN_OUTCOME` without automatic retry.
- **Security boundaries**: workspace-relative path validation blocks directory traversal, UNC paths, and Windows junctions. Unauthorized tool requests and outputs outside the allowed path list are rejected.
- **Handoff limits and redaction**: `max_handoffs` bounds delegation depth, and regex redaction strips token-like strings from logs and summaries.
- **Zero-cost idle monitoring**: idle loops never invoke model calls.

Diagram source: [../architecture/task-lifecycle.mmd](../architecture/task-lifecycle.mmd).

## CLI and tool integration findings

- **Codex CLI (`0.180.0-alpha.5`)**: invoked non-interactively via `codex exec` with `--json` JSONL output and `--sandbox read-only`.
- **Antigravity CLI (`1.6.4`)**: invoked headlessly via `agy -p ... --effort low --sandbox --output-format json`.
- **KiCad CLI (`10.0.9`)**: executed offline via `kicad-cli sch erc --format json` for ERC checks. KiCad MCP was also verified reachable from headless `agy`.
- **MATLAB (`R2025b Update 7`)**: `matlab -batch` ran numerical verification scripts directly without requiring `satk_initialize`. The `matlab` MCP server ran with `--matlab-session-mode=existing` and failed to attach without an interactive MATLAB GUI session running `satk_initialize`.

## Unit test suite verification

The deterministic suite (`tests/unit/test_bridge.py`) uses `FakeAdapter` and makes zero model calls:

- 19 total tests
- 18 passed
- 1 skipped (`test_18_agy_adapter_reports_blocked_honestly_when_missing`, skipped when `agy` is installed on the host)
- 0 failed
