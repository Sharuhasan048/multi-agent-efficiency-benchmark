# Optional Integration Checks

This repository intentionally omits automated live-provider integration tests so cloning and running checks never spends subscription quota or executes untrusted model-generated code.

The original benchmark host executed the following manual checks outside the 54 benchmark runs:

1. **Codex CLI check**: verified `codex exec --ephemeral --no-read-memories --skip-git-repo-check --json --sandbox read-only` emits JSONL `turn.completed.usage` events.
2. **Antigravity headless CLI check**: verified `agy -p ... --effort low --sandbox --output-format json` returns structured usage fields and exits cleanly.
3. **KiCad CLI check**: ran `kicad-cli sch erc --format json` on `experiments/fixtures/kicad/divider.kicad_sch` (0 violations) and `erc_bench.kicad_sch` (2 `label_dangling` errors).
4. **KiCad MCP probe**: confirmed headless `agy` can call `kicad_get_version` (`10.0.9`).
5. **MATLAB batch check**: ran `matlab -batch` on `experiments/fixtures/matlab/rlc_step_verify.m` and the PID check driver without requiring `satk_initialize`.
6. **MATLAB MCP probe**: confirmed plugin loaded but could not attach without an open interactive MATLAB session running `satk_initialize`.

Run any live check only in an isolated sandbox with your own credentials and explicit opt-in.
