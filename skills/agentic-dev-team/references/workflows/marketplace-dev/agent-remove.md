# Workflow: marketplace-dev:agent-remove

Source: [plugins/marketplace-dev/skills/agent-remove/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/marketplace-dev/skills/agent-remove/SKILL.md). Source SHA-256: `e7d855a72f20679650a8821acd89deb59dc0e9cc7250c31ac32ec94758fb14d2`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team marketplace-dev:agent-remove [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<agent-name> [--plugin <dir>] [--dry]`. Component: `assets/plugins/marketplace-dev`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/marketplace-dev/skills/agent-remove/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/marketplace-dev/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Remove a role

Resolve the exact owned role definition and inventory catalogue entries,
native custom-agent files, workflow references, tests and documentation.
`--dry` reports the complete proposed change. The user's explicit request
to remove this exact role is authorisation; ask only if the target or
consequences are materially ambiguous.

Remove the selected role and its own registry entries, then repair or flag
callers that would otherwise dispatch a nonexistent role. Do not delete
unrelated knowledge or shared helpers. Preserve recovery through the target
repository's normal change history and run the structural audit and affected
tests. Do not edit third-party installed caches. A personal saved skill's
uninstall/delete operation must use the host's Skill Creator lifecycle.
