# Does Multi-Agent AI Orchestration Actually Save Tokens?

**Subtitle:** An empirical evaluation of Codex CLI and Antigravity CLI across 54 engineering benchmark runs.

**Type:** Independent experimental technical report
**Repository:** https://github.com/Sharuhasan048/multi-agent-efficiency-benchmark

## Abstract

This report evaluates whether delegating code generation from Codex CLI to Antigravity CLI (`agy`) reduces elapsed time, token consumption, or error rates on bounded software, control-simulation, and electronic design automation (EDA) tasks. Across 54 randomized observations spanning 7 task classes, direct delegation (fresh sessions per stage) performed worse than Codex alone on every measured metric. When session reuse was enabled for both workflows on larger multi-file tasks (`n = 9` per workflow), delegation reduced Codex output tokens by 80.9% aggregate (89.4% median paired) and uncached Codex input by 30.8% aggregate (86.2% median paired), while increasing total Codex input by 200.6% and wall-clock time by 77.3%. Both workflows passed the same 6 of 9 independent acceptance checks. Neither CLI emitted per-call monetary or credit telemetry, so financial savings remain unverified. Based on the pre-registered adoption rule, delegation is rejected as a default workflow for these workloads.

## Keywords

multi-agent orchestration, LLM token accounting, Codex CLI, Antigravity CLI, KiCad ERC, MATLAB batch evaluation, empirical software engineering

## 1. Introduction

Splitting engineering work between a planning/reviewing agent and an execution agent is a common pattern in modern AI coding setups. Its practical value depends on whether reduced primary-agent output offsets startup latency, repeated context loads, serialization overhead, and secondary-agent consumption. Rather than building permanent background infrastructure first, this study tests two agents directly on reproducible engineering fixtures with external verification.

## 2. Problem statement

When an engineer uses subscription-backed CLI coding agents across Python, MATLAB, and KiCad projects, two risks arise: paying extra latency and context overhead for unnecessary handoffs, and mistaking shifted token counts for lower total cost. A reliable decision requires separating provider counters, verifying cumulative versus incremental telemetry, and scoring candidate outputs independently of model self-reports.

## 3. Research questions

1. Does delegating implementation from Codex CLI to Antigravity CLI reduce wall-clock execution time?
2. How does delegation change Codex total input, cached input, uncached input, and output tokens when compared against an equal session-reuse baseline?
3. Does multi-agent separation improve independent correctness on engineering tasks?
4. Do CLI tool integrations (`kicad-cli`, `matlab -batch`, MCP servers) expose practical constraints that affect orchestration?

## 4. Hypothesis

Delegating bounded implementation work from Codex CLI to Antigravity CLI will reduce Codex token consumption without reducing correctness or introducing severe latency regressions. The pre-specified adoption rule required at least 20% lower execution time or comparable verified cost with unchanged correctness.

## 5. Experimental environment

All runs executed on a single Windows workstation (`Windows 10/11`, PowerShell `5.1`) using:

- Python `3.15.0` (standard library for analysis and unit tests; `matplotlib 3.11.2` for SVG generation)
- Codex CLI `0.180.0-alpha.5` (non-interactive `codex exec`)
- Antigravity CLI `1.6.4` (headless `agy -p --effort low --sandbox --output-format json`)
- KiCad `10.0.9` (`kicad-cli sch erc --format json`)
- MATLAB `R2025b Update 7` (`25.2.0.3360999`, `matlab -batch`)

Absolute local paths, usernames, account tokens, and session identifiers are excluded from the published archive.

## 6. System architecture

Three workflow topologies were implemented and compared:

- **Workflow A (Single-agent baseline):** One Codex CLI call produces structured JSON or candidate files. Used fresh sessions in screening (`A_codex_only`) and reused one session per pair in larger workloads (`A_codex_resume`).
- **Workflow B (Direct delegation, screening only):** Fresh Codex planning call, fresh Antigravity execution call, and fresh Codex review call with no session carryover.
- **Workflow C (Session-reuse delegation):** Reused Codex and Antigravity sessions across turns to keep instruction prefixes cached.

## 7. Implementation

Before benchmarking, a one-shot Python bridge prototype (`prototype/bridge/`) was built to enforce structured contracts and safe subprocess execution. Its deterministic unit test suite (`tests/unit/test_bridge.py`, zero model calls) verifies 19 behaviors including JSON schema validation, owner and SHA-256 digest checks, exclusive claiming under concurrency, duplicate prevention, atomic publication, expiry, timeout and cancellation tree cleanup, crash recovery into `UNKNOWN_OUTCOME`, directory traversal and Windows junction blocking, unauthorized tool/output rejection, handoff limits, secret redaction, idle monitoring with zero model calls, honest `BLOCKED` reporting when `agy` is missing, and Codex JSONL telemetry parsing. On the benchmark host, 18 tests passed and 1 (`test_18_agy_adapter_reports_blocked_honestly_when_missing`) skipped because `agy` was installed.

## 8. Experimental design

Two randomized-block experiments produced 54 observations:

- **Screening benchmark (`n = 36`):** 3 workflows (A, B, C) x 4 task classes (`T_PY_CORRECTION`, `T_MATLAB_RLC_ANALYSIS`, `T_KICAD_ERC_VALIDATE`, `T_ENGINEERING_SPEC`) x 3 pairs.
- **Larger engineering benchmark (`n = 18`):** 2 session-reusing workflows (`A_codex_resume`, `C_delegation_resume`) x 3 multi-file task classes (`H_MATLAB_MODEL_DEBUG`, `H_KICAD_SCH_FIX`, `H_MULTIFILE_SOFTWARE`) x 3 pairs. Each pair initialized fresh isolated sessions for A and C and shuffled task order.

All implementation prompts explicitly prohibited tool calls (`Do not run any tools.`). An external Python harness applied returned files inside isolated temporary directories and scored them afterward. In `C_delegation_resume`, Codex planning received only the task class label, Antigravity received the plan and full prompt, and the final Codex call acknowledged the external scorer verdict rather than inspecting generated source files directly.

## 9. Evaluation metrics

Metrics recorded per run include wall-clock time (`total_ms`), stage timings (`plan_ms`, `exec_ms`, `handoff_ms`, `verify_ms`), independent correctness (`correct`), Codex incremental tokens (`input`, `cached`, `uncached`, `output`, `reasoning`), and raw Antigravity tokens (`input_tokens`, `cache_read_tokens`, `output_tokens`, `thinking_tokens`).

Relative savings are defined as:

```text
Savings (%) = (Baseline - Candidate) / Baseline * 100
```

Both median paired savings (equal weight per matched task/pair) and aggregate-total savings (summed across runs) are reported. Cross-provider token counts are never summed.

## 10. Results

### 10.1 Screening benchmark (36 observations)

| Workflow | Correct | Median time | Codex input | Cached | Uncached | Codex output |
|---|---:|---:|---:|---:|---:|---:|
| `A_codex_only` | 12/12 | 9.6 s | 194,534 | 113,152 | 81,382 | 1,004 |
| `B_direct_delegation` | 12/12 | 33.8 s | 494,556 | 317,820 | 176,736 | 1,364 |
| `C_session_reuse_delegation` | 12/12 | 34.5 s | 593,564 | 562,146 | 31,418 | 1,061 |

Antigravity totals (reported separately): `B` consumed 175,106 raw input and 7,996 output tokens; `C` consumed 580,269 raw input and 1,993 output tokens.

### 10.2 Larger engineering benchmark (18 observations)

All 54 cumulative-versus-incremental Codex token checks across the 6 sessions (18 turns x 3 counters) reconciled exactly.

| Workflow | Correct | Total time | Median time | Codex input | Cached | Uncached | Codex output |
|---|---:|---:|---:|---:|---:|---:|---:|
| `A_codex_resume` | 6/9 | 275.0 s | 26.7 s | 197,943 | 154,590 | 43,353 | 5,460 |
| `C_delegation_resume` | 6/9 | 487.6 s | 49.3 s | 595,076 | 565,071 | 30,005 | 1,041 |

Relative comparison (`C_delegation_resume` vs. `A_codex_resume`):

- Elapsed time: **+77.3%** aggregate (**-76.6%** median paired savings).
- Total Codex input: **+200.6%** aggregate (**-96.7%** median paired savings).
- Cached Codex input: **+265.5%** aggregate (**-109.7%** median paired savings).
- Uncached Codex input: **-30.8%** aggregate (**+86.2%** median paired savings).
- Codex output: **-80.9%** aggregate (**+89.4%** median paired savings).

Antigravity generated 9,010 incremental output tokens (2,979 thinking tokens) across the 9 calls in `C_delegation_resume`.

## 11. Discussion

The gap between 86.2% median paired uncached savings and 30.8% aggregate uncached savings comes from cold initialization on turn 1. Warm turns in `C` used only 117 to 197 uncached Codex tokens compared with 985 to 1,383 in `A`, but turn 1 cold loads (9,440 to 9,996 tokens in `C`) dominated the 9-run sum. Meanwhile, the 80.9% drop in Codex output reflects responsibility transfer to Antigravity and narrower Codex prompts, not total elimination of token generation.

## 12. Threats to validity

- Small sample size (3 repetitions per task class, single Windows machine).
- Session carryover across tasks and repetitions in screening workflow C, and across tasks within a pair in the larger experiment.
- Missing per-call USD cost and quota weight telemetry.
- Unpinned backend model versions across CLI invocations.
- Single-shot constraint prohibiting tool use during generation.
- Asymmetric prompt scope between Codex and Antigravity in workflow C.
- No three-agent topology or persistent listener was benchmarked.

## 13. Failure analysis

1. **KiCad schematic repair (0/3 both workflows):** While screening runs identified the 2 `label_dangling` errors (`SIG_IN`, `SIG_OUT`) 12/12 times, larger repair attempts left 2, 2, and 2 ERC violations for `A` and 4, 2, and 2 violations for `C`. Single-shot S-expression generation lacks the feedback loop required to fix structural netlist/schematic syntax. Zero ERC violations alone would also not guarantee electrical correctness.
2. **MATLAB R2025b teardown crash:** Preliminary `-batch` runs intermittently exited with code 3 (`std::terminate()` in `mwddux_matlab.dll`) after printing correct metrics. Adding `pause(0.5)` before script exit allowed all 6 larger-task verification runs to exit with code 0. This is recorded as an observed workaround, not a permanent fix.
3. **MATLAB MCP attachment:** `matlab` MCP required an open interactive MATLAB session running `satk_initialize` (`--matlab-session-mode=existing`). Headless `agy` could detect the plugin but could not attach without that interactive session.

## 14. Conclusions

Delegation did not satisfy the adoption threshold. Direct delegation was strictly dominated across every metric on screening tasks. Session-reuse delegation matched correctness on larger tasks while adding 77.3% elapsed time and tripling total Codex input, with unverified financial benefit. Codex alone (with session reuse) remains the recommended default for these engineering workloads.

## 15. Future work

- Benchmark identical tool-enabled edit-check-repair loops (`kicad-cli`, `matlab -batch`, `unittest`).
- Evaluate larger multi-hour refactoring tasks where output offload may amortize startup latency.
- Use metered API endpoints reporting exact per-call USD cost and pinned model IDs.
- Provide full generated diffs to the reviewing agent to test independent code review.

## 16. References

- OpenAI Codex CLI documentation (non-interactive `codex exec` mode): https://developers.openai.com/codex/cli
- Google Antigravity CLI headless documentation: https://antigravity.google/docs/cli/headless/
- KiCad command-line interface documentation (`kicad-cli sch erc`): https://docs.kicad.org/
- MathWorks MATLAB batch execution documentation (`matlab -batch`): https://www.mathworks.com/help/matlab/ref/matlabwindows.html
- Repository dataset and reproducible scripts: [results/](results/), [analysis/](analysis/), [REPRODUCIBILITY.md](REPRODUCIBILITY.md)
