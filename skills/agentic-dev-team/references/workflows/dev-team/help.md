# Workflow: dev-team:help

Source: [plugins/dev-team/skills/help/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/help/SKILL.md). Source SHA-256: `7632120c60b3f61c27431cffee6ec3f5cfe1ff15bf0196f00f6bd11db4623994`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:help [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--all]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/help/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Help

Run `python3 <PACK>/scripts/adt.py list --json` for the complete route
catalogue, or add `--namespace dev-team`, `marketplace-dev` or
`security-assessment`. Explain the smallest relevant route set for the
user's task. Use `adt.py show <namespace:command>` for a selected procedure
and `adt.py show <namespace:role> --role` for a specialist role.

Public invocation is `$agentic-dev-team <namespace>:<command> [arguments]`.
Unqualified commands resolve to the core dev-team namespace. Keep the
original command options as workflow inputs, not unimplemented shell flags.
Report actual local prerequisites with `doctor`; never suggest that listing
a capability proves its external tools or native hooks are installed.
