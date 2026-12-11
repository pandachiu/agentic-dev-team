# Workflow: dev-team:headless-run

Source: [plugins/dev-team/skills/headless-run/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/headless-run/SKILL.md). Source SHA-256: `080af9400a03d3c6152350646edbe016d70e381dc8654be8cf410d2c9134a855`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:headless-run [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<prompt-or-slash-command> [--cwd DIR] [--model MODEL] [--timeout SECS]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/headless-run/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Headless Codex run

Start a real Codex subprocess when a fresh isolated model context is needed,
such as an evaluation or independent review. Resolve an explicit repository,
task prompt, allowed mutation scope and time limit. Use the existing Codex
authentication/configuration normally; do not copy credential stores or
set a fake home to bypass client settings.

```bash
python3 <PACK>/scripts/agent_runner.py run --repo <repo>           --prompt-file <task.txt> --sandbox read-only --timeout 300           --output-format json
```

`--prompt TEXT` is the inline alternative. Optional `--agent <namespace:role>`
loads the exact bundled role, `--model` requires an explicitly selected native
Codex model identifier, and `--resume` requires an actual returned session ID.
Use `workspace-write` only for an authorised implementation task in an
isolated worktree. A fresh process isolates conversation context; it does not
isolate the filesystem by itself. Use distinct worktrees when writes could
collide, and verify the selected base SHA and source state.

Read exit status and the JSON envelope: `session_id`, `result`, `is_error`,
`usage`, `duration_ms`, `num_turns`. Missing usage/cost is unknown. Do not
treat absent billing information as zero spend or claim a dollar cap was
enforced. Retain only the logs needed for the task and redact credentials.
A failed/absent Codex executable is a real unmet prerequisite. Never switch
to fabricated reviewer output or a shell command with permission bypasses.
