# 10. Conclusion and future work

## Conclusion

For the tested Python, MATLAB, and KiCad engineering tasks, delegating code generation from Codex CLI to Antigravity CLI did not meet the adoption threshold.

- On small and medium screening tasks, direct delegation (B) was strictly dominated by Codex alone (A) across latency, input tokens, cached tokens, uncached tokens, and output tokens.
- On larger multi-file tasks with session reuse enabled on both sides, delegation (C) matched correctness (6/9 vs. 6/9), lowered Codex output by 80.9% and uncached input by 30.8% aggregate (86.2% median paired), but increased elapsed time by 77.3% and tripled total Codex input (+200.6%).
- Because monetary cost and quota weights were not reported by either provider, financial savings remain unverified.

Recommendation: keep Codex alone (with session reuse for multi-turn tasks) as the default workflow. Do not deploy a persistent delegation listener or add a third agent for workloads of this size.

## Future work

1. **Iterative tool-enabled loops**: allow both single-agent and delegated workflows to run `kicad-cli`, `matlab -batch`, and unit tests inside identical edit-check-repair budgets, then measure time and tokens to a valid fix.
2. **Larger task scales**: test multi-hour refactors and heavy MCP-driven sessions where output offload might amortize the startup and handoff overhead.
3. **API-billed telemetry**: repeat the benchmark using metered API endpoints that report exact per-call USD cost and fixed model IDs.
4. **Equal-scope code review**: give the reviewing agent full generated diffs rather than an external scorer verdict when evaluating review effectiveness.
