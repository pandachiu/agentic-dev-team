---
name: naming-review
description: "Naming clarity, conventions, magic values, and consistency"
---

# naming-review

Read the [canonical Codex role](../../../../references/roles/dev-team/naming-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: always
Context needs: diff-only
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- Names state intent: functions are verbs, values are nouns.
- Booleans `is/has/can/should`; collections plural; no type-suffix names (`dataList`).
- Replace magic numbers/strings with named constants.
- Match sibling naming conventions in the file before inventing new ones.
