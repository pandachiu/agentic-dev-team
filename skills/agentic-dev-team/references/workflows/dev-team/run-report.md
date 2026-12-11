# Workflow: dev-team:run-report

Source: [plugins/dev-team/skills/run-report/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/run-report/SKILL.md). Source SHA-256: `6f5c4c798fee69b3433d612764d6989e0d2a5a284dbb2c34623087645aee4d64`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:run-report [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--session <id>]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/run-report/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Run Report (#1167)

Role: worker. Reports one `session_id`'s composed run timeline by joining the
existing deterministic metrics streams — no model tokens spent parsing
transcripts.

`workflow-states.jsonl` (#1166) records only state *transitions*; current
state and per-state dwell time are always derived by replay
(`hooks/lib/workflow_state.py::derive_current_state()` /
`compute_dwell_times()`). `boundary-events.jsonl` records every guard hook's
block/warn/bypass decision. `cost-metering.jsonl` records per-session token
spend, but is keyed by transcript filename, not `session_id` — see Join
limitations below.

## Steps

1. **Run the report.** If the user passes `--session <id>`, use it; otherwise
   let the library auto-detect the most recent `session_id` seen across
   `boundary-events.jsonl` and `workflow-states.jsonl`:

   ```bash
   python3 "${ADT_COMPONENT_ROOT}/hooks/lib/run_report.py" report --session <id>
   ```

2. **Present a readable summary, not raw JSON.** Render the JSON the library
   prints as a short table/summary:
   - `session_id` and `current_state`
   - a `dwell_seconds` table, one row per state
   - `rejection_count` and `bypass_count`
   - `denials_by_cause` as a table of `matched_rule -> count`
   - the `cost` section: if `joinable` is `false`, say so plainly and show
     `reason` plus the `most_recent_entry` (if any) labeled as a rough,
     unattributed proxy — never present it as this session's actual cost.

3. If a stream file is absent, its section is simply empty (zero counts, no
   dwell times) — that is not an error; say so rather than treating it as a
   failure.

## Join limitations

`cost-metering.jsonl` entries are written by the `Stop` hook
(`hooks/cost_meter.py` → `hooks/lib/cost_meter.py::cmd_record()`) keyed by
transcript filename — the hook never learns the session ID, so there is no
reliable per-session join key today. Rather than guess an attribution the
data doesn't support, the report marks `cost.joinable: false` and surfaces
only the most recent recorded entry as an unattributed reference point. A
future stream-schema change adding `session_id` to `cost-metering.jsonl`
would let this become a real join.

## Privacy boundary

This report composes only fields the underlying streams already document in
`knowledge/telemetry-schema.md` (rule IDs, counts, state names, token/dollar
totals) — never command text, prompt text, or file contents.
