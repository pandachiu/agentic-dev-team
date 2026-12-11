# Workflow: dev-team:harness-e2e-check

Source: [plugins/dev-team/skills/harness-e2e-check/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/harness-e2e-check/SKILL.md). Source SHA-256: `7e603034d524bf410194a21a26a1d9497f56fcebd207a8df95896ea71b84075c`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:harness-e2e-check [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--item N] [--output <path>]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/harness-e2e-check/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Harness end-to-end check

Run the installed Codex pack against an isolated, disposable fixture with
no production access. Confirm route discovery, native role dispatch, actual
check execution, report schema, snapshot freshness and resumption from saved
state. Exercise one blocked gate and one valid gate using actual execution
evidence. Record exact commands, runtime versions and returned native IDs.

When local hooks are installed, feed representative supported events and
inspect real allow/deny/context results; then test the trusted local client
path where practical. Unit hook fixtures alone do not establish desktop
installation. When hooks or native dispatch are unavailable, report those
dimensions as unverified rather than simulating completion.

Never run the upstream Claude e2e driver or treat a source-only portability
scan as end-to-end evidence. Use `dev-team:agent-eval` for deeper fixture
evaluation, with its isolation and grading-data separation rules.
