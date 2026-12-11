---
name: ship
description: "Run the full spec-to-merge pipeline as one command: spec, plan, small-batch build, code review, and a PR with auto-merge \u2014 pausing at the existing human gates. Idempotent per issue \u2014 a re-invocation for work already shipped or in-flight resumes/monitors instead of re-running the pipeline. Use when the user says \"ship this\", \"take this feature end to end\", \"implement this issue\", \"we need to build\", or wants the spec->plan->build->PR flow without re-assembling it each time."
---

# ship

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/ship.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
