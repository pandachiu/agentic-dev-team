---
name: agent-create
description: "Create new Claude Code sub-agent files following the official schema and token-efficiency budgets. Handles both review agents (JSON output, read-only tools, \u2264 40-line body) and team agents (prose output, action tools, \u2264 75-line body). Use when the user says \"add an agent\", \"create a reviewer for X\", \"new team agent for Y\", or when /agent-add is invoked. Validates against /plugin-audit before writing. Updates the agent registry and plugin CLAUDE.md after success, and the repo's model/effort decision log when it has one."
---

# agent-create

Read the [canonical Codex workflow](../../../../../references/workflows/marketplace-dev/agent-create.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
