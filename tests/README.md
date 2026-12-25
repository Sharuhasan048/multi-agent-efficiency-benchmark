# Test Suite

The test suite is split into offline deterministic unit tests and optional integration documentation. Routine execution never makes model calls or consumes provider quota.

## Unit tests (`tests/unit/`)

Run from the repository root:

```bash
python -m unittest discover -s tests/unit -p "test_bridge.py" -v
```

`test_bridge.py` contains 19 deterministic tests covering schema validation, ownership checks, digest integrity, duplicate claims, concurrent claiming, atomic publication, expiry, timeout and cancellation cleanup, crash recovery, path traversal and Windows junction protection, tool authorization, handoff limits, secret redaction, idle monitoring with zero model calls, honest `BLOCKED` reporting when `agy` is absent, and real Codex JSONL telemetry parsing.

### Observed outcome on the benchmark host

- 18 passed
- 1 skipped (`test_18_agy_adapter_reports_blocked_honestly_when_missing`, skipped because `agy` CLI was installed on that machine)
- 0 failed

On a machine without `agy` installed, test 18 runs and verifies the honest `BLOCKED` path.

## Integration tests (`tests/integration/`)

Optional live CLI checks are documented in [integration/README.md](integration/README.md). They are intentionally excluded from automated runs because they require local provider accounts, KiCad, or MATLAB.
