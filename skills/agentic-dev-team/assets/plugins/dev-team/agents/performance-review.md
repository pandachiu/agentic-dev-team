---
name: performance-review
description: "Resource leaks, N+1 queries, unbounded growth, timeouts, algorithmic issues"
---

# performance-review

Read the [canonical Codex role](../../../../references/roles/dev-team/performance-review.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.

Scope: always
Context needs: full-file
## Authoring checklist

Write-time reflexes for the software-engineer; `scripts/authoring_digest.py` surfaces these per diff.

- No query or I/O inside a loop; batch or prefetch.
- Bound every collection, cache, and retry; set timeouts on every external call.
- Close resources (files, connections) via context manager/`finally`.
