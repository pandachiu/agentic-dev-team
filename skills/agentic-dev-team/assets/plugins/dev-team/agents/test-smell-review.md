---
name: test-smell-review
description: "xUnit test smells, test double selection, and test-pyramid layer placement"
---

# test-smell-review

Read the [canonical Codex role](../../../../references/roles/dev-team/test-smell-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: test-files
Context needs: full-file
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- One behavior per test; no `if`/loops/try-catch around assertions.
- Name expected values or derive them; no bare magic numbers in assertions.
- Deterministic: no shared state between tests, sleeps, or real network/disk/DB in a unit test.
- Assert outcomes, not call order or counts; Stub + state assertion before Mock.
- Extract a builder or custom assertion for the third copy-pasted arrange/assert block.
