---
name: structure-review
description: "SRP violations, DRY, coupling, nesting depth, cognitive load, async-pattern judgment, file organization"
---

# structure-review

Read the [canonical Codex role](../../../../references/roles/dev-team/structure-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: always
Context needs: full-file
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- One responsibility per function/module; split when you need "and" to describe it.
- Inject dependencies; don't construct collaborators inline.
- Max ~2 nesting levels; early-return over else-chains.
- Before copying a block, extract it; third repeat is a defect.
