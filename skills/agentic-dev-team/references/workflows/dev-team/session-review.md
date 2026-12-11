# Workflow: dev-team:session-review

Source: [plugins/dev-team/skills/session-review/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/session-review/SKILL.md). Source SHA-256: `12fd460357442087a07b0eff6c1970c832d9005005c2a34abd6ebe8b1ed6700c`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:session-review [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--cwd <path>] [--transcript <file>] [--out <report>] [--cross-machine]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/session-review/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Session review

Inspect the selected run's task/check/review ledger and authorised Codex event
exports. First surface pending decisions or blocked tasks, then summarise
repeated failures, stale assumptions, unnecessary retries, review value,
evidence gaps and costly context repetition. Tie every conclusion to actual
events; a transcript is not proof that a command succeeded.

Start with deterministic counts and a redacted digest. If deeper semantic
analysis is needed, give a fresh native reviewer only the relevant redacted
segment and task contract. Do not silently traverse private user histories
outside the requested session. Do not parse Codex logs using Claude message
schemas, `tool_use` joins or provider-specific transcript directories.

Produce actionable process improvements with evidence, expected effect and
a small evaluation. Hand persistent convention changes to
`dev-team:feedback-learning`; never modify the installed pack during review.
Trend comparisons require comparable complete sessions. Cross-machine
collection/export is separately opt-in and requires a concrete destination;
no sync account or remote uploader is configured by this workflow.
