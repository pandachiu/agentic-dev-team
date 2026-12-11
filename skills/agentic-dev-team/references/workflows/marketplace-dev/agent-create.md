# Workflow: marketplace-dev:agent-create

Source: [plugins/marketplace-dev/skills/agent-create/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/marketplace-dev/skills/agent-create/SKILL.md). Source SHA-256: `5f979163b04a9cb2d56a61b6020d41d5cac02c82e89292252ed26afc8627c20a`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team marketplace-dev:agent-create [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/marketplace-dev`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/marketplace-dev/skills/agent-create/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/marketplace-dev/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Create a Codex role or native custom agent

1. Resolve the intended capability, source standards, name, target owned
   package/project and review-versus-worker role. Read cited standards and
   existing roles before authoring. Check for overlapping scope and propose
   extension of an existing role when it fits the task better.
2. Keep the role portable by default: write a Markdown role reference with
   purpose, scope, evidence rules, required inputs, output contract,
   limitations and handoff boundaries. Review roles inspect independently;
   implementation roles receive only the authorised write scope.
3. If a persistent custom agent is requested, use the current Codex TOML
   schema or the pack's `export-agents` templates for `.codex/agents/`.
   Put role instructions in the supported instruction field. Inherit the
   host's model/settings unless the user chose an available native model.
   Never copy Claude YAML `tools`, `memory`, `color`, `isolation` or
   `max-turns` fields into TOML without a documented equivalent.
4. Tool access, worktree isolation, sandbox and maximum runtime are host
   controls. Implement them through actual supported runtime settings and
   launcher arguments; prose alone does not enforce them. Keep unsupported
   optional source flags visible as unmet/translated capabilities.
5. For review output preserve a valid structured contract, including status,
   category/severity/confidence, exact evidence locations and correction.
   For a worker specify created/changed artifacts, actual checks and gaps.
6. Add the role to the target's catalogue and link its selected knowledge.
   Keep prompt size proportional; load domain references on demand.
7. Write a positive and clean/control fixture plus deterministic expected
   checks. A fresh evaluator gets raw fixtures without the oracle. Run the
   relevant structural audit and evaluation, then report the evidence.

`--dry` produces a concrete proposed artifact without saving it. Changes to
personal skills use the host's Skill Creator lifecycle. Source URLs, unknown
runtime flags and semantic scope conflicts must not be silently discarded.
