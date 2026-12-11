---
name: co-evolution-audit
description: "Flag production files that churn repeatedly while their paired test files do not change \u2014 the \"Red Queen\" co-evolution gap. Uses git log --stat to compute per-file change frequency over a configurable window, applies language-aware pairing heuristics (Python, JS/TS, Go, Java, C#), and produces a ranked table of stale-coverage pairs. Feeds test-health and test-improve as prioritization input, not a standalone gate. Use when you want to find high-churn files whose tests have gone stale, or before running /test-improve to identify the highest- leverage targets first."
---

# co-evolution-audit

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/co-evolution-audit.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
