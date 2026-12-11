# Workflow: marketplace-dev:agent-add

Source: [plugins/marketplace-dev/skills/agent-add/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/marketplace-dev/skills/agent-add/SKILL.md). Source SHA-256: `d6de00ac81bba22f4d895772b22b3331652aab76a2dfb9afa6c62d327798e6c7`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team marketplace-dev:agent-add [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<description-or-url> [--plugin <dir>] [--name <name>] [--type review|team] [--model sonnet|opus|haiku|fable|inherit] [--effort low|medium|high|xhigh|max] [--memory user|project|local] [--isolation worktree] [--color <color>] [--max-turns <int>] [--background true|false] [--skills <name1,name2,...>] [--context diff-only|full-file|project-structure] [--lang <exts>] [--dry]`. Component: `assets/plugins/marketplace-dev`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/marketplace-dev/skills/agent-add/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/marketplace-dev/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Add a role

Delegate the supplied description or standards URL and all relevant options
to `marketplace-dev:agent-create`. Preserve its review/worker distinction,
overlap check, dry-run mode, output contract and evaluation requirements.
Historical provider-specific options must be translated through real Codex
capabilities or reported unsupported; never substitute a model silently.
