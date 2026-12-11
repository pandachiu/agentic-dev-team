# Workflow: dev-team:performance-metrics

Source: [plugins/dev-team/skills/performance-metrics/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/performance-metrics/SKILL.md). Source SHA-256: `3f23583fcbd7c4ec3194fcee5c46ee77c45c08954b324dab1448e986e861bd75`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:performance-metrics [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/performance-metrics/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Engineering workflow performance metrics

Use actual runtime tasks, checks, reviewer results and Codex run envelopes.
Measure elapsed time, completion/failure counts, retries, review findings,
correction cycles and token usage where exposed. Join by real run/agent IDs;
report unmatched events rather than inferring attribution.

Compare like-for-like task scopes, tool versions and starting snapshots.
Report sample size, missing fields and uncertainty. Separate developer
throughput/latency from application benchmarks, which use
`dev-team:benchmark` or `dev-team:performance-benchmark`. Dollar accounting
follows `dev-team:cost-report`; unknown billing is never zero. Do not claim
task outcomes or parallel speedups from dispatch counts alone.
