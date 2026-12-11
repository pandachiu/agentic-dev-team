---
name: headless-run
description: "Run a Claude Code skill or command headlessly in an isolated subprocess \u2014 fresh session id, clean HOME and config dir, scrubbed env, JSON result, timeout. Use for scripted one-shot invocations and benchmark-harness cases (e.g. running /code-review once per case), to run an isolated claude -p, or to avoid a nested run reusing the parent Remote session identity or tool surface. Trigger phrases include \"run a skill headlessly\", \"isolated claude -p\", \"benchmark harness invocation\", \"run /code-review headlessly\", \"run it once per case\", and \"avoid nested session reuse\"."
---

# headless-run

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/headless-run.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
