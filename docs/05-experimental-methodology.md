# 05. Experimental methodology

The study consists of two randomized-block experiments totaling 54 observations across 7 task classes.

## Experiment 1: Screening benchmark (36 observations)

- **Design**: 3 workflows (A, B, C) x 4 task classes x 3 pairs = 36 runs.
- **Tasks**:
  - `T_PY_CORRECTION`: fix a buggy `weighted_mean` Python function.
  - `T_MATLAB_RLC_ANALYSIS`: compute 6 analytical metrics for an underdamped series RLC circuit.
  - `T_KICAD_ERC_VALIDATE`: inspect a KiCad 10 schematic S-expression and identify dangling global labels and text parameters.
  - `T_ENGINEERING_SPEC`: emit cutoff frequency and time constant JSON for a first-order RC low-pass filter.
- **Context note**: Workflow C reused sessions across the screening benchmark, including across repetitions, so earlier answers could influence later turns.

## Experiment 2: Larger engineering workloads (18 observations)

- **Design**: 2 session-reusing workflows (`A_codex_resume`, `C_delegation_resume`) x 3 multi-file task classes x 3 pairs = 18 runs.
- **Tasks**:
  - `H_MATLAB_MODEL_DEBUG`: fix 4 documented bugs across `pid_plant_sim.m` and `compute_metrics.m`.
  - `H_KICAD_SCH_FIX`: eliminate 2 `label_dangling` ERC errors in `filter_stage.kicad_sch` while preserving labels and parameter text.
  - `H_MULTIFILE_SOFTWARE`: fix 4 documented bugs across `models.py`, `validators.py`, and `ledger.py`.
- **Isolation**: each pair started fresh isolated Codex and Antigravity sessions for A and C. Task and workflow order were shuffled within each pair.

## Single-shot constraint and role asymmetry

All implementation prompts explicitly instructed agents not to run tools (`Do not run any tools.`). The external Python harness applied candidate files to temporary directories and executed verification afterward. This setup tests single-shot code generation and orchestration overhead, not autonomous MCP-based edit-check-repair loops.

In the larger delegated workflow (`C_delegation_resume`), the Codex planning call received only the task class label (not full source files), Antigravity received the plan plus full task prompt, and the final Codex call received the external scorer's verdict and evidence summary to acknowledge. It did not independently inspect the generated files.
