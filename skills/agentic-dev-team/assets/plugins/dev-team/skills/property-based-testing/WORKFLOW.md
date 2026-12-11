---
name: property-based-testing
description: "Generate a runnable property-based test for a target function from its signature/docstring \u2014 a round-trip test when an encode/decode pair exists, or an invariant test when the docstring documents a postcondition (e.g. \"returns sorted\", \"is idempotent\"). Detects the project's language via project-init's stack detection, uses Hypothesis for Python and fast-check for JavaScript/TypeScript, and recommends running /mutation-testing against the generated suite afterward. Use when the user says \"generate a property test\", \"property-based test this function\", \"add Hypothesis/fast-check tests\", or wants round-trip/invariant coverage for a pure function rather than hand-written example-based tests."
---

# property-based-testing

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/property-based-testing.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
