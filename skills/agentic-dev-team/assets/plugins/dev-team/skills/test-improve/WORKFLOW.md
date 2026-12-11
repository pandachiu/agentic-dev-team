---
name: test-improve
description: "Consolidated analyze-then-improve test orchestrator. Defaults to lightweight ceremony; opts into heavier capabilities (Gherkin extraction, mutation testing, refactor-for-testability) only when the operator asks. Always baselines coverage (and mutation, when enabled) before any test change, runs the end-of-phase review loop after Phases 5 and 7, and produces a stable 10-section executive-summary report. Use when the user says \"improve our tests\", \"modernize the test suite\", \"upgrade our tests\", or runs /test-improve."
---

# test-improve

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/test-improve.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
