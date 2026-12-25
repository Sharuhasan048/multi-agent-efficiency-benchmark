# 06. Token accounting

Comparing multi-agent systems requires separating provider counters and distinguishing cached, uncached, cumulative, and incremental tokens.

## Metric definitions

- **Total input tokens**: all prompt and context tokens processed by the model for a turn (`cached + uncached` for Codex).
- **Cached input tokens**: prompt prefix tokens served from cache.
- **Uncached input tokens**: new prompt tokens not served from cache (`input - cached` for Codex).
- **Output tokens**: generated completion tokens emitted by the model.
- **Reasoning tokens**: Codex `reasoning_output_tokens` reported separately inside JSONL usage.
- **Antigravity usage**: raw fields emitted by `agy --output-format json` (`input_tokens`, `cache_read_tokens`, `output_tokens`, `thinking_tokens`).
- **Subscription quota**: coarse integer percentages reported by `agy usage` (1% granularity; not per-call billing).
- **Monetary cost**: USD or credit cost per call. Neither CLI reported this telemetry (`null` across all 54 runs).

## Cumulative vs. incremental accounting

Probes of `codex exec resume` showed that `turn.completed.usage` reports cumulative totals across a resumed session. To measure per-task consumption in the larger benchmark, the harness subtracted the previous turn's cumulative reading (starting from zero on turn 1).

All 6 larger-task Codex sessions reconciled with zero error across 18 turns and 3 counters (54/54 checks exact):

| Pair | Workflow | `sum(delta_in) == cum_in` | `sum(delta_cached) == cum_cached` | `sum(delta_out) == cum_out` |
|---:|---|---:|---:|---:|
| 1 | `A_codex_resume` | 70,534 | 49,808 | 1,805 |
| 1 | `C_delegation_resume` | 182,954 | 173,200 | 319 |
| 2 | `A_codex_resume` | 63,537 | 52,292 | 1,828 |
| 2 | `C_delegation_resume` | 206,724 | 196,462 | 372 |
| 3 | `A_codex_resume` | 63,872 | 52,490 | 1,827 |
| 3 | `C_delegation_resume` | 205,398 | 195,409 | 350 |

## Antigravity `cache_read_tokens` anomaly

In `agy 1.6.4`, `usage.cache_read_tokens` accumulates across internal and resumed turns and can exceed `usage.input_tokens`. Subtracting `cache_read_tokens` from `input_tokens` produces negative values. The published CSVs therefore retain only the raw `agy` fields and omit any inferred cross-provider uncached total.

## Cold initialization overhead

A fresh Codex CLI call with user configuration and MCP tools loaded consumed roughly 18,000 to 19,900 input tokens before task work. Disabling user config (`--ignore-user-config --no-read-memories --ignore-rules --no-subagents`) lowered that baseline to 16,318 tokens in probe testing. Once a session was warm, a minimal resumed Codex turn added only 22 uncached input tokens.

## Paired vs. aggregate savings formula

Savings are defined as:

```text
Savings (%) = (Baseline - Candidate) / Baseline * 100
```

Positive values mean the candidate used less time or fewer tokens. Two aggregations give different views:

- **Median paired savings**: compute the percentage for each matched `(task_class, pair)` row, then take the median. Every comparison receives equal weight.
- **Aggregate-total savings**: sum the baseline and candidate columns first, then apply the formula once. Larger cold-start turns dominate the sum.

In the larger benchmark (`C_delegation_resume` vs. `A_codex_resume`), Codex uncached input fell by:

- **86.2%** by median paired savings (warm turns drop to 117-197 tokens vs. 985-1,383 tokens for A).
- **30.8%** by aggregate-total savings (43,353 down to 30,005 tokens, because turn 1 cold load in C still consumed 9,440-9,996 uncached tokens).

Never combine Codex tokens and Antigravity tokens into a single fabricated cost metric. Tokenizers, caching behavior, and subscription pricing weights differ between providers.
