"""Generate publication-ready SVG charts from sanitized CSV results.

All charts are rendered programmatically from:
  results/screening.csv
  results/heavy-workloads.csv
  results/summary.json

No model calls, no external data, no private metadata in SVG exports.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from statistics import median

# Deterministic SVG output with no timestamp/creator metadata
os.environ.setdefault("SOURCE_DATE_EPOCH", "0")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / "results"
ASSETS_DIR = REPO_ROOT / "assets"

# Consistent, accessible publication palette
BLUE = "#2563EB"       # Codex baseline
BLUE_LIGHT = "#93C5FD" # Codex baseline (cached)
PURPLE = "#7C3AED"     # Direct delegation (B)
PURPLE_LIGHT = "#C4B5FD"
TEAL = "#0D9488"       # Session-reuse delegation (C)
TEAL_LIGHT = "#99F6E4"
GREEN = "#16A34A"      # Improvement
RED = "#DC2626"        # Regression
GREY = "#6B7280"       # Unavailable / neutral
SLATE = "#1F2937"      # Primary text
MUTED = "#4B5563"      # Secondary text
BORDER = "#CBD5E1"     # Hairline border
BG = "#FFFFFF"         # Light card surface (readable in GitHub light & dark themes)
BG_ALT = "#F8FAFC"     # Subtle panel tint

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.edgecolor": BORDER,
        "axes.linewidth": 0.9,
        "axes.facecolor": BG,
        "figure.facecolor": BG,
        "text.color": SLATE,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "grid.color": "#E2E8F0",
        "grid.linewidth": 0.7,
        "svg.fonttype": "path",
        "svg.hashsalt": "multi-agent-efficiency-benchmark",
    }
)


def _save_svg(fig: plt.Figure, filename: str) -> None:
    out = ASSETS_DIR / filename
    fig.savefig(
        out,
        format="svg",
        facecolor=BG,
        edgecolor=BORDER,
        bbox_inches="tight",
        pad_inches=0.25,
        metadata={"Date": None, "Creator": None},
    )
    plt.close(fig)
    print(f"Wrote assets/{filename}")


def _load_data() -> tuple[list[dict[str, str]], list[dict[str, str]], dict]:
    with (RESULTS_DIR / "screening.csv").open("r", encoding="utf-8") as f:
        screening = list(csv.DictReader(f))
    with (RESULTS_DIR / "heavy-workloads.csv").open("r", encoding="utf-8") as f:
        heavy = list(csv.DictReader(f))
    summary = json.loads((RESULTS_DIR / "summary.json").read_text(encoding="utf-8"))
    return screening, heavy, summary


def chart_research_overview(summary: dict) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 44)
    ax.axis("off")

    # Outer border card
    ax.add_patch(mpatches.FancyBboxPatch((0.6, 0.6), 98.8, 42.8, boxstyle="round,pad=0.3,rounding_size=1.2",
                                         facecolor=BG, edgecolor=BORDER, linewidth=1.2))
    # Eyebrow & title
    ax.text(4, 39.2, "EMPIRICAL BENCHMARK  |  CODEX CLI + ANTIGRAVITY CLI", fontsize=8.5,
            fontweight="bold", color=BLUE, va="center")
    ax.text(4, 34.8, "Does Multi-Agent AI Orchestration Actually Save Tokens?",
            fontsize=17, fontweight="bold", color=SLATE, va="center")
    ax.text(4, 30.8, "On larger engineering tasks, delegation cut Codex output by 80.9% but tripled total input and took 77.3% longer.",
            fontsize=10.2, color=MUTED, va="center")

    # 4 metric cards
    cards = [
        (4, "54", "Benchmark runs", "36 screening + 18 larger", BLUE),
        (27.5, "7", "Task classes", "Python, MATLAB, KiCad", TEAL),
        (51, "2", "AI agents", "Codex CLI & Antigravity CLI", PURPLE),
        (74.5, "NO-GO", "Adoption verdict", "Keep Codex alone default", RED),
    ]
    for x, big, label, sub, color in cards:
        ax.add_patch(mpatches.FancyBboxPatch((x, 15.5), 21.5, 11.8, boxstyle="round,pad=0.2,rounding_size=0.9",
                                             facecolor=BG_ALT, edgecolor=BORDER, linewidth=1.0))
        ax.add_patch(mpatches.Rectangle((x, 26.6), 21.5, 0.7, facecolor=color, edgecolor="none"))
        ax.text(x + 10.75, 22.8, big, fontsize=20 if big != "NO-GO" else 17, fontweight="bold",
                color=color, ha="center", va="center")
        ax.text(x + 10.75, 19.2, label, fontsize=9.8, fontweight="bold", color=SLATE, ha="center", va="center")
        ax.text(x + 10.75, 16.9, sub, fontsize=7.8, color=MUTED, ha="center", va="center")

    # Bottom takeaway strip
    deltas = [
        (4, "+77.3% elapsed time", "275.0 s -> 487.6 s", RED),
        (27.5, "+200.6% Codex input", "197,943 -> 595,076", RED),
        (51, "-80.9% Codex output", "5,460 -> 1,041", GREEN),
        (74.5, "Cost: unverified", "No per-call USD/credits", GREY),
    ]
    for x, title, detail, color in deltas:
        ax.add_patch(mpatches.FancyBboxPatch((x, 3.6), 21.5, 8.6, boxstyle="round,pad=0.15,rounding_size=0.7",
                                             facecolor=BG, edgecolor=color, linewidth=1.2))
        ax.text(x + 10.75, 9.2, title, fontsize=9.5, fontweight="bold", color=color, ha="center", va="center")
        ax.text(x + 10.75, 5.9, detail, fontsize=8.0, color=MUTED, ha="center", va="center")

    _save_svg(fig, "research-overview.svg")


def chart_workflow_comparison() -> None:
    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 50)
    ax.axis("off")

    ax.add_patch(mpatches.FancyBboxPatch((0.6, 0.6), 98.8, 48.8, boxstyle="round,pad=0.3,rounding_size=1.2",
                                         facecolor=BG, edgecolor=BORDER, linewidth=1.2))
    ax.text(3.5, 45.8, "Evaluated Agent Workflows", fontsize=14, fontweight="bold", color=SLATE, va="center")
    ax.text(3.5, 42.6, "Comparison of single-agent baseline, direct delegation, and session-reuse delegation.",
            fontsize=9.2, color=MUTED, va="center")

    def draw_box(x, y, w, h, title, sub, edge, fill=BG):
        ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.15,rounding_size=0.7",
                                             facecolor=fill, edgecolor=edge, linewidth=1.3))
        ax.text(x + w / 2, y + h * 0.64, title, fontsize=8.6, fontweight="bold", color=SLATE, ha="center", va="center")
        ax.text(x + w / 2, y + h * 0.30, sub, fontsize=7.1, color=MUTED, ha="center", va="center")

    def draw_arrow(x1, y1, x2, y2, color=MUTED):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.3", color=color, lw=1.3))

    # Lane A
    ax.add_patch(mpatches.FancyBboxPatch((3.5, 29.2), 93, 10.6, boxstyle="round,pad=0.15,rounding_size=0.8",
                                         facecolor=BG_ALT, edgecolor=BLUE, linewidth=1.0))
    ax.text(5.2, 37.3, "A  Codex Alone  (Baseline)", fontsize=9.8, fontweight="bold", color=BLUE, va="center")
    draw_box(6, 30.8, 17, 4.6, "Task Input", "Prompt + files", BORDER)
    draw_box(28.5, 30.8, 22, 4.6, "Codex CLI", "1 call (fresh or resumed)", BLUE, "#EFF6FF")
    draw_box(56, 30.8, 17, 4.6, "JSON Output", "Candidate files", BORDER)
    draw_box(78.5, 30.8, 15.5, 4.6, "External Scorer", "Python/MATLAB/KiCad", GREEN, "#F0FDF4")
    draw_arrow(23, 33.1, 28.5, 33.1, BLUE)
    draw_arrow(50.5, 33.1, 56, 33.1, BLUE)
    draw_arrow(73, 33.1, 78.5, 33.1, GREEN)

    # Lane B
    ax.add_patch(mpatches.FancyBboxPatch((3.5, 16.0), 93, 10.6, boxstyle="round,pad=0.15,rounding_size=0.8",
                                         facecolor=BG_ALT, edgecolor=PURPLE, linewidth=1.0))
    ax.text(5.2, 24.1, "B  Direct Delegation  (Screening only, fresh sessions every stage)", fontsize=9.8, fontweight="bold", color=PURPLE, va="center")
    draw_box(6, 17.6, 15.5, 4.6, "Codex Plan", "Fresh call #1", PURPLE, "#F5F3FF")
    draw_box(26, 17.6, 18.5, 4.6, "Antigravity CLI", "Fresh exec (agy -p)", PURPLE, "#F5F3FF")
    draw_box(49, 17.6, 16, 4.6, "External Scorer", "Verify candidate", BORDER)
    draw_box(69.5, 17.6, 16.5, 4.6, "Codex Review", "Fresh call #2", PURPLE, "#F5F3FF")
    draw_box(88.5, 17.6, 6, 4.6, "Done", "Score", GREEN, "#F0FDF4")
    draw_arrow(21.5, 19.9, 26, 19.9, PURPLE)
    draw_arrow(44.5, 19.9, 49, 19.9, PURPLE)
    draw_arrow(65, 19.9, 69.5, 19.9, PURPLE)
    draw_arrow(86, 19.9, 88.5, 19.9, GREEN)

    # Lane C
    ax.add_patch(mpatches.FancyBboxPatch((3.5, 2.8), 93, 10.6, boxstyle="round,pad=0.15,rounding_size=0.8",
                                         facecolor=BG_ALT, edgecolor=TEAL, linewidth=1.0))
    ax.text(5.2, 10.9, "C  Session-Reuse Delegation  (Screening & Larger Workloads)", fontsize=9.8, fontweight="bold", color=TEAL, va="center")
    draw_box(6, 4.4, 15.5, 4.6, "Codex Plan", "Resumed session", TEAL, "#F0FDFA")
    draw_box(26, 4.4, 18.5, 4.6, "Antigravity CLI", "Resumed agy session", TEAL, "#F0FDFA")
    draw_box(49, 4.4, 16, 4.6, "External Scorer", "Verify candidate", BORDER)
    draw_box(69.5, 4.4, 16.5, 4.6, "Codex Verdict", "Resumed (verdict only)", TEAL, "#F0FDFA")
    draw_box(88.5, 4.4, 6, 4.6, "Done", "Score", GREEN, "#F0FDF4")
    draw_arrow(21.5, 6.7, 26, 6.7, TEAL)
    draw_arrow(44.5, 6.7, 49, 6.7, TEAL)
    draw_arrow(65, 6.7, 69.5, 6.7, TEAL)
    draw_arrow(86, 6.7, 88.5, 6.7, GREEN)

    _save_svg(fig, "workflow-comparison.svg")


def chart_execution_time(summary: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.4), gridspec_kw={"width_ratios": [1.15, 0.85]})
    fig.suptitle("Execution Time Comparison (Lower is Better)", fontsize=13, fontweight="bold", color=SLATE, y=1.02)

    # Screening
    ax = axes[0]
    s_wf = summary["screening"]["workflows"]
    labels = ["A: Codex\nAlone", "B: Direct\nDelegation", "C: Session-Reuse\nDelegation"]
    meds = [
        s_wf["A_codex_only"]["total_ms"]["median"] / 1000,
        s_wf["B_direct_delegation"]["total_ms"]["median"] / 1000,
        s_wf["C_session_reuse_delegation"]["total_ms"]["median"] / 1000,
    ]
    mins = [
        s_wf["A_codex_only"]["total_ms"]["min"] / 1000,
        s_wf["B_direct_delegation"]["total_ms"]["min"] / 1000,
        s_wf["C_session_reuse_delegation"]["total_ms"]["min"] / 1000,
    ]
    maxs = [
        s_wf["A_codex_only"]["total_ms"]["max"] / 1000,
        s_wf["B_direct_delegation"]["total_ms"]["max"] / 1000,
        s_wf["C_session_reuse_delegation"]["total_ms"]["max"] / 1000,
    ]
    x = np.arange(len(labels))
    bars = ax.bar(x, meds, color=[BLUE, PURPLE, TEAL], width=0.58, zorder=3)
    ax.errorbar(x, meds, yerr=[np.subtract(meds, mins), np.subtract(maxs, meds)],
                fmt="none", ecolor=SLATE, capsize=4, lw=1.2, zorder=4)
    for b, m in zip(bars, meds):
        ax.text(b.get_x() + b.get_width() / 2, m + 1.4, f"{m:.1f} s", ha="center", va="bottom",
                fontsize=9.2, fontweight="bold", color=SLATE)
    ax.set_title("Screening (n = 12 per workflow)", fontsize=10.5, pad=10)
    ax.set_ylabel("Median elapsed time (s), bars show min-max")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 62)
    ax.yaxis.grid(True, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Heavy
    ax = axes[1]
    h_wf = summary["heavy_workloads"]["workflows"]
    h_labels = ["A: Codex\nResume", "C: Delegation\nResume"]
    h_meds = [
        h_wf["A_codex_resume"]["total_ms"]["median"] / 1000,
        h_wf["C_delegation_resume"]["total_ms"]["median"] / 1000,
    ]
    h_mins = [
        h_wf["A_codex_resume"]["total_ms"]["min"] / 1000,
        h_wf["C_delegation_resume"]["total_ms"]["min"] / 1000,
    ]
    h_maxs = [
        h_wf["A_codex_resume"]["total_ms"]["max"] / 1000,
        h_wf["C_delegation_resume"]["total_ms"]["max"] / 1000,
    ]
    xh = np.arange(len(h_labels))
    bars2 = ax.bar(xh, h_meds, color=[BLUE, TEAL], width=0.5, zorder=3)
    ax.errorbar(xh, h_meds, yerr=[np.subtract(h_meds, h_mins), np.subtract(h_maxs, h_meds)],
                fmt="none", ecolor=SLATE, capsize=4, lw=1.2, zorder=4)
    for b, m in zip(bars2, h_meds):
        ax.text(b.get_x() + b.get_width() / 2, m + 2.0, f"{m:.1f} s", ha="center", va="bottom",
                fontsize=9.2, fontweight="bold", color=SLATE)
    ax.text(0.5, 0.90, "Aggregate: +77.3%\n(275.0 s -> 487.6 s)", transform=ax.transAxes,
            ha="center", va="top", fontsize=8.5, color=RED, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor=RED, lw=0.8))
    ax.set_title("Larger Workloads (n = 9 per workflow)", fontsize=10.5, pad=10)
    ax.set_xticks(xh)
    ax.set_xticklabels(h_labels)
    ax.set_ylim(0, 115)
    ax.yaxis.grid(True, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    _save_svg(fig, "execution-time.svg")


def chart_token_distribution(summary: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6), gridspec_kw={"width_ratios": [1.18, 0.82]})
    fig.suptitle("Codex Input Token Distribution: Cached vs. Uncached Totals", fontsize=13, fontweight="bold", color=SLATE, y=1.02)

    s_wf = summary["screening"]["workflows"]
    h_wf = summary["heavy_workloads"]["workflows"]

    # Screening
    ax = axes[0]
    labels = ["A: Codex\nAlone", "B: Direct\nDelegation", "C: Session-Reuse\nDelegation"]
    uncached = [
        s_wf["A_codex_only"]["codex_uncached_tokens"]["sum"] / 1000,
        s_wf["B_direct_delegation"]["codex_uncached_tokens"]["sum"] / 1000,
        s_wf["C_session_reuse_delegation"]["codex_uncached_tokens"]["sum"] / 1000,
    ]
    cached = [
        s_wf["A_codex_only"]["codex_cached_tokens"]["sum"] / 1000,
        s_wf["B_direct_delegation"]["codex_cached_tokens"]["sum"] / 1000,
        s_wf["C_session_reuse_delegation"]["codex_cached_tokens"]["sum"] / 1000,
    ]
    x = np.arange(len(labels))
    ax.bar(x, uncached, color=[BLUE, PURPLE, TEAL], width=0.56, label="Uncached input", zorder=3)
    ax.bar(x, cached, bottom=uncached, color=[BLUE_LIGHT, PURPLE_LIGHT, TEAL_LIGHT], width=0.56, label="Cached input", zorder=3)
    for i, (u, c) in enumerate(zip(uncached, cached)):
        ax.text(i, u + c + 12, f"{(u+c):.1f}k\n(u: {u:.1f}k)", ha="center", va="bottom", fontsize=8.4, color=SLATE, fontweight="bold")
    ax.set_title("Screening Totals (12 runs each)", fontsize=10.5, pad=10)
    ax.set_ylabel("Total Codex input tokens (thousands)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 720)
    ax.yaxis.grid(True, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Heavy
    ax = axes[1]
    h_labels = ["A: Codex\nResume", "C: Delegation\nResume"]
    h_unc = [
        h_wf["A_codex_resume"]["codex_delta_uncached"]["sum"] / 1000,
        h_wf["C_delegation_resume"]["codex_delta_uncached"]["sum"] / 1000,
    ]
    h_cac = [
        h_wf["A_codex_resume"]["codex_delta_cached"]["sum"] / 1000,
        h_wf["C_delegation_resume"]["codex_delta_cached"]["sum"] / 1000,
    ]
    xh = np.arange(len(h_labels))
    ax.bar(xh, h_unc, color=[BLUE, TEAL], width=0.5, zorder=3)
    ax.bar(xh, h_cac, bottom=h_unc, color=[BLUE_LIGHT, TEAL_LIGHT], width=0.5, zorder=3)
    for i, (u, c) in enumerate(zip(h_unc, h_cac)):
        ax.text(i, u + c + 12, f"{(u+c):.1f}k\n(u: {u:.1f}k)", ha="center", va="bottom", fontsize=8.4, color=SLATE, fontweight="bold")
    ax.text(0.5, 0.91, "Total: +200.6%\nUncached: -30.8%", transform=ax.transAxes,
            ha="center", va="top", fontsize=8.3, color=SLATE, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.35", facecolor=BG_ALT, edgecolor=BORDER, lw=0.8))
    ax.set_title("Larger Workloads Totals (9 runs each)", fontsize=10.5, pad=10)
    ax.set_xticks(xh)
    ax.set_xticklabels(h_labels)
    ax.set_ylim(0, 720)
    ax.yaxis.grid(True, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Shared legend
    legend_handles = [
        mpatches.Patch(color=SLATE, label="Uncached input (darker bottom)"),
        mpatches.Patch(color="#CBD5E1", label="Cached input (lighter top)"),
    ]
    fig.legend(handles=legend_handles, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.05), fontsize=9)
    plt.tight_layout()
    _save_svg(fig, "token-distribution.svg")


def chart_output_token_reduction(summary: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.3), gridspec_kw={"width_ratios": [1.1, 0.9]})
    fig.suptitle("Codex Output Tokens vs. Antigravity Output (Separate Providers)", fontsize=13, fontweight="bold", color=SLATE, y=1.02)

    s_wf = summary["screening"]["workflows"]
    h_wf = summary["heavy_workloads"]["workflows"]

    ax = axes[0]
    labels = ["Screen A\nCodex", "Screen B\nDeleg.", "Screen C\nReuse", "Larger A\nCodex", "Larger C\nReuse"]
    vals = [
        s_wf["A_codex_only"]["codex_output_tokens"]["sum"],
        s_wf["B_direct_delegation"]["codex_output_tokens"]["sum"],
        s_wf["C_session_reuse_delegation"]["codex_output_tokens"]["sum"],
        h_wf["A_codex_resume"]["codex_delta_out"]["sum"],
        h_wf["C_delegation_resume"]["codex_delta_out"]["sum"],
    ]
    colors = [BLUE, PURPLE, TEAL, BLUE, TEAL]
    x = np.arange(len(labels))
    bars = ax.bar(x, vals, color=colors, width=0.58, zorder=3)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 120, f"{v:,}", ha="center", va="bottom",
                fontsize=8.6, fontweight="bold", color=SLATE)
    ax.axvline(2.5, color=BORDER, linestyle="--", lw=1.0)
    ax.text(4.0, 4300, "-80.9%\nCodex output", ha="center", va="center", fontsize=8.5,
            fontweight="bold", color=GREEN, bbox=dict(boxstyle="round,pad=0.3", facecolor="#F0FDF4", edgecolor=GREEN, lw=0.8))
    ax.set_title("Codex Output Token Totals", fontsize=10.5, pad=10)
    ax.set_ylabel("Total output tokens (Codex only)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylim(0, 6400)
    ax.yaxis.grid(True, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax = axes[1]
    agy_labels = ["Screen B\n(12 calls)", "Screen C\n(12 calls)", "Larger C\n(9 calls)"]
    agy_vals = [
        s_wf["B_direct_delegation"]["agy_output_tokens"]["sum"],
        s_wf["C_session_reuse_delegation"]["agy_output_tokens"]["sum"],
        h_wf["C_delegation_resume"]["agy_delta_out"]["sum"],
    ]
    xa = np.arange(len(agy_labels))
    bars2 = ax.bar(xa, agy_vals, color=[PURPLE, TEAL, TEAL], width=0.52, zorder=3)
    for b, v in zip(bars2, agy_vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 220, f"{v:,}", ha="center", va="bottom",
                fontsize=8.8, fontweight="bold", color=SLATE)
    ax.text(0.5, 0.90, "Workload transferred,\nnot eliminated", transform=ax.transAxes,
            ha="center", va="top", fontsize=8.3, color=MUTED,
            bbox=dict(boxstyle="round,pad=0.3", facecolor=BG_ALT, edgecolor=BORDER, lw=0.8))
    ax.set_title("Antigravity Output Token Totals (Uncombined)", fontsize=10.5, pad=10)
    ax.set_ylabel("Total output tokens (Antigravity only)")
    ax.set_xticks(xa)
    ax.set_xticklabels(agy_labels, fontsize=8.8)
    ax.set_ylim(0, 11200)
    ax.yaxis.grid(True, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    _save_svg(fig, "output-token-reduction.svg")


def chart_session_reuse(heavy: list[dict[str, str]]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.3))
    fig.suptitle("Session Reuse Effect in Larger Workloads (Turn Order Within Each Pair)", fontsize=13, fontweight="bold", color=SLATE, y=1.02)

    # Order turns per (workflow, pair) as they appear in the CSV (actual execution order)
    turns: dict[tuple[str, int], list[dict[str, str]]] = {}
    for r in heavy:
        k = (r["workflow"], int(r["pair"]))
        turns.setdefault(k, []).append(r)

    turn_idx = [1, 2, 3]
    for ax, field, title, ylabel in [
        (axes[0], "codex_delta_uncached", "Incremental Uncached Input per Turn", "Uncached Codex tokens (mean ± range)"),
        (axes[1], "codex_delta_cached", "Incremental Cached Input per Turn", "Cached Codex tokens (mean ± range)"),
    ]:
        for wf, label, color in [
            ("A_codex_resume", "A: Codex Resume", BLUE),
            ("C_delegation_resume", "C: Delegation Resume", TEAL),
        ]:
            means, mins, maxs = [], [], []
            for ti in range(3):
                vals = [int(turns[(wf, p)][ti][field]) for p in (1, 2, 3)]
                means.append(sum(vals) / len(vals))
                mins.append(min(vals))
                maxs.append(max(vals))
            ax.plot(turn_idx, means, marker="o", lw=2.2, color=color, label=label, zorder=3)
            ax.fill_between(turn_idx, mins, maxs, color=color, alpha=0.14, zorder=2)
            for xi, m in zip(turn_idx, means):
                offset = 650 if field == "codex_delta_uncached" else 5500
                if wf == "C_delegation_resume" and field == "codex_delta_uncached" and xi > 1:
                    offset = -950
                ax.text(xi, m + offset, f"{int(round(m)):,}", ha="center", va="center", fontsize=8.0, color=color, fontweight="bold")
        ax.set_title(title, fontsize=10.5, pad=10)
        ax.set_xlabel("Task position in reused session")
        ax.set_ylabel(ylabel)
        ax.set_xticks(turn_idx)
        ax.set_xticklabels(["Turn 1 (Cold)", "Turn 2 (Warm)", "Turn 3 (Warm)"])
        ax.yaxis.grid(True, zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(frameon=False, fontsize=8.8)

    axes[0].set_ylim(-1400, 14000)
    axes[1].set_ylim(0, 130000)
    plt.tight_layout()
    _save_svg(fig, "session-reuse.svg")


def chart_correctness_comparison(summary: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.3), gridspec_kw={"width_ratios": [1.15, 0.85]})
    fig.suptitle("Independent Acceptance-Test Pass Rates (Correct / Total)", fontsize=13, fontweight="bold", color=SLATE, y=1.02)

    # Screening heatmap
    s_tasks = ["T_PY_CORRECTION", "T_MATLAB_RLC_ANALYSIS", "T_KICAD_ERC_VALIDATE", "T_ENGINEERING_SPEC"]
    s_labels = ["Python\nweighted_mean", "MATLAB\nRLC analysis", "KiCad ERC\nidentification", "RC filter\nspecification"]
    s_wfs = ["A_codex_only", "B_direct_delegation", "C_session_reuse_delegation"]
    s_wf_labels = ["A: Codex\nAlone", "B: Direct\nDeleg.", "C: Session\nReuse"]
    s_mat = np.array([[summary["screening"]["by_task"][t][w]["correct"] / 3.0 for w in s_wfs] for t in s_tasks])

    ax = axes[0]
    ax.imshow(s_mat, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    for r in range(len(s_tasks)):
        for c in range(len(s_wfs)):
            cnt = summary["screening"]["by_task"][s_tasks[r]][s_wfs[c]]["correct"]
            ax.text(c, r, f"{cnt} / 3", ha="center", va="center", fontsize=10, fontweight="bold", color=SLATE)
    ax.set_xticks(range(len(s_wfs)))
    ax.set_xticklabels(s_wf_labels)
    ax.set_yticks(range(len(s_tasks)))
    ax.set_yticklabels(s_labels)
    ax.set_title("Screening Benchmark (36/36 passed)", fontsize=10.5, pad=10)

    # Heavy heatmap
    h_tasks = ["H_MATLAB_MODEL_DEBUG", "H_MULTIFILE_SOFTWARE", "H_KICAD_SCH_FIX"]
    h_labels = ["MATLAB\nPID debug", "Python\n3-file ledger", "KiCad ERC\nrepair"]
    h_wfs = ["A_codex_resume", "C_delegation_resume"]
    h_wf_labels = ["A: Codex\nResume", "C: Delegation\nResume"]
    h_mat = np.array([[summary["heavy_workloads"]["by_task"][t][w]["correct"] / 3.0 for w in h_wfs] for t in h_tasks])

    ax = axes[1]
    ax.imshow(h_mat, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    for r in range(len(h_tasks)):
        for c in range(len(h_wfs)):
            cnt = summary["heavy_workloads"]["by_task"][h_tasks[r]][h_wfs[c]]["correct"]
            txt_color = "#FFFFFF" if cnt == 0 else SLATE
            note = f"{cnt} / 3" if cnt > 0 else "0 / 3\n(ERC fail)"
            ax.text(c, r, note, ha="center", va="center", fontsize=9.8, fontweight="bold", color=txt_color)
    ax.set_xticks(range(len(h_wfs)))
    ax.set_xticklabels(h_wf_labels)
    ax.set_yticks(range(len(h_tasks)))
    ax.set_yticklabels(h_labels)
    ax.set_title("Larger Workloads (12/18 passed)", fontsize=10.5, pad=10)

    plt.tight_layout()
    _save_svg(fig, "correctness-comparison.svg")


def chart_engineering_results(summary: dict) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(11.0, 4.1))
    fig.suptitle("Larger Workloads by Task Class: A (Codex Resume) vs. C (Delegation Resume)", fontsize=13, fontweight="bold", color=SLATE, y=1.03)

    tasks = ["H_MATLAB_MODEL_DEBUG", "H_MULTIFILE_SOFTWARE", "H_KICAD_SCH_FIX"]
    t_labels = ["MATLAB\nPID Debug", "Python\n3-File Ledger", "KiCad\nERC Repair"]
    by_t = summary["heavy_workloads"]["by_task"]
    x = np.arange(len(tasks))
    w = 0.36

    specs = [
        (axes[0], "total_ms", 1 / 1000.0, "Median Elapsed Time (s)", "s", 76),
        (axes[1], "codex_delta_uncached", 1 / 1000.0, "Median Codex Uncached Input (k)", "k", 12.2),
        (axes[2], "codex_delta_out", 1.0, "Median Codex Output Tokens", "", 1150),
    ]
    for ax, field, scale, title, unit, ymax in specs:
        va = [by_t[t]["A_codex_resume"][field]["median"] * scale for t in tasks]
        vc = [by_t[t]["C_delegation_resume"][field]["median"] * scale for t in tasks]
        ba = ax.bar(x - w / 2, va, w, color=BLUE, label="A: Codex Resume", zorder=3)
        bc = ax.bar(x + w / 2, vc, w, color=TEAL, label="C: Delegation Resume", zorder=3)
        for b, v in zip(ba, va):
            lbl = f"{v:.1f}" if scale < 1 else f"{int(v)}"
            ax.text(b.get_x() + b.get_width() / 2, v + ymax * 0.025, lbl, ha="center", va="bottom", fontsize=7.8, color=BLUE, fontweight="bold")
        for b, v in zip(bc, vc):
            lbl = f"{v:.1f}" if scale < 1 else f"{int(v)}"
            ax.text(b.get_x() + b.get_width() / 2, v + ymax * 0.025, lbl, ha="center", va="bottom", fontsize=7.8, color=TEAL, fontweight="bold")
        ax.set_title(title, fontsize=10.0, pad=10)
        ax.set_xticks(x)
        ax.set_xticklabels(t_labels, fontsize=8.6)
        ax.set_ylim(0, ymax)
        ax.yaxis.grid(True, zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.06), fontsize=9.2)
    plt.tight_layout()
    _save_svg(fig, "engineering-results.svg")


def chart_decision_matrix() -> None:
    fig, ax = plt.subplots(figsize=(10.2, 4.3))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 43)
    ax.axis("off")

    ax.add_patch(mpatches.FancyBboxPatch((0.6, 0.6), 98.8, 41.8, boxstyle="round,pad=0.3,rounding_size=1.2",
                                         facecolor=BG, edgecolor=BORDER, linewidth=1.2))
    ax.text(3.5, 38.8, "Adoption Decision Matrix", fontsize=14, fontweight="bold", color=SLATE, va="center")
    ax.text(3.5, 35.4, "Why multi-agent delegation was rejected as a default workflow on the tested engineering tasks.",
            fontsize=9.2, color=MUTED, va="center")

    cols = [3.5, 30.0, 48.0, 66.0, 84.0]
    widths = [25.5, 17.0, 17.0, 17.0, 12.5]
    headers = ["Evaluation Criterion", "A: Codex\nBaseline", "B: Direct\nDelegation", "C: Session-Reuse\nDelegation", "Gate\nStatus"]
    for cx, cw, h in zip(cols, widths, headers):
        ax.add_patch(mpatches.Rectangle((cx, 28.0), cw, 5.2, facecolor=SLATE, edgecolor=BG, lw=1.0))
        ax.text(cx + cw / 2, 30.6, h, color="#FFFFFF", fontsize=8.4, fontweight="bold", ha="center", va="center")

    rows = [
        ("Elapsed time (larger tasks)", "275.0 s", "Not run", "487.6 s (+77.3%)", "FAIL", RED),
        ("Total Codex input (larger)", "197,943", "Not run", "595,076 (+200.6%)", "FAIL", RED),
        ("Uncached Codex input (larger)", "43,353", "Not run", "30,005 (-30.8%)", "PARTIAL", TEAL),
        ("Codex output tokens (larger)", "5,460", "Not run", "1,041 (-80.9%)", "PASS*", GREEN),
        ("Independent correctness", "6 / 9", "12/12 (screen)", "6 / 9 (tie)", "TIE", GREY),
        ("Monetary / quota cost", "Unreported", "Unreported", "Unreported", "UNKNOWN", GREY),
    ]
    for idx, (crit, a_val, b_val, c_val, status, scolor) in enumerate(rows):
        y = 23.0 - idx * 4.2
        bg_r = BG if idx % 2 == 0 else BG_ALT
        vals = [crit, a_val, b_val, c_val, status]
        for j, (cx, cw, v) in enumerate(zip(cols, widths, vals)):
            fill = bg_r if j < 4 else (scolor if status in ("FAIL", "UNKNOWN", "TIE") else bg_r)
            txt_c = SLATE if j < 4 else ("#FFFFFF" if status in ("FAIL", "UNKNOWN", "TIE") else scolor)
            alpha = 1.0 if j < 4 else (0.90 if status in ("FAIL", "UNKNOWN", "TIE") else 1.0)
            ax.add_patch(mpatches.Rectangle((cx, y), cw, 4.0, facecolor=fill, alpha=alpha, edgecolor=BORDER, lw=0.6))
            ha = "left" if j == 0 else "center"
            tx = cx + 1.1 if j == 0 else cx + cw / 2
            weight = "bold" if j in (0, 4) else "normal"
            ax.text(tx, y + 2.0, v, fontsize=8.0, fontweight=weight, color=txt_c, ha=ha, va="center")

    ax.text(3.5, 1.8, "*Codex output fell because generation moved to Antigravity; combined cross-provider cost remains unverified. Verdict: keep Codex alone as default.",
            fontsize=7.6, color=MUTED, va="center")

    _save_svg(fig, "decision-matrix.svg")


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    screening, heavy, summary = _load_data()
    chart_research_overview(summary)
    chart_workflow_comparison()
    chart_execution_time(summary)
    chart_token_distribution(summary)
    chart_output_token_reduction(summary)
    chart_session_reuse(heavy)
    chart_correctness_comparison(summary)
    chart_engineering_results(summary)
    chart_decision_matrix()
    print("All 9 SVG charts generated successfully.")


if __name__ == "__main__":
    main()
