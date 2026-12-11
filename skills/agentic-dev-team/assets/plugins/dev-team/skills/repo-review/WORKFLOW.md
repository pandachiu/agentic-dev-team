---
name: repo-review
description: "Whole-repository drift review for the review agents that a per-diff /code-review pass cannot meaningfully evaluate \u2014 accumulated file/CLAUDE.md size drift, AI-provenance verification debt, harness-config completeness, and cross-file frontend component duplication. Use when the user asks for a \"repo review\", \"drift review\", \"whole-tree review\", wants to check accumulated size/token drift, verification debt, or duplicated frontend components across the WHOLE codebase rather than a single diff, or periodically (e.g. every N merged PRs) to catch drift no single diff-scoped review would surface. Report-only \u2014 never gates a commit."
---

# repo-review

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/repo-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
