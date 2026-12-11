---
name: review-agent
description: "Run a single named review agent against target files. Use this when the user names a specific agent (e.g. \"run security-review\", \"check for test issues\", \"run js-fp-review on this file\") rather than wanting the full suite. Prefer this over /code-review when only one concern is relevant or speed matters. Also used by the orchestrator for inline review checkpoints during Phase 3 implementation."
---

# review-agent

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/review-agent.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
