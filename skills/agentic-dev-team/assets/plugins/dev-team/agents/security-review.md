---
name: security-review
description: "Injection, auth/authz, data exposure, security headers, crypto"
---

# security-review

Read the [canonical Codex role](../../../../references/roles/dev-team/security-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: always
Context needs: full-file
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- Validate/encode untrusted input at the boundary; parameterize queries, never concatenate.
- No secrets, tokens, or PII in code, logs, or error messages.
- Enforce authn/authz on every new route or handler, server-side.
- Use vetted crypto primitives; no MD5/SHA1 for security, no hand-rolled schemes.
