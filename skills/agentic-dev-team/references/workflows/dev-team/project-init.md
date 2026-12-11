# Workflow: dev-team:project-init

Source: [plugins/dev-team/skills/project-init/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/project-init/SKILL.md). Source SHA-256: `9e00d60ec3d81feceeed39a5a938e5c7e8473ce342680ef36633afbaf654f487`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:project-init [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--yes] [--force]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/project-init/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Codex-specific execution adjustments

Discover existing tooling before installing. Add PHP/Composer as a recognised stack through composer.json and PHP sources; prefer existing PHPUnit/Pest, PHPStan/Psalm, formatter and Infection conventions. Do not treat absent PHP tooling as an unsupported repository. Provider-specific MCP installation instructions below are historical signals: use current codex mcp help and actual approved integrations. Never generate a Claude settings JSON or weaken dependency checks to force an installation.

# Project toolchain initialisation

Discover the repository's existing toolchain, then add only the missing
capabilities within the user's requested setup scope. Keep existing providers
and configuration. `--dry-run` performs discovery and reports proposals only;
`--force` bypasses the idempotency shortcut; explicit `--yes` permits the
described defaults within existing authorisation, never a permissions bypass.

## 1. Detect stacks and tools

Use files, dependency declarations and executable probes, without network or
builds during detection. Recognise every applicable stack in a mixed repo:

| Evidence | Stack |
|---|---|
| package.json, JS/TS sources, tsconfig.json | JavaScript/TypeScript |
| pyproject.toml, requirements files, Python sources | Python |
| solution/project files, global.json | C#/.NET |
| pom.xml, Gradle files, Java/Kotlin sources | Java/JVM |
| composer.json, PHP sources | PHP/Composer (Codex pack extension) |

If the repository is empty and the task names a stack, use that explicit
requirement. If the stack remains genuinely ambiguous, ask a short question
or report the discovery limitation; never bootstrap an arbitrary language.

Read the adapted static-analysis registry and provider-binding contract:
[tool configurations](../../../assets/plugins/dev-team/skills/static-analysis-integration/references/tool-configs.md),
[language setup](../../../assets/plugins/dev-team/skills/static-analysis-integration/references/language-setup.md)
and [static self-heal](../../../assets/plugins/dev-team/skills/build/references/static-self-heal.md). Bind existing
qualified autofix/diagnostic providers first. Detect config, dependency and
executable signals separately; an installed binary without project configuration
may not be a qualified provider. Do not replace ESLint/Biome, Ruff/Black,
analyzers or build plugins merely because another provider is preferred.

PHP discovery respects existing PHPUnit/Pest, PHPStan/Psalm, formatter and
Infection conventions. Verify Composer runtime/extensions and scripts before
adding a tool. The original upstream registry has no PHP lane, so describe
this as an extension rather than inventing upstream results.

## 2. Establish the concrete plan

Produce three columns: existing and retained; missing and proposed; present
but unable to participate, with the reason. Include package/runtime versions,
scope of each install, configuration changes and checks that will prove it
works. Installation permission follows the actual request and host controls.

Compare live discovery with `.codex/init-state.json` only after probing the
filesystem. A matching prior stack and currently qualified providers can
skip repeated installation. A failed/missing tool or unresolved choice must
not be cached as a completed setup. `--force` runs the full assessment again.

## 3. Install and configure selected capabilities

Use the project's package manager and existing version constraints. Keep
linters, formatters, test runners and browser test libraries project-local.
Detect platform/package-manager support before suggesting a system CLI.
Read current official installation instructions for version-specific actions.
Reconcile dependency conflicts; never silently use force or legacy-peer-deps.

Select optional capabilities from actual signals using
[capability tool guidance](../../../assets/plugins/dev-team/skills/project-init/references/capability-tools.md): security scanner,
browser automation for a browser-facing project, ADR CLI where records are
used, GitHub CLI for a GitHub workflow, and Docker scanners for container
files. A review does not need every capability installed. Record declined or
unavailable tools and the affected features.

For CodeGraph, Repowise or another code intelligence provider, inspect its
actual current Codex integration. Prefer an existing connected tool. New
registration uses supported `codex mcp` commands or the real Codex TOML
schema, not another host's settings JSON. Do not run vendor installers that
inject provider-specific hooks into an unrelated configuration file. Index
only the requested repository; distinguish code-only indexing, full document
indexing and semantic enrichment, and report any missing service credentials.
Authentication remains with the host; never collect or copy credential files.

## 4. Greenfield JS/TS scaffold

For a requested new project in an empty/near-empty destination, offer the
original lightweight defaults: npm, ESM, functional style, Prettier,
EditorConfig, oxlint with an optional deeper ESLint pass, and Vitest.
Include Playwright only for browser-facing work. TypeScript and framework
CLIs follow the actual request; layer tooling over the generated framework
scaffold instead of overwriting it. Use [configuration templates](../../../assets/plugins/dev-team/skills/project-init/references/configs.md)
as a starting point, checking that they match installed tool versions.

Provide scripts for test, watch, coverage, lint, optional lint fix/deep pass,
format and format checking. Explain any proposed Git hooks and lifecycle
scripts before enabling them. Keep source, lockfile and configuration
consistent; do not convert an existing CommonJS package to ESM implicitly.
Ignore generated dependencies/build output and local secrets while retaining
explicitly tracked examples. Do not ignore the entire `.codex/` directory.

## 5. Verify and record

Run the configured tool probes and relevant initial tests/lint/build. Capture
actual exit codes and environment versions. On failure, diagnose and repair
within scope; do not continue as though setup completed. On success merge a
dated stack/provider/capability snapshot into `.codex/init-state.json`,
preserving other keys. Later runs still re-probe live state.

Report retained/new providers, configuration files, installed/skipped optional
capabilities, code intelligence coverage, actual checks and remaining gaps.
Changes to AGENTS.md, persistent native roles and hook trust are handled by
`dev-team:setup`, keeping toolchain detection separate from host setup.
