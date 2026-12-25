# Summary of Findings

All numbers below are produced directly by `python analysis/analyze.py` from `results/screening.csv` and `results/heavy-workloads.csv`.

## Screening benchmark (36 observations)

| Workflow | Correct | Median time | Codex input | Cached | Uncached | Codex output |
|---|---:|---:|---:|---:|---:|---:|
| A: Codex alone | 12/12 | 9.6 s | 194,534 | 113,152 | 81,382 | 1,004 |
| B: Direct delegation | 12/12 | 33.8 s | 494,556 | 317,820 | 176,736 | 1,364 |
| C: Session-reuse delegation | 12/12 | 34.5 s | 593,564 | 562,146 | 31,418 | 1,061 |

Direct delegation (B) was strictly worse than Codex alone (A) on every metric. Session-reuse delegation (C) cut Codex uncached input tokens from 81,382 to 31,418, but multiplied total Codex input 3.1x, cached input 5.0x, and median wall-clock time 3.6x.

## Larger engineering workloads (18 observations)

| Workflow | Correct | Total time | Median time | Codex input | Cached | Uncached | Codex output |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: Codex resume | 6/9 | 275.0 s | 26.7 s | 197,943 | 154,590 | 43,353 | 5,460 |
| C: Delegation resume | 6/9 | 487.6 s | 49.3 s | 595,076 | 565,071 | 30,005 | 1,041 |

All 54 cumulative-versus-incremental checks across the 6 Codex sessions (18 turns x 3 counters) reconciled exactly.

### C vs. A relative comparison

| Metric | Median paired savings | Aggregate savings | Aggregate change |
|---|---:|---:|---:|
| Wall-clock time | -76.6% | -77.3% | +77.3% |
| Total Codex input | -96.7% | -200.6% | +200.6% |
| Cached Codex input | -109.7% | -265.5% | +265.5% |
| Uncached Codex input | +86.2% | +30.8% | -30.8% |
| Codex output | +89.4% | +80.9% | -80.9% |

## Engineering task outcomes (larger workloads)

- `H_MATLAB_MODEL_DEBUG`: 3/3 passed for both A and C (`rc=0`, metrics matched reference values with `pause(0.5)` before exit).
- `H_MULTIFILE_SOFTWARE`: 3/3 passed for both A and C (`unittest_rc=0`).
- `H_KICAD_SCH_FIX`: 0/3 passed for both A and C (A produced 2, 2, and 2 ERC violations; C produced 4, 2, and 2 ERC violations).

## Verdict

Keep Codex alone as the default workflow for these engineering tasks. Delegation did not improve correctness, increased elapsed time by 77.3%, tripled total Codex input, and provided no verified financial savings.
