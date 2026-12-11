# Native workflow runtime

Use `scripts/adt_runtime.py` when a workflow needs durable tasks, executed verification, scoped guards or pre-delivery evidence. It requires Python 3.10+ and Git, with no third-party Python packages. It does not call a model, install dependencies, approve actions or publish work. Resolve `<PACK>` from this installed skill directory.

## Start, inspect and resume

```bash
python3 <PACK>/scripts/adt_runtime.py --repo . run create --goal "Upgrade the application" --require-check test --require-check lint --require-review correctness --require-review delivery
python3 <PACK>/scripts/adt_runtime.py --repo . run status
python3 <PACK>/scripts/adt_runtime.py --repo . snapshot
python3 <PACK>/scripts/adt_runtime.py --repo . run stop --reason "Interrupted before the next slice"
python3 <PACK>/scripts/adt_runtime.py --repo . run resume
```

Global `--repo PATH` and optional `--run ID` precede the subcommands. A worktree has one active run. An explicit run ID permits inspecting an older run; another active run must be stopped before resuming it. Stop marks claimed tasks interrupted; it does not terminate native host agents or already-running commands, so stop those through the host first. Resume returns interrupted tasks to pending for a real new claim. It also marks an orphaned check interrupted when its recorded runner process no longer exists. Resume never turns old or failed evidence into a pass. A completed run cannot resume.

Creation defaults to a required check named `test`, no required reviewer roles, and hook gates for both `commit` and `publish`. Repeating `--require-check` replaces that default list, so a documentation workflow can require `docs` or `lint`. Repeating `--require-review` names the independent review roles required by the gate. Optional repeated `--gate-action commit|publish` selects hook-gated actions. Planning can proceed without checks; completion and delivery gates still require the configured evidence.

## Tasks and ownership

```bash
python3 <PACK>/scripts/adt_runtime.py --repo . task add runtime --title "Update runtime declarations"
python3 <PACK>/scripts/adt_runtime.py --repo . task add compatibility --title "Resolve compatibility changes" --depends-on runtime
python3 <PACK>/scripts/adt_runtime.py --repo . task claim runtime --agent-id <actual-native-agent-id>
python3 <PACK>/scripts/adt_runtime.py --repo . task block runtime --agent-id <actual-native-agent-id> --reason "Target runtime unavailable"
python3 <PACK>/scripts/adt_runtime.py --repo . task claim runtime --agent-id <actual-native-agent-id>
python3 <PACK>/scripts/adt_runtime.py --repo . task complete runtime --agent-id <actual-native-agent-id> --summary "Declarations updated; required checks passed"
```

Add prerequisite tasks first. Dependencies must already exist, which prevents cycles during task creation. A task cannot be claimed until its dependencies complete, or claimed by two agents at once. Only its claiming agent may complete or block it. A blocked task may be claimed again. Task completion requires fresh successful checks; use repeated `task add --require-check NAME` to select task-specific checks, otherwise it inherits the run's required checks. Agent IDs and completion summaries are caller attestations, not proof that the host dispatched an agent. Record only actual host identities and actual work.

## Execute checks and record real reviews

Inspect repository scripts before selecting commands. Execute an available, bounded check with argument separation:

```bash
python3 <PACK>/scripts/adt_runtime.py --repo . check run test --timeout 300 -- npm test
python3 <PACK>/scripts/adt_runtime.py --repo . check run lint --timeout 300 -- composer run-script analyse
python3 <PACK>/scripts/adt_runtime.py --repo . review record --role correctness --agent-id <actual-native-agent-id> --report /absolute/path/to/review.json --snapshot <reviewed-sha256> --verdict pass --mode independent
```

The two check commands are examples, not requirements to run npm or Composer in every repository. Commands execute as argument arrays with no implicit shell, no interactive stdin and a timeout of 1–3600 seconds. A check records its exact argv, exit status, before/after snapshots and a local output log capped at 1 MiB. Truncation is reported. A missing executable, timeout, non-zero exit, interruption, or changed source/index/HEAD cannot produce passing evidence. Tests that change tracked/generated source need the final source checked again. Normal ignored caches do not alter the snapshot.

There is deliberately no `record-check --passed` flag. Review outcomes are different: the helper can validate the supplied snapshot and report hash, but cannot authenticate a native agent ID or independently judge its report. `--verdict` accepts `pass`, `changes` or `incomplete`; `--mode` defaults to `single`. Required independent roles need explicit `--mode independent` with distinct actual agent IDs. Do not relabel a single-agent pass or fabricate a reviewer. Keep reports outside the reviewed source, for example beneath the `state_directory` shown by `run status`, so writing the report does not itself change the reviewed snapshot.

## Read-only PR preflight coordinator

Use `scripts/adt_pr.py` instead of creating a generic run for `dev-team:pr --check-only`. This coordinator discovers the repository's PHP/Node and declared quality checks, binds the exact base and candidate, creates a native run with required checks and two independent review roles, and executes the available commands. Composer fallbacks respect `config.vendor-dir`. It stores preflight scope, discovery fingerprint and tool-bound check receipts in the same run state. The native `gate check --action publish` validates base-ref drift, candidate HEAD/branch, required command identity, ignored tool/script fingerprints and the existing check/review receipts. It does **not** grant approval to publish.

~~~bash
python3 <PACK>/scripts/adt_pr.py --repo . discover --base <base> --expected-head <head>
python3 <PACK>/scripts/adt_pr.py --repo . check-only --base <base> --expected-head <head>
# Dispatch actual reviewers, then record their reports with `review record` above.
python3 <PACK>/scripts/adt_pr.py --repo . check-only --resume
# If missing executables were installed outside the workflow:
python3 <PACK>/scripts/adt_pr.py --repo . check-only --resume --rerun-checks
~~~

Returns `0` for PASS, `1` for FAIL, `2` for INCOMPLETE. If another run is active, it will not be silently replaced. Project scripts can create ordinary ignored output, so inspect them and use an isolated test environment. This is workflow evidence, not branch-protection enforcement.

Existing preflight runs made by v0.3.0 lack tool-bound receipts and cannot be promoted to PASS: stop the old run explicitly and create a fresh preflight. Separately executed checks or copied CI logs are not native receipts; rerun missing/stale checks with the coordinator. Tool fingerprints cover direct check launchers and scripts but not complete ignored dependencies, environment variables or remote services. Check logs are created with owner-only permissions and can still contain sensitive output.

## Gates and protective modes

```bash
python3 <PACK>/scripts/adt_runtime.py --repo . gate check --action commit
python3 <PACK>/scripts/adt_runtime.py --repo . gate check --action publish
python3 <PACK>/scripts/adt_runtime.py --repo . policy careful on
python3 <PACK>/scripts/adt_runtime.py --repo . policy freeze 'src/auth/**' 'tests/auth/**'
python3 <PACK>/scripts/adt_runtime.py --repo . policy guard 'src/auth/**' 'tests/auth/**'
python3 <PACK>/scripts/adt_runtime.py --repo . policy careful off
python3 <PACK>/scripts/adt_runtime.py --repo . policy unfreeze
python3 <PACK>/scripts/adt_runtime.py --repo . policy unguard
```

Gates reject missing, failed, stale or altered check evidence, unfinished tasks, missing/negative/stale required review attestations and changes outside the active freeze scope. `careful` and `freeze` can remain active during a valid commit or publication; the modes themselves are not failures. A passing gate establishes recorded workflow evidence, never permission to commit, push, create a PR, merge, publish or deploy.

Freeze uses repository-relative Python `fnmatch` patterns. As in the upstream guard, `*` can match `/`; prefer explicit directory patterns such as `src/auth/**`. Freeze records its starting content so later out-of-scope edits are caught at the gate even if an unsupported shell mutation bypassed the edit hook. Existing changes from before activation remain outside that freeze comparison. Guard enables careful and freeze together; unguard clears both. These commands require an active run. A standalone guard request can create a named guard run first. Do not disable a requested protective mode implicitly.

After all authorised delivery actions are finished, use `run finish`. It checks the final gate and marks the run complete. It must not be used early to avoid gating a later action. No active run means the native hook is a no-op; stopped/completed runs are also inactive.

## Native hook contract and limits

`scripts/adt_hook.py` reads one Codex JSON event on stdin. `SessionStart` restores the active run/task summary. `PreToolUse` reads canonical `Bash` or `apply_patch` input from `tool_input.command`; patch scope includes every add/update/delete path and move destination. Recognised shell writes include direct file commands, redirections and common in-place edits. Careful blocks a documented set of recursive removals, forced Git operations, destructive database statements, process termination and world-writable permission changes. Direct `git commit`, `git push`, `gh pr merge`, `gh release create` and common package publication commands consult the configured evidence gate. During an active run the hook **denies** direct `gh pr create`; use the executable `adt_pr.py create` path after explicit authorisation and a passing, current preflight. That coordinator independently validates remote branches, repository identity and resulting PR metadata.

The hook uses an explicit `hookSpecificOutput.permissionDecision: deny` response, not unsupported `continue: false`. It never returns permission approval. Invalid active-run state denies a supported pre-tool action with an explanation. Hook errors on the host, untrusted/disabled hooks, hosted tool paths, nested scripts/interpreters, aliases, complex shell syntax and alternative publication tools can bypass coverage. Git `-C` commands that target a different repository are not independently resolved by this adapter; run the tool in its real target repository. The state and review metadata are editable by the same user. This is a cooperative workflow guardrail, not a security or approval boundary. Use CI and native sandbox/permission controls for stronger enforcement.

Bundle native hooks only for a supported local Codex installation, where the user can inspect and trust them. Saving a cloud skill does not deploy/trust its scripts on a desktop. Current cloud orchestration does not run plugin command hooks. See [Codex hooks](https://learn.chatgpt.com/docs/hooks) and [plugin packaging](https://developers.openai.com/plugins/build/plugins).

### Retained guard bridge

For active runs, `adt_hook.py` invokes `adt_hook_bridge.py` after the native scope and evidence checks. The bridge adapts supported tools to these 15 retained guard modules. Each module keeps its original applicability rules; a guard being routed does not mean every project needs its prerequisite files.

| Native input | Retained modules |
| --- | --- |
| Every proposed `apply_patch` file, including both sides of a move | `pre_tool_guard`, `contract_version_guard`, `refactor_test_freeze_guard`, `boundary_events_write_guard`, `feature_record_guard` |
| After the complete patch passes | `verify_guard_edit_marker` |
| `Bash` command | `destructive_guard`, `refactor_test_bash_guard`, `internal_double_gate`, `pre_commit_knowledge_index`, `verify_guard`, `bash_retry_guard`, `stryker_xunit_shim_guard`, `mutation_testing_smoke_gate`, `scan_bash_command_for_banned_scripts`, `boundary_events_write_guard` |

For patches, content guards receive a source-compatible `Write` input with the complete proposed content. Adds, updates, deletes and moves are evaluated without changing source files. Decoding accepts native UTF-8/LF patches, exact context and anchors, at most 2 MiB per patch/source and 100 proposed file writes. It explicitly denies mismatched or fuzzy context, CRLF/update files without a final newline, ambiguous context-free insertions, conflicting paths, and unsupported hunk syntax. Split the patch or supply exact unchanged context when that happens. It does not fabricate content to obtain a pass. Deletions are represented by empty proposed content, and moves check both old and new paths.

The worker has a 25-second total budget; configure the enclosing hook timeout to at least 35 seconds to leave startup and native snapshot headroom. Missing modules, exceptions, non-zero guard results, reported precondition failures and worker timeouts produce an explicit denial. The bridge calls retained `main()` functions directly rather than their blanket exception-to-success script wrappers. Advisory diagnostics are preserved as context. The xUnit/Stryker guard can probe a version but no longer generates files; it directs the workflow to run the explicit generator when required. Original model-trigger hooks, pre-PR review dispatch and automatic revert hooks are not run by this bridge. Native evidence gates replace the original pre-PR review gate.

The worker sets `ADT_PACK_ROOT`, `ADT_COMPONENT_ROOT`, `ADT_PROJECT_ROOT` and a package-relative `PATH`. Its metrics go beneath `<absolute-git-dir>/agentic-dev-team/metrics`; it does not write installed package files or Python caches. Retained build-phase, memory and guard configuration still come from the caller's `.codex/` state, and some session counters use the system temporary directory. These retained states are separate from the native ledger's careful/freeze policies. Existing explicit legacy override variables are inherited, never enabled by the bridge; they do not bypass native evidence or scope checks.

To diagnose one retained guard against a saved canonical hook event, without executing the proposed action:

```bash
python3 <PACK>/scripts/adt_hook_bridge.py --guard contract_version_guard < hook-event.json
```

Diagnostic `--guard` is explicitly callable without an active run and can write that guard's audit/session state. Normal hook routing remains a no-op without an active run. Its output identifies the checked modules and the guard that denied the action. Unsupported tools and events are outside this adapter's coverage; the retained modules' recognisers and cooperative trust limits still apply.

## Storage, snapshot coverage and verification

State lives under `<absolute-git-dir>/agentic-dev-team/`, separately for linked worktrees: `active.json`, `runs/<id>.json`, bounded check logs and a short-lived writer lock. Writes use exclusive locking and atomic replacement. No index refresh, checkout, stage, commit, clean, dependency installation or source modification is performed by ledger/snapshot operations. Check subprocesses can have their ordinary declared effects. If a crash leaves `write.lock`, verify that its recorded writer has stopped before removing that single stale lock; never delete the run state to force a pass.

Snapshots include HEAD, index metadata, tracked raw file content and non-ignored untracked content. Symlinks are recorded without following the target; paths through an outside symlink are rejected. Reading raw bytes avoids Git clean/textconv filter execution. Ignored files, installed dependencies, environment variables, external services and runtime binaries are not fingerprinted. Submodules are refused because nested content is not certified. Snapshot size is limited to 1 GiB of raw files. A commit changes HEAD and therefore invalidates earlier evidence even when file bytes match; run final required checks after that commit before publication. Keep target runtime and integration coverage visible in the human report.

CLI exit codes: `0` success/pass, `1` failed check or denied gate, `2` usage/state error. The hook exits `0` with structured output, including explicit denials. Bridge diagnostics exit `2` when denied. Tests exercise state preservation, real check failures, staleness, output/timeout bounds, claims/dependencies, review identity/report integrity, multi-file/move patch scope and exact proposed contents, retained sensitive-file/version/refactor guards, freeze violations and clean-filter non-execution:

```bash
python3 -B -m unittest discover -s <PACK>/scripts -p test_adt_runtime.py -v
```
