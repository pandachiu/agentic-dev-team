# Codex lifecycle hooks (v0.6.1)

This is a **bounded native adaptation**, not a claim that every original Claude hook is automatic. For the 57 source hook registrations, read [hook parity matrix](hook-parity-matrix.md) and `assets/port-metadata/hook-capability-map.json`. The existing 16 retained PreToolUse guard routes and four native replacement contracts remain unchanged. Other source hook logic is still explicit/manual unless separately tested and enabled.

## What is automatic when Codex trusts the plugin hooks

The plugin's `hooks/hooks.json` declares:

| Event | Effect | Enforcement level |
| --- | --- | --- |
| `SessionStart` | Restore active workflow context through `adt_hook.py` | Advisory context |
| `PreToolUse` (`Bash`, `apply_patch`) | Existing active-run guards, freezes, and commit/PR restrictions | Cooperative local hook; no cross-client guarantee |
| `PostToolUse` (`Bash`, `apply_patch`) | Detect check/review evidence that no longer matches the source/index/HEAD snapshot and warn | Advisory; never creates a passing receipt |
| `PreCompact`, `PostCompact` | Surface bounded current run, tasks and verification requirements | Advisory context |
| `SubagentStart`, `SubagentStop` | Observe host-provided agent IDs and roles and record minimal lifecycle metadata | Observation, **not** authenticated dispatch or review completion |
| `Stop` | Recheck active gate evidence and warn about missing or stale checks/reviews | Advisory, does **not** auto-continue the agent or approve publication |
| `SessionEnd` | Log that a Codex session ended | Does **not** mark the underlying workflow complete |

A separate `adt_lifecycle.py` is deliberately used for these diagnostic events. The original `adt_hook.py` continues to own pre-tool blocking. The previous automatic session-start updater was removed: `dev-team:upgrade` remains an **explicit** action. There are no automatic commits, CI runs, scans, background model launches, PRs or merges.

## Evidence and trust boundary

When an **active** workflow exists, lifecycle observations are saved under `<git-dir>/agentic-dev-team/` in `lifecycle.jsonl` (current segment), `lifecycle.1.jsonl` (previous segment) and `lifecycle.meta.json` (retention counters), with owner-only permissions. Each JSONL segment is bounded to 2 MiB. Older events are evicted on rotation, and `discarded_events`/`legacy_history_unknown` explicitly expose incomplete history. If an event cannot be stored, the handler emits an advisory `systemMessage` instead of silently discarding it. The log contains event type, run, session/turn identifiers, and host-supplied agent identifiers; it never stores prompt text, shell commands, tool responses, subagent messages, tokens or credentials. It does not rewrite the source worktree. No active run means no event log is created.

```bash
python3 -B <PACK>/scripts/adt_lifecycle.py --repo /path/to/repo doctor
python3 -B <PACK>/scripts/adt_lifecycle.py --repo /path/to/repo status --limit 100 --offset 0
# Follow page.next_offset to continue; recent_events and observed agent IDs scan the retained history.
```

The status output reports retained events, pagination, historical agent IDs, retention truncation and unmet native gate requirements. Doctor inspects manifest entries and hook-command bytecode protection; it does not inspect host trust or prove genuine invocation. Hook entrypoints now use `python3 -B` to avoid creating package-local bytecode caches. Previously created caches are not deleted automatically. `hooks_trusted: not_determined` is intentional: a hook script cannot prove its own registration, trust or universal coverage. Inspect actual Codex Desktop hook status or `/hooks` in CLI after a plugin update. For a real test, create a disposable active run, execute a benign `apply_patch`, inspect the observation, and compare the native `gate check` result. A replayed synthetic JSON event is useful for testing the script but does **not** prove the host invoked it.

The event parser is read-only apart from the bounded audit file in Git metadata. It does not parse transcript formats or implement Claude-specific permissions. Host tools and connectors that do not pass through the local hook path remain uncovered. Do not treat an advisory hook as a GitHub/CI/branch-protection gate. CI integration remains explicitly deferred.

### Review accountability

`SubagentStart` and `SubagentStop` record the **ID supplied by Codex's event payload**, not an authenticated proof of role ownership. Only after examining a real subagent's work, file scope and report may an operator call `adt_runtime.py review record --mode independent`. Those recorded review IDs are caller-attested. A stopped subagent never automatically satisfies the correctness or delivery gate.

### Failure semantics

A lifecycle diagnostic error produces a short warning, not a false PASS. PR creation remains blocked by `adt_pr.py create` and `adt_runtime.py gate check` when evidence is missing, stale or tampered with. A trusted local `PreToolUse` hook can additionally deny recognised operations during an active run, but cannot stop a direct external GitHub client or unsupported host tool. Stop and post-tool hooks cannot undo completed commands.

Source: [Codex hooks documentation](https://learn.chatgpt.com/docs/hooks). Supported event names, output JSON, trust flow and event availability are host-version dependent. No live Desktop hook activation was executed during v0.6 package tests.
