# Workflow: dev-team:fix

Source: [plugins/dev-team/skills/fix/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/fix/SKILL.md). Source SHA-256: `8edd49a7393069533c12d194a8925cccdc1ed09add6def14685568909872d889`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:fix [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<bug description> [--triage-record <path>]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/fix/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Procedure

Read all of these parts in order for this selected workflow; they form one procedure. Domain resources are loaded only when the procedure calls for them.

1. [Fix](fix-parts/part-01.md)
2. [Step 6: Delegate to dev-team:pr for review and merge](fix-parts/part-02.md)
