# Does Multi-Agent AI Orchestration Actually Save Tokens?

**An empirical evaluation of Codex and Antigravity across 54 engineering benchmark runs.**

---

## Research Question

Does coordinating multiple AI coding agents—specifically pairing an orchestration agent with an execution agent—actually reduce token consumption, lower latency, or improve engineering productivity compared to running a single capable agent alone?

## Abstract

This repository documents an independent, AI-assisted experimental engineering study investigating the practical trade-offs of multi-agent AI orchestration. Conducted under the repository owner's direction, the study evaluated a two-agent workflow pairing **Codex** (planning, orchestration, and verification) with **Antigravity** (implementation and execution) via a lightweight local Python bridge built around official CLI interfaces, structured task/result files, bounded execution, and validation.

Across **54 total benchmark runs** spanning **7 engineering task classes**, the automated multi-agent workflow did **not** meet predefined adoption criteria. While delegation reduced Codex output tokens and uncached input tokens on larger workloads, it substantially increased total elapsed time and total Codex input tokens, with no improvement in correctness. This negative result is a central contribution of the study, highlighting the real-world overhead of delegation, context handoff, and orchestration loops.

> **Note:** This study is an independent experimental engineering evaluation. It is not peer-reviewed, not affiliated with any institution, not an academic publication, and does not claim universal conclusions beyond the tested agents, workloads, and evaluation setup.

## Experimental Scope

- **Total Benchmark Runs:** 54
  - **Initial Screening:** 36 runs across 4 engineering task classes
  - **Larger-Workload Evaluation:** 18 runs across 3 engineering task classes
- **Task Classes:** 7 total
- **Engineering Domains:**
  - Python software engineering
  - MATLAB numerical analysis and debugging
  - KiCad schematic validation and correction
- **Agents Evaluated (2):**
  - **Codex:** Planning, orchestration, and verification
  - **Antigravity:** Implementation and execution
- **Bridge Architecture:** Lightweight local Python bridge using official CLI interfaces, structured task and result files, bounded execution, and validation
- **Workflows Compared:**
  - **A.** Codex alone
  - **B.** Codex planning, Antigravity implementation, and Codex review
  - **C.** Delegation with session reuse

## Key Findings

On the larger engineering workload (comparing **Codex alone** vs. **session-reuse delegation**):

| Metric | Codex Alone | Session-Reuse Delegation | Change |
|---|---:|---:|---:|
| **Total elapsed time** | 275.0 s | 487.6 s | +77.3% |
| **Total Codex input tokens** | 197,943 | 595,076 | +200.6% |
| **Uncached Codex input tokens** | 43,353 | 30,005 | −30.8% |
| **Codex output tokens** | 5,460 | 1,041 | −80.9% |
| **Correctness** | 6 / 9 | 6 / 9 | No change |

- **Actual financial savings:** Inconclusive, because reliable per-call pricing and subscription quota telemetry were unavailable during testing.

## Preliminary Conclusion

Under the tested configurations and engineering workloads, the automated multi-agent workflow **did not meet predefined adoption criteria**. Although delegating implementation to Antigravity sharply cut Codex's output tokens (−80.9%) and lowered uncached input tokens (−30.8%), the orchestration and verification overhead drove total Codex input tokens up by 200.6% and nearly doubled total elapsed time (+77.3%) without improving task correctness (6/9 in both workflows).

This negative result underscores that multi-agent coordination is not automatically more efficient than single-agent execution; delegation overhead, repeated context reads, and verification loops can outweigh output-token savings.

## Repository Status

This repository is currently initialized as the public home for the study. **The full research artifacts—including organized experimental evidence, generated charts, and complete technical documentation—will be added in a subsequent publication commit.**
