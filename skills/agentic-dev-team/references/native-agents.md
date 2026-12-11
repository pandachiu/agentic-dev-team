# Native Codex agent orchestration (v0.7.0)

This is the **Codex** replacement for Claude's specialist Task/Agent dispatch. It separates (1) available role text, (2) optional local registration, (3) host-spawned agents, and (4) recorded results. The script does **not** create models/threads, change Codex settings, or authenticate host identities. Read the [Codex execution contract](codex-runtime.md) first.

## Local registration: explicit, non-destructive

Codex recognises custom agents from `~/.codex/agents/*.toml` for personal use or `.codex/agents/*.toml` at a trusted project root. Files require `name`, `description` and `developer_instructions`. They inherit parent model, permissions, sandbox and MCP configuration. Installed plugin **skills** do not automatically register agent TOMLs. Host trust and agent availability must be checked in the live client.

Resolve `<PACK>` from this skill's `SKILL.md`. Start by previewing a small role set:

```bash
python3 <PACK>/scripts/adt_agents.py register --scope personal --preset pre-pr
python3 <PACK>/scripts/adt_agents.py register --scope personal --preset pre-pr --apply
python3 <PACK>/scripts/adt_agents.py verify --scope personal --preset pre-pr
# For intact managed profiles from an older version, preview and explicitly upgrade:
python3 <PACK>/scripts/adt_agents.py register --scope personal --preset pre-pr --upgrade-managed
python3 <PACK>/scripts/adt_agents.py register --scope personal --preset pre-pr --upgrade-managed --apply
```

Other presets: `review`, `plan`, `build`, `security`, `ship`, `all`. Add `--role dev-team:security-review` for one role, repeat as needed. The 62 names are namespaced, e.g. `adt-dev-team-correctness-review` and `adt-dev-team-platform-engineer`, and do not override built-ins. No role sets a model or broadens the parent sandbox. `--apply` is the **only** flag that writes local agent files; without it, the output is a preview. Existing files are not overwritten by default. `verify` reports `outdated_managed` and an upgrade hint for intact managed profiles from an older pack. `--upgrade-managed --apply` updates only intact previously generated files for the same source role; user-edited files block the entire requested operation. Preview first. The generated profile includes its pack release for detecting stale registrations. Even a fresh TOML profile does not prove the host has loaded it.

For project-local registration replace `--scope personal` with `--scope project --repo /path/to/repo`, then review whether to commit the new `.codex/agents` files. Project registration changes the Git worktree, so do this **before** a clean preflight, not during one. The CLI supports `--destination /safe/path` for staging and tests.

### v0.7.1 engineering coordinator

For new end-to-end plan → build → review workflows, use [engineering-flow.md](engineering-flow.md). It dispatches plan challengers, a single writer and new post-write reviewers with bounded snapshots. Existing v0.6.1 custom agent profile TOMLs remain compatible because their source roles have not changed. The coordinator does not authenticate host IDs or move an agent's worktree automatically.

## Native dispatch and task ownership

Prepare a scope-bound request, for example:

```bash
python3 <PACK>/scripts/adt_agents.py plan --workflow pre-pr --repo . \
  --base <recorded-base-SHA> --head <candidate-SHA> --goal "Verify this PHP/Node upgrade"
python3 <PACK>/scripts/adt_agents.py plan --workflow build --repo . \
  --head <candidate-SHA> --goal "Implement the approved plan"
# For a detached/linked checkout and a host-created review, require isolation:
python3 <PACK>/scripts/adt_agents.py plan --workflow pre-pr --repo /path/to/linked-worktree \
  --base <base-SHA> --head <candidate-SHA> --goal "Independent review" --require-linked-worktree
# Run INSIDE EACH agent after observing `pwd` in its own execution context:
python3 <PACK>/scripts/adt_agents.py check-worktree --repo /path/to/linked-worktree \
  --cwd <actual-agent-pwd> --head <candidate-SHA> --require-linked-worktree
```

The resulting JSON contains agent profile names, the current source commit and comparison base, role hashes, wave ordering, role-specific prompts and read-only instructions. It marks execution cwd unverified until an agent runs the separate worktree check. A host-provided working directory in a tool-call request is not an observed subagent process cwd; if an agent retains the original session's Git root, the review must be reported out of scope/incomplete rather than attributed to the isolated checkout. It is **`prepared_not_dispatched`**, not a report of spawned agents. `--agents-dir <directory>` checks only whether profile TOMLs match; it cannot confirm host loading/trust.

In Codex Desktop/CLI, ask the host to **spawn actual agents** using those names and scoped prompts, then wait for all returned results. Inspect the subagent threads in the app or `/subagents` in the CLI. If a tool-backed session cannot select the custom name, spawn distinct built-in workers with the exact role instructions injected and disclose the fallback. If it cannot spawn distinct native agents at all, run useful single-agent work, but **independent review remains incomplete**. Do not create fake agent IDs, task results or agent transcripts.

- Same-wave reviewers are **read-only**, so independent lenses can run concurrently within host limits.
- `build` has one writing agent in wave 0. Independent spec/quality reviewers are wave 1 and must wait for the final implementation snapshot. Additional roles cannot turn into concurrent writers.
- Parallel implementation beyond that baseline requires isolated Git worktrees or documented disjoint-file ownership with explicit reconciliation. The planner does not guarantee filesystem isolation or enforce writes.
- Each task needs a named owner, clear acceptance criteria, bounded files, exact source SHA and a report format. Use `adt_runtime.py task add/claim/complete` where durable work tracking is needed; its tasks are caller-attested, not proof of host execution.

For a pre-PR review, the standard role-to-gate mapping is **`correctness`** → `adt-dev-team-correctness-review` and **`delivery`** → `adt-dev-team-platform-engineer` with a read-only delivery lens. The delivery agent should check CI, runtime/container, deployment descriptors, dependencies and missing validation, not implement platform changes. Use the actual returned host agent IDs when recording independent reports:

```bash
python3 <PACK>/scripts/adt_runtime.py --repo . snapshot
python3 <PACK>/scripts/adt_runtime.py --repo . review record --role correctness \
  --agent-id <observed-native-id> --report <absolute-report-file> \
  --snapshot <current-snapshot-sha256> --verdict pass --mode independent
python3 <PACK>/scripts/adt_runtime.py --repo . review record --role delivery \
  --agent-id <distinct-observed-native-id> --report <other-report-file> \
  --snapshot <same-snapshot-sha256> --verdict pass --mode independent
python3 <PACK>/scripts/adt_pr.py --repo . check-only --resume
```

Use verdict `changes` or `incomplete` when the evidence warrants it. A delivery reviewer cannot pass unavailable release-image evidence as if executed. The ledger verifies distinct IDs, snapshots and report hashes, **not** host identity authenticity or genuine independence. Independent completion is supported by inspecting native subagent threads; do not claim it was cryptographically proven. New commits or changed source invalidate old evidence.

## Known limits and validation

Custom-agent TOML generation is syntactically validated with Python `tomllib` and tested offline. There is no Codex executable in the package test environment and the local Desktop installation/trust cannot be inspected remotely. A saved ChatGPT plugin is not permission to modify `~/.codex`. The user must explicitly opt in to local registration. The workflow preserves `pr --check-only`, gated PR creation, and the agreed absence of GitHub CI integration. Plugin user-triggered publication still requires explicit authorisation.

Docs: [Subagents in Codex](https://learn.chatgpt.com/docs/agent-configuration/subagents) and [Codex plugin packaging](https://developers.openai.com/plugins/build/plugins).
