# 08. Failure analysis

## KiCad schematic repair failed for both workflows (0/3 each)

In the screening benchmark, both workflows correctly identified the two `label_dangling` errors (`SIG_IN` and `SIG_OUT`) in 12/12 runs. In the larger benchmark, neither workflow could repair `filter_stage.kicad_sch` so that `kicad-cli sch erc` reported zero violations.

Observed violation counts from the external scorer:

| Pair | `A_codex_resume` | `C_delegation_resume` |
|---:|---:|---:|
| 1 | `erc_violations=2` | `erc_violations=4` |
| 2 | `erc_violations=2` | `erc_violations=2` |
| 3 | `erc_violations=2` | `erc_violations=2` |

Two structural causes explain the failure:

1. **No iterative edit-check-repair loop**: prompts prohibited tool calls, so agents produced raw KiCad 10 S-expressions in a single pass without running `kicad-cli sch erc` to inspect exact errors.
2. **ERC alone is insufficient**: the prompt included a hint suggesting a `no_connect` marker or a wire between labels. Even if an attempt had reached zero ERC violations by shorting `V_IN` to `V_OUT`, zero ERC violations would not prove electrical correctness.

## MATLAB R2025b shutdown crash (separate from numerical correctness)

During preliminary `-batch` runs on MATLAB R2025b Update 7 (`25.2.0.3360999`), the process intermittently terminated with `EXIT=3` (`std::terminate()` inside `mwddux_matlab.dll` during threadpool teardown) after printing correct numerical results.

Adding `pause(0.5)` before script exit allowed teardown to finish cleanly (`rc=0` across all 6 larger-task MATLAB verification runs). Because the underlying crash occurred in vendor teardown code and the scorer evaluated printed metrics, `pause(0.5)` is documented as an observed workaround, not a permanent vendor fix.

## MATLAB MCP attachment limitation

Probes in both host and headless `agy` sessions confirmed that the `matlab` MCP plugin loaded, but could not attach (`failed to attach to MATLAB session`) because it runs with `--matlab-session-mode=existing` and requires an open interactive MATLAB GUI window running `satk_initialize`. Standalone `matlab -batch` execution did not require `satk_initialize`.

## Output reduction is workload transfer

Codex output dropped from 5,460 to 1,041 tokens (-80.9%) on the larger tasks, but Antigravity generated 9,010 incremental output tokens (including 2,979 thinking tokens) during those same runs. Lower Codex output shows that generation moved to a different provider, not that total compute disappeared.
