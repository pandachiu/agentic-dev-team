# Workflow: dev-team:doctor

Source: [plugins/dev-team/skills/doctor/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/doctor/SKILL.md). Source SHA-256: `a2f62389c7abcad3f82fea6765a6a0cbf8863d65a327242768d86a6f2debd613`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:doctor [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--json] [--fix]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/doctor/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Doctor

Run `python3 <PACK>/scripts/adt.py doctor --repo <repo> --json` and read
every reported check. This is a read-only availability and packaging check.
It must not install tools, create state, enable hooks or change configuration.

Explain whether the pack catalogue, selected resources, Git, Python and Codex
CLI are available. Distinguish an absent optional tool from a broken package.
Inspect project guidance and relevant declared test tools if the request is
about a specific workflow. Report native hook enforcement separately from
skill availability: a saved skill alone does not install lifecycle hooks.

`--fix` means propose and apply only the diagnosed, authorised local repair;
it is not a blanket installation or permissions override. Show the concrete
repair first if it changes host configuration. Verify the repaired condition
and report remaining gaps. Never create dummy gate receipts to clear a warning.
