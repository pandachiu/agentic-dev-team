# Workflow: dev-team:cost-report

Source: [plugins/dev-team/skills/cost-report/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/cost-report/SKILL.md). Source SHA-256: `6e5e5c3a35a86f516eca6de42ee880c3b6f3854a13657f6d8dd59645fabe13a1`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:cost-report [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--transcript <path>] [--tolerance <n>]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/cost-report/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Cost and usage report

Read actual Codex run records or `agent_runner.py` JSON output and distinguish
token usage, elapsed time, attribution and monetary charges. Aggregate only
non-overlapping records with identifiable run/session IDs; never add repeated
cumulative token snapshots as if they were incremental usage.

Report per-run/per-role input, output and cached input tokens when exposed,
actual duration, completed tasks and unassigned usage. Include checkpoint
find/fix/no-op outcomes from the runtime ledger when available. An absent
field remains unavailable. Do not reuse Claude transcript joins, model
aliases, historical prices or hidden provider-specific accounting.

Dollar estimates require a user-supplied or currently verified price table
and the exact applicable billing model. Label estimates and formulae. A
ChatGPT subscription entitlement is not a per-token invoice. Pace/budget
projections require a stated period and trustworthy dated spend records;
otherwise report usage only. Exact context occupancy and per-phase resident
cost are unavailable unless the host exposes those values.

`--transcript` accepts an explicitly supplied supported Codex event log;
inspect its schema before parsing. `--tolerance` applies only to comparable
measurements. Privacy: persist counts and identifiers, not prompt/source text.
