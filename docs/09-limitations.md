# 09. Limitations

These findings are descriptive observations from a focused single-machine study, not a general ranking of AI providers or multi-agent architectures.

- **Small sample size**: 3 repetitions per task class in each experiment (54 total runs). No statistical significance claims are made.
- **Single-machine environment**: all measurements ran on one Windows workstation with specific CLI versions (Codex CLI `0.180.0-alpha.5`, Antigravity CLI `1.6.4`, KiCad `10.0.9`, MATLAB `R2025b Update 7`).
- **Session carryover**: screening workflow C reused sessions across tasks and repetitions. Larger-task pairs isolated A and C per pair, but tasks inside each pair still shared a session.
- **Cold-start and cache effects**: turn 1 cold loads dominated aggregate uncached totals, producing the gap between 86.2% median paired savings and 30.8% aggregate savings.
- **Model variability**: neither CLI guaranteed fixed underlying model identifiers or weights across runs.
- **Missing financial telemetry**: per-call USD costs and subscription quota weights were unavailable. Only coarse 1% Antigravity quota deltas were observable.
- **Role asymmetry**: in the larger delegated workflow, Codex planning saw only the task class and Codex review saw only the external scorer verdict. Lower Codex output partly reflects this narrow prompt scope.
- **Single-shot constraint**: agents were forbidden from running tools during generation, preventing iterative debugging loops.
- **Untested configurations**: no three-agent architecture and no persistent background listener were benchmarked.
