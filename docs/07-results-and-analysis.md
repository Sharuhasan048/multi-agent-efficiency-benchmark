# 07. Results and analysis

All figures below come from running `python analysis/analyze.py` on the published CSV files.

## Screening benchmark (36 runs, 4 task classes)

| Workflow | Correct | Median time | Codex input | Cached | Uncached | Codex output |
|---|---:|---:|---:|---:|---:|---:|
| A: Codex alone | 12/12 | 9.6 s | 194,534 | 113,152 | 81,382 | 1,004 |
| B: Direct delegation | 12/12 | 33.8 s | 494,556 | 317,820 | 176,736 | 1,364 |
| C: Session-reuse delegation | 12/12 | 34.5 s | 593,564 | 562,146 | 31,418 | 1,061 |

- **B vs. A**: Direct delegation was strictly worse on every metric (3.5x slower, 2.5x total Codex input, 2.2x uncached input, 1.36x Codex output, plus Antigravity usage).
- **C vs. A**: Session reuse lowered uncached Codex input from 81,382 to 31,418 (+69.0% median paired savings), but raised total Codex input 3.1x, cached input 5.0x, and median wall-clock time 3.6x.

Antigravity consumed 175,106 raw input and 7,996 output tokens across the 12 calls in B, and 580,269 raw input and 1,993 output tokens across the 12 calls in C (separate provider totals, not added to Codex).

## Larger engineering workloads (18 runs, 3 task classes)

| Workflow | Correct | Total time | Median time | Codex input | Cached | Uncached | Codex output |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: Codex resume | 6/9 | 275.0 s | 26.7 s | 197,943 | 154,590 | 43,353 | 5,460 |
| C: Delegation resume | 6/9 | 487.6 s | 49.3 s | 595,076 | 565,071 | 30,005 | 1,041 |

### Relative change (C vs. A)

- Elapsed time: **+77.3%** aggregate (275.0 s to 487.6 s); median paired savings **-76.6%**.
- Total Codex input: **+200.6%** aggregate (197,943 to 595,076); median paired savings **-96.7%**.
- Cached Codex input: **+265.5%** aggregate (154,590 to 565,071); median paired savings **-109.7%**.
- Uncached Codex input: **-30.8%** aggregate (43,353 to 30,005); median paired savings **+86.2%**.
- Codex output: **-80.9%** aggregate (5,460 to 1,041); median paired savings **+89.4%**.

Antigravity generated 9,010 incremental output tokens (including 2,979 thinking tokens) across the 9 calls in C. Observed Antigravity quota shifted from 94% to 93% weekly (-1%) and 75% to 73% five-hour (-2%) over those 9 runs.

## Larger workloads by task class

| Task class | Workflow | Correct | Median time | Codex uncached | Codex cached | Codex output |
|---|---|---:|---:|---:|---:|---:|
| `H_MATLAB_MODEL_DEBUG` | A | 3/3 | 34.0 s | 1,061 | 20,087 | 454 |
| `H_MATLAB_MODEL_DEBUG` | C | 3/3 | 45.5 s | 149 | 42,116 | 51 |
| `H_KICAD_SCH_FIX` | A | 0/3 | 24.3 s | 8,954 | 11,136 | 455 |
| `H_KICAD_SCH_FIX` | C | 0/3 | 61.0 s | 9,725 | 111,944 | 255 |
| `H_MULTIFILE_SOFTWARE` | A | 3/3 | 26.7 s | 1,306 | 21,206 | 918 |
| `H_MULTIFILE_SOFTWARE` | C | 3/3 | 38.1 s | 117 | 41,854 | 46 |

Both workflows solved all MATLAB PID and Python ledger tasks on the first try, and both failed all three KiCad schematic repair attempts.
