---
name: js-fp-review
description: "Array mutations, parameter mutations, global state, impure side effects, and point-free/composition opportunities in JS/TS"
---

# js-fp-review

Read the [canonical Codex role](../../../../references/roles/dev-team/js-fp-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope:
- **/*.js
- **/*.ts
- **/*.jsx
- **/*.tsx
- **/*.mjs
- **/*.cjs
Scope: JavaScript and TypeScript files only (`.js`, `.ts`, `.jsx`, `.tsx`, `.mjs`, `.cjs`).
Context needs: diff-only
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- `const` by default; never `var`, and no `let` that is never reassigned.
- Don't mutate arrays or parameters: spread/`toSorted`/`toReversed`/`slice` instead of `push`/`sort`/`splice`; return new objects.
- No `delete param.prop` or `Object.assign(existing, ...)`; target a fresh object.
- Keep functions pure; isolate side effects and global (`window.*`) state at the edge.
