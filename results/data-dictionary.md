# Data Dictionary

Both CSV files store sanitized observations exported from the original experimental JSONL logs. Personal identifiers, local absolute paths, timestamps, session IDs, and conversation IDs are excluded. Blank cells indicate unavailable metrics (for example, Antigravity fields are blank for Codex-only runs).

## `results/screening.csv` (36 rows)

| Column | Type | Description |
|---|---|---|
| `pair` | int (1-3) | Randomized block index. Match rows by `(task_class, pair)`. |
| `task_class` | string | `T_PY_CORRECTION`, `T_MATLAB_RLC_ANALYSIS`, `T_KICAD_ERC_VALIDATE`, or `T_ENGINEERING_SPEC`. |
| `workflow` | string | `A_codex_only`, `B_direct_delegation`, or `C_session_reuse_delegation`. |
| `total_ms` | int | Total wall-clock elapsed time in milliseconds. |
| `plan_ms` | int | Codex planning stage duration (0 for workflow A). |
| `exec_ms` | int | Implementation stage duration (Codex for A, Antigravity for B and C). |
| `handoff_ms` | int | Local harness handoff overhead between stages. |
| `verify_ms` | int | Codex review stage duration (0 for workflow A). |
| `codex_calls` | int | Number of Codex CLI invocations (1 for A, 2 for B and C). |
| `codex_input_tokens` | int | Total Codex input tokens for the run (cached + uncached). |
| `codex_cached_tokens` | int | Codex cached input tokens. |
| `codex_uncached_tokens` | int | Codex uncached input tokens (`input - cached`). |
| `codex_output_tokens` | int | Codex output tokens. |
| `codex_reasoning_tokens` | int | Codex `reasoning_output_tokens` reported in JSONL telemetry. |
| `agy_calls` | int | Number of Antigravity CLI calls (0 for A, 1 for B and C). |
| `ok` | bool | Process execution status (`True` when CLI calls returned valid JSON). |
| `correct` | bool | Independent external acceptance-test result. |
| `agy_input_tokens` | int / blank | Raw Antigravity `usage.input_tokens` field. |
| `agy_cache_read_tokens` | int / blank | Raw Antigravity `usage.cache_read_tokens` (accumulates across turns; can exceed `agy_input_tokens`). |
| `agy_output_tokens` | int / blank | Raw Antigravity `usage.output_tokens`. |
| `agy_thinking_tokens` | int / blank | Raw Antigravity `usage.thinking_tokens`. |
| `evidence` | string | Concise scorer verification summary. |

Note on omitted column: the secondary research CSV included a derived `agy_uncached_tokens` column computed as `input - cache_read`. Because `agy` accumulates `cache_read_tokens` across turns, that formula produced negative numbers and is excluded here.

## `results/heavy-workloads.csv` (18 rows)

| Column | Type | Description |
|---|---|---|
| `pair` | int (1-3) | Randomized block index with fresh isolated sessions per workflow. |
| `task_class` | string | `H_MATLAB_MODEL_DEBUG`, `H_KICAD_SCH_FIX`, or `H_MULTIFILE_SOFTWARE`. |
| `workflow` | string | `A_codex_resume` or `C_delegation_resume`. |
| `total_ms` | int | Total wall-clock elapsed time in milliseconds. |
| `plan_ms` | int | Codex planning stage duration (0 for workflow A). |
| `exec_ms` | int | Implementation stage duration. |
| `verify_ms` | int | Codex final verdict acknowledgement duration (or external scoring stage for A). |
| `codex_calls` | int | Number of Codex CLI calls (1 for A, 2 for C). |
| `codex_raw_cum_in` | int | Cumulative Codex input tokens reported at the end of the turn. |
| `codex_raw_cum_cached` | int | Cumulative Codex cached input tokens reported at the end of the turn. |
| `codex_raw_cum_out` | int | Cumulative Codex output tokens reported at the end of the turn. |
| `codex_delta_in` | int | Incremental Codex input tokens added by this run. |
| `codex_delta_cached` | int | Incremental Codex cached input tokens added by this run. |
| `codex_delta_uncached` | int | Incremental Codex uncached input tokens (`delta_in - delta_cached`). |
| `codex_delta_out` | int | Incremental Codex output tokens added by this run. |
| `codex_delta_reas` | int | Incremental Codex reasoning output tokens added by this run. |
| `agy_calls` | int | Number of Antigravity CLI calls (0 for A, 1 for C). |
| `ok` | bool | Process execution status. |
| `correct` | bool | Independent external acceptance-test result. |
| `agy_raw_in` | int / blank | Raw Antigravity `usage.input_tokens`. |
| `agy_raw_cache_read` | int / blank | Raw cumulative Antigravity `usage.cache_read_tokens`. |
| `agy_delta_cache_read` | int / blank | Incremental Antigravity cache read tokens for this turn. |
| `agy_raw_out` | int / blank | Raw cumulative Antigravity `usage.output_tokens`. |
| `agy_delta_out` | int / blank | Incremental Antigravity output tokens for this turn. |
| `agy_delta_think` | int / blank | Incremental Antigravity thinking tokens for this turn. |
| `evidence` | string | Concise scorer output (e.g. `erc_violations=2`, `unittest_rc=0`, MATLAB metrics). |

## Missing financial fields

Per-call monetary cost and credit consumption were not reported by either CLI during the benchmark runs. They are omitted from the CSVs and recorded as `null` in `results/summary.json`.
