# Does Multi-Agent AI Orchestration Actually Save Tokens?

An empirical evaluation of Codex CLI and Antigravity CLI across 54 engineering benchmark runs.

![Research overview showing 54 benchmark runs, 7 task classes, 2 agents, and the NO-GO verdict](assets/research-overview.svg)

## Abstract

Splitting coding tasks across two AI agents (one planning and reviewing, another writing code) is frequently assumed to lower token use or speed up delivery. I tested that assumption directly across 54 randomized benchmark runs covering Python, MATLAB, and KiCad tasks. On the larger multi-file workloads with session reuse enabled for both workflows, delegating code generation from Codex CLI to Antigravity CLI cut Codex output tokens by 80.9% and uncached Codex input by 30.8% aggregate (86.2% median paired), but tripled total Codex input (+200.6%), increased wall-clock time by 77.3%, and left correctness unchanged (6/9 vs. 6/9). Neither provider exposed per-call USD or credit billing, so monetary savings remain unverified. Keep Codex alone as the default workflow for tasks of this scale.

## Key findings

| Experiment and workflow | Correct | Elapsed time | Codex input | Cached | Uncached | Codex output |
|---|---:|---:|---:|---:|---:|---:|
| Screen A: Codex alone | 12/12 | 9.6 s median | 194,534 | 113,152 | 81,382 | 1,004 |
| Screen B: Direct delegation | 12/12 | 33.8 s median | 494,556 | 317,820 | 176,736 | 1,364 |
| Screen C: Session-reuse delegation | 12/12 | 34.5 s median | 593,564 | 562,146 | 31,418 | 1,061 |
| Larger A: Codex resume | 6/9 | 26.7 s median (275.0 s sum) | 197,943 | 154,590 | 43,353 | 5,460 |
| Larger C: Delegation resume | 6/9 | 49.3 s median (487.6 s sum) | 595,076 | 565,071 | 30,005 | 1,041 |

Token counts are totals per workflow row. Antigravity tokens are tracked separately in the CSVs and are never added to Codex totals.

## Research motivation and hypothesis

Before building a persistent background listener, installing a permanent skill, or experimenting with three agents, I tested two agents on bounded engineering work. The working hypothesis was that offloading implementation to Antigravity CLI would lower Codex usage without harming correctness or adding severe latency. The adoption threshold required at least 20% lower time or comparable verified cost with unchanged correctness.

Details: [docs/01-research-motivation.md](docs/01-research-motivation.md) and [docs/02-hypothesis.md](docs/02-hypothesis.md).

## Single-agent and multi-agent architecture

![Comparison of Codex alone, direct delegation, and session-reuse delegation workflows](assets/workflow-comparison.svg)

A local Python harness orchestrated three workflow shapes using official non-interactive CLIs (`codex exec` and `agy -p`):

- **Workflow A (Codex alone)**: one Codex call generates candidate JSON or files; the external harness scores the result.
- **Workflow B (Direct delegation)**: fresh Codex plan, fresh Antigravity execution, fresh Codex review (screening only).
- **Workflow C (Session-reuse delegation)**: both agents reuse sessions across tasks to preserve warm context.

Details: [docs/03-system-architecture.md](docs/03-system-architecture.md) and [architecture/](architecture/).

## Experimental design

Two randomized-block experiments produced 54 observations on Windows with Codex CLI `0.180.0-alpha.5`, Antigravity CLI `1.6.4`, KiCad `10.0.9`, and MATLAB `R2025b Update 7`:

1. **Screening (36 runs)**: 3 workflows x 4 task classes x 3 pairs.
2. **Larger workloads (18 runs)**: 2 session-reusing workflows (`A_codex_resume` vs. `C_delegation_resume`) x 3 multi-file task classes x 3 pairs, with fresh isolated sessions per pair.

All implementation prompts instructed agents not to run tools (`Do not run any tools.`). An external Python scorer validated every output independently. See [docs/05-experimental-methodology.md](docs/05-experimental-methodology.md) and [experiments/prompts/task-prompts-and-scoring.md](experiments/prompts/task-prompts-and-scoring.md).

## Benchmark task matrix

| Experiment | Task class | Description | External scorer |
|---|---|---|---|
| Screening | `T_PY_CORRECTION` | Fix weighted-mean division and validation bugs | Python unit checks |
| Screening | `T_MATLAB_RLC_ANALYSIS` | Compute 6 underdamped series RLC step metrics | Ground truth from MATLAB R2025b `-batch` |
| Screening | `T_KICAD_ERC_VALIDATE` | Identify 2 dangling labels and RC text params | Exact JSON verification |
| Screening | `T_ENGINEERING_SPEC` | Emit first-order RC low-pass filter spec | Tolerance check vs. analytical values |
| Larger | `H_MATLAB_MODEL_DEBUG` | Fix 4 bugs across 2 MATLAB PID simulation files | MATLAB R2025b `-batch` check driver |
| Larger | `H_MULTIFILE_SOFTWARE` | Fix 4 bugs across 3 Python ledger files | Frozen `unittest` suite |
| Larger | `H_KICAD_SCH_FIX` | Clear 2 `label_dangling` errors in a KiCad 10 schematic | `kicad-cli sch erc --format json` |

## Performance visualizations

![Execution time comparison across screening and larger workloads](assets/execution-time.svg)

![Stacked cached and uncached Codex input tokens](assets/token-distribution.svg)

![Codex output token reduction alongside separate Antigravity output totals](assets/output-token-reduction.svg)

![Session reuse effect on incremental cached and uncached Codex input](assets/session-reuse.svg)

## Token accounting findings

Probes of `codex exec resume` confirmed that `turn.completed.usage` reports cumulative totals across resumed turns. Per-task usage in the larger benchmark was computed as turn-over-turn deltas and reconciled exactly across all 6 Codex sessions (54/54 checks).

Using `Savings (%) = (Baseline - Candidate) / Baseline * 100` on the larger workloads (`C` vs. `A`):

- **Uncached Codex input**: **86.2% median paired savings**, **30.8% aggregate savings** (43,353 to 30,005). Cold turn 1 loads dominate the sum while warm turns drop sharply.
- **Codex output**: **89.4% median paired savings**, **80.9% aggregate savings** (5,460 to 1,041).
- **Total Codex input**: **-96.7% median paired savings**, **-200.6% aggregate savings** (197,943 to 595,076).
- **Elapsed time**: **-76.6% median paired savings**, **-77.3% aggregate savings** (275.0 s to 487.6 s).

In `agy 1.6.4`, `usage.cache_read_tokens` accumulates across internal and resumed turns and can exceed `usage.input_tokens`. Raw `agy` fields are reported separately without computing a misleading negative uncached total. Details: [docs/06-token-accounting.md](docs/06-token-accounting.md).

## MATLAB and KiCad engineering results

![Correctness comparison heatmap across all 7 task classes](assets/correctness-comparison.svg)

![Larger workload comparison by task class](assets/engineering-results.svg)

- **MATLAB PID debugging**: 3/3 passed for both A and C (`rc=0`).
- **Python 3-file ledger**: 3/3 passed for both A and C (`unittest_rc=0`).
- **KiCad schematic repair**: 0/3 passed for both A and C.
- **Tool probes outside the 54 runs**: KiCad MCP was reachable via headless `agy` (`10.0.9`). MATLAB `matlab -batch` worked without `satk_initialize`, while `matlab` MCP could not attach without an open interactive MATLAB window running `satk_initialize`.

## Failure analysis

Every screening run identified the two `label_dangling` errors (`SIG_IN`, `SIG_OUT`), yet all six repair attempts on `filter_stage.kicad_sch` failed `kicad-cli sch erc`: A left 2, 2, and 2 violations; C left 4, 2, and 2 violations. Without tool calls and iterative check-repair loops, single-shot S-expression generation could not converge. Even passing ERC alone would not prove electrical correctness.

Separately, MATLAB R2025b Update 7 exhibited an intermittent teardown crash (`EXIT=3`, `mwddux_matlab.dll`) after printing valid metrics during preliminary `-batch` runs. Adding `pause(0.5)` before exit produced `rc=0` across all 6 larger-task MATLAB checks; this is an observed workaround, not a confirmed vendor fix.

Details: [docs/08-failure-analysis.md](docs/08-failure-analysis.md).

## Final adoption decision

![Adoption decision matrix comparing baseline, direct delegation, and session-reuse delegation](assets/decision-matrix.svg)

**Decision: do not adopt delegation as the default workflow.** Keep Codex alone (with session reuse for multi-turn continuity) for small, medium, and bounded multi-file tasks. Do not build a persistent listener or add a third agent based on these results.

## Research limitations

Only 3 repetitions per task class were run on a single Windows machine. Screening workflow C carried session context across tasks and repetitions. In the larger delegated workflow, Codex planning saw only the task class and final review saw only the scorer verdict. Prompts forbade tool use, model identifiers were not pinned, and no monetary cost telemetry was available. Full list: [docs/09-limitations.md](docs/09-limitations.md).

## Reproduction instructions

Reproduce all numbers, charts, and deterministic prototype unit tests offline with zero model calls:

```bash
python analysis/analyze.py
pip install -r analysis/requirements.txt
python analysis/generate_charts.py
python -m unittest discover -s tests/unit -p "test_bridge.py" -v
```

Unit test suite result on the benchmark host: **19 tests total (18 passed, 1 skipped, 0 failed)**. Test 18 skips when `agy` CLI is installed and tests honest `BLOCKED` reporting when it is absent. See [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## Repository navigation

- [RESEARCH_REPORT.md](RESEARCH_REPORT.md): formal technical report.
- [REPRODUCIBILITY.md](REPRODUCIBILITY.md): offline reproduction guide.
- [docs/](docs/): 10 focused technical chapters (`01` through `10`).
- [architecture/](architecture/): Mermaid workflow and lifecycle diagrams.
- [prototype/](prototype/): sanitized one-shot Python bridge and JSON schemas.
- [experiments/](experiments/): fixtures, prompts, scorers, and frozen acceptance tests.
- [tests/](tests/): offline deterministic unit tests and integration notes.
- [results/](results/): sanitized CSVs, `summary.json`, data dictionary, and findings.
- [analysis/](analysis/): offline statistical analyzer and SVG chart generator.
- [assets/](assets/): 9 reproducible SVG figures.

## Future research

Future experiments should allow both workflows identical iterative tool-feedback loops (`kicad-cli`, `matlab -batch`, `unittest`), test longer multi-hour refactors, use metered API billing for exact USD cost, and give reviewing agents full diffs rather than scorer verdicts. See [docs/10-conclusion-and-future-work.md](docs/10-conclusion-and-future-work.md).

## Authorship and AI-assistance disclosure

This independent empirical study was initiated and directed by the repository owner (`Sharuhasan048`), who defined the research question, workloads, and adoption criteria. Codex CLI and Antigravity CLI served as the experimental subjects and assisted with prototype implementation, benchmark scripting, offline analysis drafting, and documentation preparation. All published numbers were recomputed deterministically from the sanitized CSV files.

## Citation

See [CITATION.cff](CITATION.cff) for privacy-safe citation metadata.
