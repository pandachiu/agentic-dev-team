# Role: dev-team:mutation-kill

Source: [plugins/dev-team/agents/mutation-kill.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/agents/mutation-kill.md). Source SHA-256: `c0c47bb9e411dd8f4b89ad0bd6695aafb0127ae19adc6074250875d361152b16`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. This is a role prompt for a real native worker, not an installed agent definition. Inherit current host permissions/model settings; enforce tool and write scope through real host controls.

Original resource directory: `assets/plugins/dev-team/agents/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

The source role requested project memory. Use the current run's explicit project state/handoff records; do not imply a hidden per-agent memory store has been installed.

## Procedure

Read all of these parts in order for this selected workflow; they form one procedure. Domain resources are loaded only when the procedure calls for them.

1. [Mutation Kill Agent](mutation-kill-parts/part-01.md)
2. [Pre-loop feasibility gate (xunit.v3 shim-first)](mutation-kill-parts/part-02.md)
3. [Go is advisory](mutation-kill-parts/part-03.md)
