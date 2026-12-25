# Larger Engineering Workloads

The second experiment compared two session-reusing workflows across 3 multi-file engineering tasks with 3 randomized pairs (18 total observations).

- **Workflows**: `A_codex_resume` (control with session reuse), `C_delegation_resume` (delegation with session reuse)
- **Tasks**: `H_MATLAB_MODEL_DEBUG`, `H_KICAD_SCH_FIX`, `H_MULTIFILE_SOFTWARE`
- **Prompts and scorers**: [../prompts/task-prompts-and-scoring.md](../prompts/task-prompts-and-scoring.md)
- **Fixtures**: [../fixtures/](../fixtures/)
- **Frozen acceptance tests**: [../acceptance-tests/](../acceptance-tests/)
- **Sanitized dataset**: [../../results/heavy-workloads.csv](../../results/heavy-workloads.csv)

Each pair started fresh isolated sessions for A and C and reused them across the three tasks in shuffled order.
