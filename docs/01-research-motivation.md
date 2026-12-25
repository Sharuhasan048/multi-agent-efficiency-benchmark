# 01. Research motivation

Multi-agent coding workflows are often proposed as a way to reduce LLM usage or improve engineering reliability. A common pattern splits responsibilities across two agents: one model plans and checks the result, while a second model handles code generation and edits.

Before investing in a persistent background listener, a permanent skill, or a three-agent workflow, I wanted empirical measurements on real engineering tasks rather than intuition. Two practical questions drove the study:

1. Does offloading code generation from Codex CLI to Antigravity CLI actually reduce total time or Codex token usage?
2. Does separating planning, execution, and verification improve correctness on software, control-simulation, and PCB-design tasks?

I restricted the experiment to two agents first (Codex CLI and Antigravity CLI) because two agents already capture the core handoff, serialization, startup, and context-reload overhead that any larger agent team inherits.
