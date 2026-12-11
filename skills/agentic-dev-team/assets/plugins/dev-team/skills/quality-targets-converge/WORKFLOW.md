---
name: quality-targets-converge
description: "Multi-workflow convergence worker. Closes the gap between the current test suite and the four quality targets (line+branch coverage \u2265 90%, zero surviving mutants, 100% deterministic, fastest pre-merge wall-clock achievable on-machine). Each iteration reads the latest measurements, picks the largest gap, and dispatches the smallest action that moves it. Stops only when all four targets are green or each gap is explicitly waived by the operator with a recorded reason. Called by `/test-improve` (Phase 8) via `--workflow test-improve`."
---

# quality-targets-converge

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/quality-targets-converge.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
