---
name: autoship
description: "Orchestrate a bounded round of automated issue processing: reclaim orphaned in-progress issues, discover eligible `autoship:ready` issues, and invoke `/ship` sequentially for each \u2014 stopping at cost or count caps and surfacing blocked items without halting the round. Requires `--max-issues` and `--max-cost-usd`. Use when you want a self-contained automated delivery round driven from the issue tracker."
---

# autoship

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/autoship.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
