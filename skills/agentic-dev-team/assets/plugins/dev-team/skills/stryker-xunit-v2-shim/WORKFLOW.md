---
name: stryker-xunit-v2-shim
description: "Build a xunit.v2 Stryker shim so Stryker.NET produces a valid mutation score for a xunit.v3 test project. Stryker.NET cannot observe mutant kills through xunit.v3 (it runs on the Microsoft Testing Platform), so a normal run reports a false near-zero score with almost every mutant reported Survived. Use this BEFORE running Stryker whenever the target .NET test project references xunit.v3 \u2014 including when mutation is enabled via /test-improve or /mutation-testing, or you are about to run dotnet-stryker \u2014 and as a rescue when a run already reported ~0% or everything Survived or the user says the score looks suspiciously low. When Stryker and xunit.v3 both appear, build the shim first."
---

# stryker-xunit-v2-shim

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/stryker-xunit-v2-shim.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
