# Workflow: marketplace-dev:scaffold-marketplace

Source: [plugins/marketplace-dev/skills/scaffold-marketplace/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/marketplace-dev/skills/scaffold-marketplace/SKILL.md). Source SHA-256: `a13ab79814c23a6cac9bab030e2011d151897c07b08c3b6511f54df83d1d8443`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team marketplace-dev:scaffold-marketplace [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<owner-handle> [--first-plugin <name>]`. Component: `assets/plugins/marketplace-dev`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/marketplace-dev/skills/scaffold-marketplace/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/marketplace-dev/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Scaffold a Codex marketplace

Resolve the catalogue identity, destination and optional first plugin.
For an empty destination run:

```bash
python3 <PACK>/scripts/adt.py scaffold-marketplace <name> <destination>
```

The catalogue belongs at `.agents/plugins/marketplace.json`. Local plugin
entries use `source: {"source":"local","path":"./plugins/<name>"}`;
resolve that path against the marketplace root, not the catalogue directory.
Add the first requested plugin using `marketplace-dev:scaffold-plugin` and
verify every source path. Keep plugin name/version and catalogue entries
consistent. Do not populate an author account or repository URL from guesses.

Add release/version automation only when requested and appropriate to the
actual repository hosting/build conventions. Do not copy upstream CI jobs
with write permissions or auto-publishing defaults into an unrelated repo.
Validate the catalogue and plugins with `adt.py audit <destination>` and
document local `codex plugin marketplace add <destination>` use. Publication
or remote repository creation is a separate requested action.
