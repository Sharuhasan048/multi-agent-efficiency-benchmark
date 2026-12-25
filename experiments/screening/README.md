# Screening Benchmark

The screening experiment ran 3 workflows across 4 small-to-medium task classes with 3 randomized pairs (36 total observations).

- **Workflows**: `A_codex_only`, `B_direct_delegation`, `C_session_reuse_delegation`
- **Tasks**: `T_PY_CORRECTION`, `T_MATLAB_RLC_ANALYSIS`, `T_KICAD_ERC_VALIDATE`, `T_ENGINEERING_SPEC`
- **Prompts and scorers**: [../prompts/task-prompts-and-scoring.md](../prompts/task-prompts-and-scoring.md)
- **Fixtures**: [../fixtures/](../fixtures/)
- **Sanitized dataset**: [../../results/screening.csv](../../results/screening.csv)

All implementation prompts prohibited tool calls. The external Python harness scored every returned JSON payload against deterministic checks or ground-truth constants.
