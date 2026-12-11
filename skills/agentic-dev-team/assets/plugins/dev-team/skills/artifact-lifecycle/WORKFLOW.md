---
name: artifact-lifecycle
description: "Report on skill and agent usage data from ~/.claude/metrics/artifact-usage.json, classifying each artifact as active, stale (>= 30 days unused), or an archive candidate (>= 90 days unused). Proposes CLAUDE.md overrides for stale artifacts and exclusions for archive candidates. Pinned skills are always exempt. Use when the user asks to \"review artifact lifecycle\", \"find stale skills\", or \"/artifact-lifecycle\"."
---

# artifact-lifecycle

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/artifact-lifecycle.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
