# Reproducibility

This repository separates offline verification from live model execution. Reproducing all statistics, tables, and charts requires zero accounts, zero API keys, and zero model calls.

## 1. Offline statistical analysis (standard library only)

Requires Python 3.10+.

```bash
python analysis/analyze.py
```

This script:
- Validates row counts (36 screening, 18 larger workloads) and balanced task pairing.
- Checks `input == cached + uncached` on every Codex row.
- Reconciles cumulative vs. incremental Codex counters across all 6 larger-task sessions (54/54 checks).
- Writes `results/summary.json` and prints summary tables to stdout.

## 2. Regenerate SVG charts

Requires `matplotlib` (`analysis/requirements.txt`).

```bash
pip install -r analysis/requirements.txt
python analysis/generate_charts.py
```

This overwrites all 9 SVG files in `assets/` deterministically with metadata stripped.

## 3. Run deterministic unit tests (zero model calls)

```bash
python -m unittest discover -s tests/unit -p "test_bridge.py" -v
```

Expected outcome:
- 19 tests discovered.
- 18 passed, 1 skipped on hosts where `agy` CLI is installed (`test_18_agy_adapter_reports_blocked_honestly_when_missing`).
- 19 passed, 0 skipped on hosts where `agy` CLI is absent.

## 4. Optional external engineering checks

These are not automated because they require local engineering tools:
- KiCad ERC check: `kicad-cli sch erc --format json experiments/fixtures/kicad/erc_bench.kicad_sch`
- Python ledger acceptance test: run `experiments/acceptance-tests/test_heavy_ledger.py` against a candidate directory inside an isolated temp folder.
- MATLAB batch check: run `experiments/fixtures/matlab/rlc_step_verify.m` or `run_checks.m` via `matlab -batch` (do not run untrusted model-generated code outside an isolated sandbox).

## 5. Live provider benchmarks (opt-in only)

Live benchmark scripts are intentionally omitted from automatic execution so reproducing the study never consumes subscription quota. Refer to [experiments/prompts/task-prompts-and-scoring.md](experiments/prompts/task-prompts-and-scoring.md) for exact prompts and scoring functions.
