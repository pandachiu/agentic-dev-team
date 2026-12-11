# Workflow: marketplace-dev:plugin-audit

Source: [plugins/marketplace-dev/skills/plugin-audit/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/marketplace-dev/skills/plugin-audit/SKILL.md). Source SHA-256: `a0972a030c848755338e229f67405d769eb421a4540a81c2f42c5b3434b3787f`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team marketplace-dev:plugin-audit [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[plugin-dir] [--fix]`. Component: `assets/plugins/marketplace-dev`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/marketplace-dev/skills/plugin-audit/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/marketplace-dev/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Codex plugin audit

Resolve the target plugin or marketplace and run `adt.py audit <path>`.
Inspect portable manifest syntax/identity, catalogue path resolution,
skill frontmatter, local links, optional MCP schemas and native TOML agent
definitions. Check that shipped tools exist and that instructions match
their actual CLI/schema. Detect provider-specific stale tools/model names,
writes to installed caches, hidden network dependencies and untested claims.

Evaluate whether a capability belongs in a workflow, role or deterministic
script with `marketplace-dev:agent-type-advisor`. Check independent evaluation
inputs and expected results, output schemas and proportional prompt size.
Do not present a line-count preference as a runtime defect.

Report file/key, evidence, impact and minimal correction. `--fix` permits
reversible repairs to the requested owned package; retain unrelated files
and re-run affected validation. Do not claim hook enforcement or discovery
without an actual supported installation test.
