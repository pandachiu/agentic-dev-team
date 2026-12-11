# Workflow: dev-team:agent-audit

Source: [plugins/dev-team/skills/agent-audit/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/agent-audit/SKILL.md). Source SHA-256: `bad78fc3e2dd86083312c5472045a3a94c90f789794f7f9a6b5d39cf0fa4927c`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:agent-audit [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[file-path | --all] [--fix]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/agent-audit/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Agent and skill audit

Resolve the requested pack/plugin/skill or role and run
`python3 <PACK>/scripts/adt.py audit <path>`. Audit native Codex formats:
portable `plugin.json`, actual catalogue paths, `SKILL.md` name/description,
and supported `.codex/agents/*.toml` definitions or bundled role references.
Review the boundary between workflow orchestration and deterministic helpers,
role output contracts, knowledge links, evaluation coverage and context size.

Do not enforce Claude agent YAML fields, provider model aliases or tool names
on Codex artifacts. Prose restrictions are not a technical sandbox. Check
hooks against the actual installed host event/input/output contract.

`--fix` permits focused reversible repairs to the requested owned artifact;
show material behaviour changes and run relevant validation. Do not edit
third-party plugin caches, mutate all projects or manufacture evaluation passes.
