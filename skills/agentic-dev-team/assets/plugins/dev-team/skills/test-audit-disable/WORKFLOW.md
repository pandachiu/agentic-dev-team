---
name: test-audit-disable
description: "Standalone worker. Audits the existing test suite for tests that cannot fail \u2014 no assertions, assertions on constants, expect-true, swallowed exceptions, self-equality \u2014 and disables each one by skip-and-tag (never deletes). Records each disabled test plus its reason in a JSON log under `.claude/memory/<workflow>/<slug>/` so a later phase can repair them. Pairs with `/coverage-baseline` to produce a true baseline coverage number."
---

# test-audit-disable

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/test-audit-disable.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
