# Workflow: dev-team:telemetry

Source: [plugins/dev-team/skills/telemetry/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/telemetry/SKILL.md). Source SHA-256: `c1d50ac8540ae6426b8b00fa428dee811aa003a94697d2e6b9f64ee1dcf44880`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:telemetry [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[on|off|status|report]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/telemetry/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Local opt-in telemetry

`status` reports whether the local usage collector is enabled and which
supported events it records. `on` or `off` records the user's explicit
choice in the adapted telemetry configuration; use the bundled telemetry
helper through `adt.py run-helper` after reading its `--help` and state path.
Do not reuse or copy another provider's telemetry settings.

Collect only command names, coarse outcomes, timestamps, pack version and
available numeric usage. No prompts, code, secrets, full paths or unsolicited
remote upload. Native hooks can collect events only on a surface where the
hook bundle is actually installed and trusted; otherwise record explicit
gateway invocations and describe that narrower coverage.

`report` aggregates the actual collected local events by command and outcome,
including recorded bypasses and review checkpoint results where supported.
Empty logs mean no collected evidence, not no activity. Disabling collection
does not delete existing history unless deletion is separately requested.
