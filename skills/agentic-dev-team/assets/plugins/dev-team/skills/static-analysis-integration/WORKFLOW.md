---
name: static-analysis-integration
description: "SARIF-first pre-pass stage for /code-review that runs available static analysis tools and normalizes their output to the unified finding envelope defined in security-primitives-contract v1.0.0. Deduplicates findings across tools and passes confirmed issues to AI agents so they can focus on semantic concerns."
---

# static-analysis-integration

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/static-analysis-integration.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
