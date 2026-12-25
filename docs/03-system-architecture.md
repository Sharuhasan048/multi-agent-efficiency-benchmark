# 03. System architecture

The study compares three workflow topologies orchestrated by a local Python harness.

## Workflow A: Codex alone (baseline)

One Codex CLI call receives the task prompt and fixture files, then outputs structured JSON containing the candidate answer or modified files. The external Python harness scores the output. In the screening benchmark, every call started fresh. In the larger workload benchmark, Workflow A reused one Codex session per pair (`A_codex_resume`) to isolate delegation overhead from session-reuse caching.

Diagram source: [../architecture/single-agent.mmd](../architecture/single-agent.mmd).

## Workflow B: Direct delegation (screening only)

Three fresh CLI calls run sequentially: Codex plans, Antigravity (`agy`) executes, and Codex reviews. No session context carries between stages or tasks. This isolates the raw worst-case cost of cold orchestration.

Diagram source: [../architecture/direct-delegation.mmd](../architecture/direct-delegation.mmd).

## Workflow C: Session-reuse delegation

Codex and Antigravity each reuse a session across tasks so system instructions and prior context stay cached. In the larger workload benchmark, each pair started fresh isolated sessions for A and C and shuffled task order within the pair.

Diagram source: [../architecture/session-reuse.mmd](../architecture/session-reuse.mmd).

## Separation of responsibilities

- **Codex CLI**: planning (in B and C), direct implementation (in A), and review or verdict acknowledgement (in B and C).
- **Antigravity CLI (`agy`)**: delegated code generation and engineering artifact synthesis (in B and C).
- **External Python harness**: deterministic timing, JSON parsing, isolated temp directories, and independent scoring via Python unit tests, MATLAB batch evaluation, and `kicad-cli`.
