# Workflow: dev-team:context-loading-protocol

Source: [plugins/dev-team/skills/context-loading-protocol/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/context-loading-protocol/SKILL.md). Source SHA-256: `2312e238fd5ded3dab23a4e730dcdace7dad9282963727badea863bf710606bf`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:context-loading-protocol [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/context-loading-protocol/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Context loading protocol

Resolve the requested route, stage and scope from the catalogue. Read this
route and only the roles, knowledge and templates it calls for. Do not load
all 120 workflows or 62 roles into one context. Search indexes and headings
first, then read the relevant sections with enough surrounding evidence.

Preserve the user's objective, authorisation, exact source snapshot, decisions,
outstanding risks and verification results across handoffs. Pass each native
worker the minimal independent task, raw evidence, applicable project rules
and exact output contract. Do not pass a grading oracle or prior conclusions
to an independent evaluator.

Use host-reported context occupancy when available. A fixed 40% ceiling from
the upstream harness is a planning heuristic, not a measurable or enforceable
Codex limit. Do not invent token counts or set another provider's autocompact
environment variables. Save a concise run handoff before an actual context
boundary and resume from the durable state, rechecking changed material.
