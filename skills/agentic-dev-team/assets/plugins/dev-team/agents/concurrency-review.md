---
name: concurrency-review
description: "Race conditions, async pitfalls, idempotency, shared state safety"
---

# concurrency-review

Read the [canonical Codex role](../../../../references/roles/dev-team/concurrency-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: always
Context needs: full-file
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- Shared mutable state needs a lock, atomic op, or confinement; else make it immutable.
- Make retried/at-least-once handlers idempotent.
- Await or join every spawned task; never fire-and-forget without error handling.
