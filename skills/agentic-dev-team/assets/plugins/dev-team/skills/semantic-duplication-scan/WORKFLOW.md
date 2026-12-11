---
name: semantic-duplication-scan
description: "Detect business logic reimplemented in multiple architectural layers. Builds a persistent computation-register.json by annotating non-trivial computation functions with structured semantic descriptions, then clusters entries to surface duplicate domain concepts. Runs in full-scan mode on first use, incremental (git-diff-based) mode on subsequent runs. Use when the user wants to find logical duplication that linters and diff-scoped review agents miss \u2014 the same domain calculation independently reimplemented across layers."
---

# semantic-duplication-scan

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/semantic-duplication-scan.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
