# Workflow: dev-team:review

Source: [plugins/dev-team/skills/review/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/review/SKILL.md). Source SHA-256: `569a6441a27a9a1112842ce2c75579cfb122c018b6ed020d9c5ef8dc2172ebfb`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:review [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--agent <name>] [--since <ref>] [--path <dir>] [--all] [--json] [--internal] [--force --reason "<text>"] [--static-analysis|--no-static-analysis] [--init-risks] [--background]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/review/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Review alias

Load `dev-team:code-review` from the catalogue and pass the user's arguments
through unchanged. Use its exact scope, routing, output validation and
evidence requirements. This alias adds no extra tool permissions and does
not turn a review request into authorisation to apply fixes or publish.
