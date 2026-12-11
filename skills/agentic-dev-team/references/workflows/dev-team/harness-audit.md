# Workflow: dev-team:harness-audit

Source: [plugins/dev-team/skills/harness-audit/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/harness-audit/SKILL.md). Source SHA-256: `cb347ccf205afe42f21b9372dd6067a2a0d6deb7d1cb67dfbbf46baea5b2386c`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:harness-audit [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--output <path>] [--pdf]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/harness-audit/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Procedure

Read all of these parts in order for this selected workflow; they form one procedure. Domain resources are loaded only when the procedure calls for them.

1. [Harness Audit](harness-audit-parts/part-01.md)
2. [1886 moved this gate from `git commit` (`hook == "pre_commit_review"`) to](harness-audit-parts/part-02.md)
3. [9. Present results](harness-audit-parts/part-03.md)
