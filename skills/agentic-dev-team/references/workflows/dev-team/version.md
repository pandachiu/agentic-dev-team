# Workflow: dev-team:version

Source: [plugins/dev-team/skills/version/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/version/SKILL.md). Source SHA-256: `b732c81872fb2b3ccf9c01841e4c8aa5a2c14f349b0c1a99c5474b8d4936277b`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:version [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/version/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Version

Run `python3 <PACK>/scripts/adt.py version`. Report the Codex pack version,
pinned upstream commit and original component versions separately. The
adaptation's version is not the upstream plugin version. Do not inspect
another provider's plugin cache or infer installation from a directory name.
