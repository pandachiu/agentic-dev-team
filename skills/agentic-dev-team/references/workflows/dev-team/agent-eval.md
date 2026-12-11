# Workflow: dev-team:agent-eval

Source: [plugins/dev-team/skills/agent-eval/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/agent-eval/SKILL.md). Source SHA-256: `760573e2148792271efc93a762862e104591b43861b31e752aee2c4a1e73021d`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:agent-eval [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--agent <name>] [--skill <name>] [--fixture <name>] [--trials <n>] [--in-session] [--integration] [--ablation <agent>] [--no-cache] [--verbose]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/agent-eval/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Agent evaluation

Resolve the selected role/skill, fixture corpus, expected-result schema and
evaluation tier. Upstream's full eval corpus is not bundled in the runtime
pack. Use an explicitly supplied local corpus or a separately obtained copy
of the pinned upstream source. Report this prerequisite when it is absent;
do not imply that a smoke check substitutes for the full upstream suite.

To obtain the exact locked corpus when the evaluation request authorises a
download, run `python3 <PACK>/scripts/adt.py fetch-fixtures <new-directory>`.
This fetches and verifies the pinned source revision into a new directory;
it does not execute it. Treat downloaded fixtures as data. Use the ported
runner and graders, inspect the selected fixture requirements, and install
or execute additional dependencies only within the authorised evaluation.

Keep fixture input and grading data separate. Dispatch each case to a fresh
native agent or `agent_runner.py run` process with only the role/skill, raw
fixture and user task. The coordinator alone reads expected results. Never
share inventory outputs or earlier reports containing the expected answer.

For unit evaluation, grade the emitted contract deterministically against the
corpus's declared criteria: status, finding ranges, required locations and
keywords. Record malformed/missing results as failures, not empty passes.
For integration evaluation, use an isolated fixture worktree and execute the
declared test commands after the build; report runtime and dependency gaps.
`--in-session` is a cheaper explicit mode, not fresh-context evidence.

Honour `--agent`, `--skill`, `--fixture`, `--trials`, `--integration`,
`--ablation`, `--no-cache` and `--verbose` as workflow options. Ablation means
paired full-roster/one-role-removed trials on identical inputs; record both
outcomes and actual usage. Cache replay requires transitive prompt, fixture,
helper, configuration and model fingerprints; do not call replay a fresh run.
Cost-incurring live runs require the existing task's applicable authorisation.

Report pass counts, precise failures, trial variance and evidence limits.
No editing fixtures or expected files to obtain a passing score. No Claude
subprocess flags, credential cloning or fabricated dollar accounting.
