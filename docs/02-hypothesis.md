# 02. Hypothesis

The initial working hypothesis was straightforward:

> Delegating bounded implementation work from Codex CLI to Antigravity CLI will reduce Codex token consumption without reducing correctness or adding unacceptable wall-clock latency.

To make the decision falsifiable, I set an explicit adoption rule before building permanent automation:

- Adopt delegation as a default workflow only if it delivers at least 20% lower execution time or comparable cost, with no loss in independent correctness and no severe regression in secondary metrics.
- Reject or park delegation if startup, handoff, or context-reload overhead outweighs the savings on tested engineering workloads.

Both workflows were evaluated against the same independent external acceptance tests so that a clean process exit could never be mistaken for a correct engineering solution.
