---
name: proxy-resilience
description: "Bounded backoff, retry ceiling, and escalation convention for repeated failures against a corporate Anthropic proxy. Use when you observe repeated HTTP 429 rate-limit responses or connection-refused errors that reference a proxy host, or the user says \"proxy is rate-limiting\", \"429 from the proxy\", \"proxy connection refused\", or \"corporate proxy is flaky\"."
---

# proxy-resilience

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/proxy-resilience.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
