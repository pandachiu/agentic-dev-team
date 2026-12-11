---
name: run-report
description: "Report one orchestrated run's timeline \u2014 per-state dwell time, rejection count, hook denials/bypasses grouped by cause, and cost \u2014 joined from boundary-events.jsonl, cost-metering.jsonl, and workflow-states.jsonl for a given session_id (default: most recent). Use when the user asks \"how did that run go\", \"show the run report\", \"/run-report\", or wants a single view of a `/ship`/`/autoship`/`/build` run instead of cross-referencing streams by hand."
---

# run-report

Read the [canonical Codex workflow](../../../../../references/workflows/dev-team/run-report.md) and follow the pack runtime contract. This compatibility path preserves resource discovery; it is not a separately installed skill or agent.
