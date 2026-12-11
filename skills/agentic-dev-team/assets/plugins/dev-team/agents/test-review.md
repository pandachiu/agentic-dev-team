---
name: test-review
description: "Test quality, coverage gaps, assertion quality, and test hygiene"
---

# test-review

Read the [canonical Codex role](../../../../references/roles/dev-team/test-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: always
Context needs: full-file
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- Assert observable behavior, not internal calls; every test has a specific assertion.
- Cover empty/null/boundary and the error path for each new branch.
- Double only what the blocker table allows; prefer real collaborators/fakes.
- Test names state the scenario and expected outcome.
