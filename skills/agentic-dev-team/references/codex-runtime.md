# Codex execution contract

## Source and host responsibilities

The pack retains workflows, knowledge and deterministic helpers from a pinned source. Current user instructions, repository guidance and host permissions remain authoritative. Tool examples in source-derived references must be interpreted through this contract.

One gateway exposes all 120 source workflows without loading their bodies into initial context. Every workflow has a namespaced catalogue id. Specialists are role instructions, with optional native TOML export.

## Tools and subagents

| Source operation | Native execution |
|---|---|
| Read, Glob, Grep | File tools or bounded shell reads, preferring rg |
| Write, Edit | Native editing, normally apply_patch |
| Bash | Actual shell tool with safe argument handling |
| Task/Agent persona | Real native subagent with the selected role |
| Parallel tasks | Host concurrency limit plus disjoint ownership/dependencies |
| TaskCreate/Update/List | Native task tracking plus durable ledger where needed |
| Skill(name, arguments) | Resolve and follow the catalogue workflow |
| AskUserQuestion | Ask only for a material unresolved decision |
| Browser/Playwright | Available browser integration or installed project tools |
| Provider transcripts | Observed native events or identified supplied logs |

Never map Claude aliases to arbitrary OpenAI models. In-session agents inherit the host context; headless processes use configured Codex settings. When delegation is unavailable, do useful sequential work and label it single-agent. If independence is required, the gate remains unmet. Never invent reviewers or scans.

Parallel implementers need separate worktrees or disjoint files. Shared interfaces need an owner and reconciliation. Inspect returned changes and checks before completing a task.

## Native agent registration and delegation (v0.5.0)

The installed pack includes `scripts/adt_agents.py`: `register` (preview by default, `--apply` to opt in), `verify` (structural/managed-file check), and `plan` (scope-bound native dispatch packet). Read [native-agents.md](native-agents.md) before invoking custom roles. There are 62 namespaced Codex TOML roles; they are not automatically installed by selecting the plugin. The host must actually spawn and wait for subagents. The planner makes **no model calls** and cannot authenticate supplied agent IDs. When a named custom agent cannot be selected, distinct generic native agents may use loaded role instructions, with the fallback disclosed. Missing host delegation leaves independent review requirements unmet. Parallel reviewers are read-only; write workstreams require disjoint ownership or isolated worktrees, and a final post-write review.

## Plans, builds and review

Preserve intent/acceptance criteria, vertical slices, scaled critics, dependency waves, implementation/testing/refactoring, spec compliance, quality review, acceptance examination and final verification.

The pinned source's actual default build loop is IMPLEMENT, TEST, REFACTOR. Use RED, GREEN, REFACTOR when the dedicated TDD workflow or project requires it. Claim a failing test only if it ran. Plan-wave and Gherkin helpers support, rather than replace, behavioural judgement.

Freeze passing test contracts before refactoring. If correcting a specification requires a test change, make that decision explicit and repeat verification.

Source no-TTY autoapproval becomes actual session authorisation. Concrete implementation requests can already authorise planning/building, so avoid repeated permission requests for necessary reversible work.

Review and code-review inspect/report by default. Requested fixes enable the bounded fix/recheck loop. Publication, auto-merge and release remain supported but require the user's actual intent and current evidence.

## Pre-PR parity and local quality evidence

The canonical `dev-team:pr` route is `references/workflows/dev-team/pr.md`, backed by executable `scripts/adt_pr.py`. Use `--check-only` to create and exercise an evidence run, then record distinct actual independent reviews before resuming. A first INCOMPLETE result while reviews are pending is expected. There is no implicit automatic fix, PR creation or auto-merge. Publication must be separately authorised. For approved PR creation, use `adt_pr.py create --target-base <branch> --expected-head <sha> --title <title> --body-file <path>`: it independently requires current PASS evidence and verifies remote/created PR identity. Direct `gh pr create` is denied by the hook when an ADT run is active, but hooks are cooperative and require local trust. No CI integration is included in v0.4.0, so hard merge enforcement is not claimed.

## Headless execution

~~~bash
python3 <PACK>/scripts/agent_runner.py run --repo <repo> --prompt-file <task.txt> --output-format json
python3 <PACK>/scripts/agent_runner.py run --repo <repo> --agent dev-team:architect --prompt "Assess this design" --sandbox read-only
python3 <PACK>/scripts/agent_runner.py run --repo <repo> --resume <actual-thread-id> --prompt "Continue from the checkpoint"
~~~

Options include native --model, --timeout, --output-schema and external --log-dir. The schema is passed to Codex; this helper checks JSON parseability, not full JSON Schema compliance.

The internal adt-agent bridge accepts -p/--print, prompt argument or stdin, --agent, --model, --resume, --timeout, --sandbox and --output-format. It launches Codex. Unknown flags fail. It never copies credentials, changes HOME/CODEX_HOME, disables trust or adds permission bypasses.

Text output is the actual final response. JSON reports actual session, status, observed usage, exit code and logs. Missing output, failed turns, timeout and non-zero exits cannot pass. Currency cost remains unknown without verified pricing; tokens are not dollars. Stream JSON contains actual native events.

## State and evidence

Native ledger state lives under the worktree's Git metadata. Retained helpers use documented project artefacts under .codex/. Do not silently migrate existing user data.

Headless logs use <git-directory>/agentic-dev-team/headless/<run-id>/. Observation records have type adt.record.v1, actual ids when known, explicit role, event, timestamp, cwd and original native data. Unknown identities/usage remain unknown.

Transcript summaries are diagnostics. Gate evidence comes from executed checks and explicit review records. Record actual agent ids and artefacts with scope/limits. Reviews are attestations, not tamper-proof security approvals.

## Hooks

For v0.6 advisory lifecycle events and local trust limitations, consult [lifecycle-hooks.md](lifecycle-hooks.md). PostToolUse and Stop never substitute for verification command receipts, and SubagentStop never authenticates a reviewer. Session-start update polling is not automatic.


Native command hooks need supported local Codex installation and accepted trust. Saved skills do not install hooks. Cloud orchestration cannot run these local command hooks.

The adapter reads canonical shell and multi-file patch payloads. Check every modified, deleted and renamed path. Guards apply to an active pack run. Gates check the current snapshot, required executed checks and required reviews.

Run explicit checks when hooks are unavailable. Connectors and arbitrary external programs can be outside hook coverage. Advisory indexing, reminders and learning remain available as explicit workflows. Do not start unrequested model calls or change global configuration from session-start events.

## Authoring and prerequisites

Portable plugins use root plugin.json, skills/ and optional extensions.com.openai. Local catalogues use .agents/plugins/marketplace.json with paths relative to the marketplace root. Native agent TOMLs require name, description and developer_instructions. Export-agents creates files but does not register plugins or alter configuration.

The audit CLI checks basic structure. Runtime correctness, security and public-directory acceptance are separate checks. The pack does not silently install scanners, runtimes or connectors. Doctor reports availability; each workflow identifies actual prerequisites.

Retained test helpers support their documented JS/TS, Python, Java and .NET paths. Upgrade guidance adds PHP/Node. Unsupported stacks are not tested. Missing scanners cannot yield clean security scores. Active probes need an authorised target and scope; package validation uses offline fixtures.
