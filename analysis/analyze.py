"""Offline statistical analysis for the 54-run multi-agent efficiency benchmark.

Uses only the Python 3.10+ standard library. Makes zero model calls.
Reads:
  results/screening.csv
  results/heavy-workloads.csv
Writes:
  results/summary.json
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import median
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _paired_savings_pct(baseline: list[float], candidate: list[float]) -> dict[str, float]:
    pcts = [100.0 * (b - c) / b for b, c in zip(baseline, candidate) if b != 0]
    agg_pct = 100.0 * (sum(baseline) - sum(candidate)) / sum(baseline) if sum(baseline) else 0.0
    agg_change = 100.0 * (sum(candidate) - sum(baseline)) / sum(baseline) if sum(baseline) else 0.0
    return {
        "median_paired_savings_pct": round(median(pcts), 1),
        "min_paired_savings_pct": round(min(pcts), 1),
        "max_paired_savings_pct": round(max(pcts), 1),
        "aggregate_savings_pct": round(agg_pct, 1),
        "aggregate_change_pct": round(agg_change, 1),
    }


def _summarize_rows(rows: list[dict[str, str]], fields: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "n": len(rows),
        "ok": sum(r["ok"] == "True" for r in rows),
        "correct": sum(r["correct"] == "True" for r in rows),
    }
    for f in fields:
        vals = [int(r[f]) for r in rows if r.get(f, "") != ""]
        out[f] = {
            "sum": sum(vals),
            "median": median(vals) if vals else 0,
            "min": min(vals) if vals else 0,
            "max": max(vals) if vals else 0,
        }
    return out


def analyze_screening() -> dict[str, Any]:
    rows = _load_csv(RESULTS_DIR / "screening.csv")
    assert len(rows) == 36, f"Expected 36 screening rows, got {len(rows)}"

    workflows = ["A_codex_only", "B_direct_delegation", "C_session_reuse_delegation"]
    codex_fields = [
        "total_ms",
        "plan_ms",
        "exec_ms",
        "handoff_ms",
        "verify_ms",
        "codex_input_tokens",
        "codex_cached_tokens",
        "codex_uncached_tokens",
        "codex_output_tokens",
        "codex_reasoning_tokens",
    ]
    agy_fields = ["agy_input_tokens", "agy_cache_read_tokens", "agy_output_tokens", "agy_thinking_tokens"]

    by_wf: dict[str, dict[tuple[str, int], dict[str, str]]] = {w: {} for w in workflows}
    for r in rows:
        wf = r["workflow"]
        key = (r["task_class"], int(r["pair"]))
        assert key not in by_wf[wf], f"Duplicate key {key} in {wf}"
        i = int(r["codex_input_tokens"])
        c = int(r["codex_cached_tokens"])
        u = int(r["codex_uncached_tokens"])
        assert i == c + u, f"Token identity mismatch for {wf} {key}: {i} != {c} + {u}"
        by_wf[wf][key] = r

    keys = sorted(by_wf["A_codex_only"].keys())
    for wf in workflows:
        assert sorted(by_wf[wf].keys()) == keys, f"Unbalanced design for {wf}"

    tasks = sorted({k[0] for k in keys})
    assert len(tasks) == 4

    summary: dict[str, Any] = {
        "n_observations": len(rows),
        "n_task_classes": len(tasks),
        "n_pairs": 3,
        "task_classes": tasks,
        "workflows": {},
        "paired_vs_A": {},
        "by_task": {},
    }

    for wf in workflows:
        wf_rows = [by_wf[wf][k] for k in keys]
        fields = codex_fields if wf == "A_codex_only" else codex_fields + agy_fields
        summary["workflows"][wf] = _summarize_rows(wf_rows, fields)

    compare_fields = ["total_ms", "codex_input_tokens", "codex_cached_tokens", "codex_uncached_tokens", "codex_output_tokens"]
    for cand in ("B_direct_delegation", "C_session_reuse_delegation"):
        summary["paired_vs_A"][cand] = {}
        for f in compare_fields:
            base_vals = [float(by_wf["A_codex_only"][k][f]) for k in keys]
            cand_vals = [float(by_wf[cand][k][f]) for k in keys]
            summary["paired_vs_A"][cand][f] = _paired_savings_pct(base_vals, cand_vals)

    for task in tasks:
        t_keys = [k for k in keys if k[0] == task]
        summary["by_task"][task] = {
            wf: _summarize_rows([by_wf[wf][k] for k in t_keys], ["total_ms", "codex_input_tokens", "codex_cached_tokens", "codex_uncached_tokens", "codex_output_tokens"])
            for wf in workflows
        }

    return summary


def analyze_heavy() -> dict[str, Any]:
    rows = _load_csv(RESULTS_DIR / "heavy-workloads.csv")
    assert len(rows) == 18, f"Expected 18 heavy rows, got {len(rows)}"

    workflows = ["A_codex_resume", "C_delegation_resume"]
    codex_fields = [
        "total_ms",
        "plan_ms",
        "exec_ms",
        "verify_ms",
        "codex_delta_in",
        "codex_delta_cached",
        "codex_delta_uncached",
        "codex_delta_out",
        "codex_delta_reas",
    ]
    agy_fields = ["agy_raw_in", "agy_delta_cache_read", "agy_delta_out", "agy_delta_think"]

    by_wf: dict[str, dict[tuple[str, int], dict[str, str]]] = {w: {} for w in workflows}
    running_cum: dict[tuple[str, int, str], int] = {}
    reconciliation_checks = 0
    reconciliation_records: list[dict[str, Any]] = []

    for r in rows:
        wf = r["workflow"]
        pair = int(r["pair"])
        key = (r["task_class"], pair)
        assert key not in by_wf[wf], f"Duplicate key {key} in {wf}"
        di = int(r["codex_delta_in"])
        dc = int(r["codex_delta_cached"])
        du = int(r["codex_delta_uncached"])
        do = int(r["codex_delta_out"])
        assert di == dc + du, f"Heavy token identity mismatch for {wf} {key}"
        for short, delta_val, cum_col in (
            ("in", di, "codex_raw_cum_in"),
            ("cached", dc, "codex_raw_cum_cached"),
            ("out", do, "codex_raw_cum_out"),
        ):
            rk = (wf, pair, short)
            running_cum[rk] = running_cum.get(rk, 0) + delta_val
            expected_cum = int(r[cum_col])
            assert running_cum[rk] == expected_cum, f"Cumulative mismatch for {rk}: {running_cum[rk]} != {expected_cum}"
            reconciliation_checks += 1
        by_wf[wf][key] = r

    for wf in workflows:
        for pair in (1, 2, 3):
            reconciliation_records.append(
                {
                    "workflow": wf,
                    "pair": pair,
                    "sum_delta_in": running_cum[(wf, pair, "in")],
                    "sum_delta_cached": running_cum[(wf, pair, "cached")],
                    "sum_delta_out": running_cum[(wf, pair, "out")],
                    "exact_match": True,
                }
            )

    keys = sorted(by_wf["A_codex_resume"].keys())
    assert sorted(by_wf["C_delegation_resume"].keys()) == keys
    tasks = sorted({k[0] for k in keys})
    assert len(tasks) == 3

    summary: dict[str, Any] = {
        "n_observations": len(rows),
        "n_task_classes": len(tasks),
        "n_pairs": 3,
        "task_classes": tasks,
        "reconciliation_checks_passed": reconciliation_checks,
        "reconciliation_records": reconciliation_records,
        "workflows": {},
        "paired_C_vs_A": {},
        "by_task": {},
    }

    for wf in workflows:
        wf_rows = [by_wf[wf][k] for k in keys]
        fields = codex_fields if wf == "A_codex_resume" else codex_fields + agy_fields
        summary["workflows"][wf] = _summarize_rows(wf_rows, fields)

    compare_fields = ["total_ms", "codex_delta_in", "codex_delta_cached", "codex_delta_uncached", "codex_delta_out"]
    for f in compare_fields:
        base_vals = [float(by_wf["A_codex_resume"][k][f]) for k in keys]
        cand_vals = [float(by_wf["C_delegation_resume"][k][f]) for k in keys]
        summary["paired_C_vs_A"][f] = _paired_savings_pct(base_vals, cand_vals)

    for task in tasks:
        t_keys = [k for k in keys if k[0] == task]
        summary["by_task"][task] = {
            wf: _summarize_rows([by_wf[wf][k] for k in t_keys], ["total_ms", "codex_delta_in", "codex_delta_cached", "codex_delta_uncached", "codex_delta_out"])
            for wf in workflows
        }

    return summary


def main() -> None:
    screening = analyze_screening()
    heavy = analyze_heavy()

    combined = {
        "study": "Does Multi-Agent AI Orchestration Actually Save Tokens?",
        "total_observations": screening["n_observations"] + heavy["n_observations"],
        "total_task_classes": screening["n_task_classes"] + heavy["n_task_classes"],
        "agents": ["Codex CLI", "Antigravity CLI"],
        "screening": screening,
        "heavy_workloads": heavy,
        "cost_telemetry": {
            "codex_usd_cost": None,
            "codex_credits": None,
            "antigravity_usd_cost": None,
            "antigravity_credits": None,
            "financial_savings_verified": False,
        },
        "decision": "NO_GO for default delegation; keep Codex alone as default.",
    }

    out_path = RESULTS_DIR / "summary.json"
    out_path.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")

    print("=== SCREENING BENCHMARK (36 observations, 4 task classes, 3 pairs) ===")
    for wf, stats in screening["workflows"].items():
        print(
            f"  {wf:28s} | {stats['correct']:2d}/{stats['n']:2d} | "
            f"med {stats['total_ms']['median']/1000:4.1f}s | "
            f"in {stats['codex_input_tokens']['sum']:7,d} | "
            f"cached {stats['codex_cached_tokens']['sum']:7,d} | "
            f"uncached {stats['codex_uncached_tokens']['sum']:7,d} | "
            f"out {stats['codex_output_tokens']['sum']:5,d}"
        )

    print("\n=== HEAVY WORKLOADS (18 observations, 3 task classes, 3 pairs) ===")
    print(f"  Cumulative reconciliation checks passed: {heavy['reconciliation_checks_passed']}/{heavy['reconciliation_checks_passed']} (6 sessions x 3 counters across 18 turns)")
    for wf, stats in heavy["workflows"].items():
        print(
            f"  {wf:28s} | {stats['correct']:2d}/{stats['n']:2d} | "
            f"sum {stats['total_ms']['sum']/1000:5.1f}s | med {stats['total_ms']['median']/1000:4.1f}s | "
            f"in {stats['codex_delta_in']['sum']:7,d} | "
            f"cached {stats['codex_delta_cached']['sum']:7,d} | "
            f"uncached {stats['codex_delta_uncached']['sum']:7,d} | "
            f"out {stats['codex_delta_out']['sum']:5,d}"
        )

    print("\n=== HEAVY PAIRED VS AGGREGATE SAVINGS (C vs A) ===")
    for metric, s in heavy["paired_C_vs_A"].items():
        print(
            f"  {metric:22s} | median paired savings {s['median_paired_savings_pct']:+6.1f}% "
            f"[{s['min_paired_savings_pct']:+.1f}%, {s['max_paired_savings_pct']:+.1f}%] | "
            f"aggregate savings {s['aggregate_savings_pct']:+6.1f}% "
            f"(change {s['aggregate_change_pct']:+6.1f}%)"
        )

    print(f"\nWrote {out_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
