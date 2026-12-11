> **Codex v0.7.2 delivery hand-off:** For new end-to-end plan → build → review work, follow [engineering-flow.md](../../engineering-flow.md) and its `adt_flow.py` executable coordinator. It binds check commands before plan review, rejects review reuse across revisions, and records real checks and separate post-write reviews without spawning agents or grant publication approval. Existing v0.7 `adt_delivery.py` runs are legacy and use a separate state store.

# Workflow: dev-team:code-review


> **Codex v0.5 native orchestration:** Read [native-agents.md](../../native-agents.md). Generate a pinned dispatch packet with `adt_agents.py plan --workflow review --repo <repo> --goal "..."` (and `--base`/`--head` where required). The packet only plans work; the Codex host must spawn real agents and return observed IDs/results. Use named registered agents when available, otherwise explicitly inject each role into a separate native worker. Treat absent delegation as a coverage gap, never a pass. In `build`, the writing agent must finish before independent reviewers run. Do not infer permission to publish or merge.

Source: [plugins/dev-team/skills/code-review/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/code-review/SKILL.md). Source SHA-256: `b11a8797ba800a29367d93c214aab27f6ebb27ad091257bb3227a33393ca34c9`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:code-review [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--agent <name>] [--since <ref>] [--path <dir>] [--all] [--json] [--expand <finding-id>|all] [--internal] [--force --reason "<text>"] [--static-analysis|--no-static-analysis] [--init-risks] [--background] [--pdf]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/code-review/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Procedure

Read all of these parts in order for this selected workflow; they form one procedure. Domain resources are loaded only when the procedure calls for them.

1. [Codex-specific execution adjustments](code-review-parts/part-01.md)
2. [Auto-scope (uncommitted changes):](code-review-parts/part-02.md)
3. [6a. Review-fix loop](code-review-parts/part-03.md)
