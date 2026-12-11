---
name: test-design
description: "Deep test-design review and forward-design advisor. Dispatches test-review (tactical quality) and test-smell-review (xUnit smells, double selection, pyramid placement) in parallel, and runs the test-design-advisor worker to recommend how to test hard-to-test code. Use when the user says \"review my tests\", \"how should I test this\", \"is this testable\", \"design tests for this\", \"what's the right test for X\", \"test design review\", or before writing a suite for an untested module. For a single unit, pass --advise --path <file>. Advisory \u2014 it recommends, it does not edit."
---

# test-design

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/test-design.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
