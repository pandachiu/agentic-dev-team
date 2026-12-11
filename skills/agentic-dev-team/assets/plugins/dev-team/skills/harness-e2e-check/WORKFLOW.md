---
name: harness-e2e-check
description: "On-demand end-to-end integration check of the dev-team plugin's own harness mechanisms \u2014 failure-class routing, dead-end detection, evidence bundles, invariants/rollback, the REFACTOR-phase test-freeze guard family, lesson-validation weighting, and the handoff rename \u2014 running each live rather than trusting a per-PR test result. Originated as issue #907's post-merge integration test plan; this is that plan made repeatable. Use when the user says \"run the harness e2e check\", \"re-run 907\", \"smoke-test the harness\", or after any batch of harness-mechanism changes lands on main."
---

# harness-e2e-check

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/harness-e2e-check.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
