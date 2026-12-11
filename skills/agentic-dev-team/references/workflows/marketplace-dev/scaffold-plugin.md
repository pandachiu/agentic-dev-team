# Workflow: marketplace-dev:scaffold-plugin

Source: [plugins/marketplace-dev/skills/scaffold-plugin/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/marketplace-dev/skills/scaffold-plugin/SKILL.md). Source SHA-256: `e0a9ada71771fb769219a3a057fd572d99d5603f3c1078d73378954f226aedd6`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team marketplace-dev:scaffold-plugin [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<plugin-name> [--dir plugins/<plugin-name>] [--description "..."]`. Component: `assets/plugins/marketplace-dev`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/marketplace-dev/skills/scaffold-plugin/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/marketplace-dev/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Scaffold a Codex plugin

Resolve name, destination, purpose and overwrite constraints. Names are
stable lowercase hyphenated identifiers. For a new empty destination use:

```bash
python3 <PACK>/scripts/adt.py scaffold-plugin <name> <destination>
```

Produce a portable root `plugin.json`, a `skills/` directory and only the
optional MCP/resources the requested capability needs. Author each skill
with `SKILL.md` name and description plus a bounded procedure; reference
supporting files relatively. Use `extensions.com.openai` only for verified
OpenAI-specific metadata. No Claude settings file, install-script side
effects or inert agent YAML is needed.

Add a focused example task and validation plan. For an existing destination,
inspect and merge safely rather than reinitialising it. Run
`adt.py audit <destination>`, fix structural errors and report exact created
files. Creating a package does not publish it or install connectors.
