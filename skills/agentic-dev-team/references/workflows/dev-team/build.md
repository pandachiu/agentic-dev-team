> **Codex v0.8 efficiency/recovery override:** Apply the risk-selected review roles from `adt_flow.py` (see [adaptive-policy.md](../../adaptive-policy.md)) instead of layering every original plan/build critic on top of the already-bound coordinator gates. Use explicit `build repair` and `plan amend` transitions; rerun all required checks and reviews after changes. For a PHP upgrade mentioning Node, do not scaffold a new JS project. Compare discovered native test identities instead of relying on file scanning.

> **Codex v0.7.2 delivery hand-off:** For new end-to-end plan → build → review work, follow [engineering-flow.md](../../engineering-flow.md) and its `adt_flow.py` executable coordinator. It binds check commands before plan review, rejects review reuse across revisions, and records real checks and separate post-write reviews without spawning agents or grant publication approval. Existing v0.7 `adt_delivery.py` runs are legacy and use a separate state store.

# Workflow: dev-team:build


> **Codex v0.5 native orchestration:** Read [native-agents.md](../../native-agents.md). Generate a pinned dispatch packet with `adt_agents.py plan --workflow build --repo <repo> --goal "..."` (and `--base`/`--head` where required). The packet only plans work; the Codex host must spawn real agents and return observed IDs/results. Use named registered agents when available, otherwise explicitly inject each role into a separate native worker. Treat absent delegation as a coverage gap, never a pass. In `build`, the writing agent must finish before independent reviewers run. Do not infer permission to publish or merge.

Source: [plugins/dev-team/skills/build/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/build/SKILL.md). Source SHA-256: `a52b6d58e78cb1b42c6a2e83ecfe453a16e11f5884eb6cd005ede5e10c771d52`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:build [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--plan <path>] [--yes] [--backstop-review=skip] [--candidates N] [--max-cost-usd X]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/build/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Procedure

Read all of these parts in order for this selected workflow; they form one procedure. Domain resources are loaded only when the procedure calls for them.

1. [Codex-specific execution adjustments](build-parts/part-01.md)
2. [7. Final test quality score (branch)](build-parts/part-02.md)
