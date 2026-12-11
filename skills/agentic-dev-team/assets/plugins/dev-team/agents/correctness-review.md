---
name: correctness-review
description: "Functional/behavioral defects where implementation diverges from evident intent (missing assignments, wrong operators, inverted conditions, missing guard clauses, off-by-one/boundary errors, unverified runtime/library claims, error-signalling divergence)"
---

# correctness-review

Read the [canonical Codex role](../../../../references/roles/dev-team/correctness-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: always
Context needs: full-file
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- Assign every variable you declare; no dead declarations.
- Interpolate strings meant to be dynamic (f-string/template); no literal `{x}`.
- Guard inputs the name/docstring promises to reject (empty, null, wrong type).
- Check `<` vs `<=`, length-1, first/last element on every range or slice.
- Re-read each condition: does true take the branch its name says?
- Verify library/runtime claims by running them; don't assert from memory.
- Match docstring error behavior (raise vs return) to what the code does.
