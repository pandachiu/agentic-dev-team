# Workflow: dev-team:claude-setup-review

Source: [plugins/dev-team/skills/claude-setup-review/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/claude-setup-review/SKILL.md). Source SHA-256: `6068a2f6b0972a260cd66fcb7e03ae1b5cbd8c5113dc0430a34d79c27c9a96de`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:claude-setup-review [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--path <dir>] [--json]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/claude-setup-review/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Codex setup review

The historical route name remains an alias so existing commands resolve.
Audit the actual Codex setup: applicable `AGENTS.md`, personal/repository
skill discovery, `.codex/config.toml`, `.codex/agents/*.toml`, plugin
manifests, catalogue paths, MCP declarations and trusted lifecycle hooks.
Read each configuration with its real parser; JSON is not TOML. Use
`adt.py audit <path>` and `adt.py doctor --repo <repo> --json` for structural
checks, then inspect instruction clarity, stale paths, conflicting scopes,
missing tools and oversized automatic context.

Advisory by default. For every finding provide the exact file/key,
observable consequence and a minimal correction. Treat an unavailable
connector, model or hook as an availability gap, not a valid configured
feature. Never rewrite user-wide permissions or credentials to make an
example work. No provider-specific frontmatter is presumed enforceable.
