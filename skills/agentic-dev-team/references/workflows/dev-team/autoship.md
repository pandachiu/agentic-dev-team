# Workflow: dev-team:autoship

Source: [plugins/dev-team/skills/autoship/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/autoship/SKILL.md). Source SHA-256: `dc71129b8a6b897df64f5a4a6aab102cb51e70c229e3e7f0f30c5a5b1584a692`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:autoship [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `--max-issues N --max-cost-usd N [--dry-run] [--label LABEL] [--max-batch-size N]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/autoship/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Procedure

Read all of these parts in order for this selected workflow; they form one procedure. Domain resources are loaded only when the procedure calls for them.

1. [Codex-specific execution adjustments](autoship-parts/part-01.md)
2. [Step 2b — Ungrouped-issue grouping](autoship-parts/part-02.md)
3. [Step 3 — Per-dispatch-unit processing loop](autoship-parts/part-03.md)
4. [Step 4 — Round summary](autoship-parts/part-04.md)
