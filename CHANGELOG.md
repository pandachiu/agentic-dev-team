# Changelog

Release history for the Codex port of Agentic Dev Team. See [README](README.md) for current usage and [PORT-PROGRESS.md](PORT-PROGRESS.md) for detailed historical engineering and validation records. Historical validation claims describe their respective releases, not every later checkout.

## Unreleased

- Clarified maintenance and support ownership of the independent Codex adaptation while preserving the original MIT copyright notices and upstream provenance.
- Reorganised the README into a practical quick-start and reference guide; moved release history here and refreshed the documentation checksums. No runtime or manifest version changes.

## 0.8.3

Adds an explicitly authorised `budget extend` command for an active run that has exhausted its revision allowance in `verifying`. It permits exactly one additional cycle, up to the existing maximum of five, after checking the expected run, budget, cycle, finished source, base and branch and rejecting running checks. It records the decision while preserving the run and its evidence. Normal plan amendments still require fresh bindings, selected reviews and approval. Installing this version does not extend a run or resume application work. See the command and requirements in `skills/agentic-dev-team/references/adaptive-policy.md` and the executed validation record in `PACKAGING-VALIDATION.json`.

## 0.8.2

Minimal coordinator hotfix for a blocked approved implementation amendment: permit guarded `plan-review` -> `plan-review` re-amendment when implementation already exists and the frozen source snapshot is unchanged. Preserve base/branch/scope/revision caps, invalidate stale evidence, require fresh native plan reviews and human approval. No application repository, existing local ledger, PR or deployment is modified. Includes synthetic and disposable-Git CLI regression tests. The v0.8.1 adaptive policy, scoped file amendments, independent review, native PR gate, security assessment and test-improvement workflows remain unchanged.

## 0.8.1

Focused on field-tested efficiency and reliability defects from the Opia Storage and Organisation PHP upgrades: exact-file in-place plan amendments with fresh human approval/reviews (no replacement run), a direct independent quality gate role instead of the upstream quality-reviewer orchestrator, bounded ledger-lock waits, schema-2 impact-based classification distinguishing existing from affected contracts, and approved external immutable PR policies for opaque Docker/Python check wrappers. External files may be SHA-bound through `bound_inputs` and checks still execute via the native pre-PR gate. Existing v0.8.0 schema-1 assessments and default preflight discovery fingerprints are preserved. New tests cover each failure mode and receipt revalidation. No change to application repositories or automatic publication. See `skills/agentic-dev-team/references/adaptive-policy.md` and `references/workflows/dev-team/pr.md`.

## 0.8.0

Adds a deterministic adaptive orchestration policy (`adt_policy.py`) to the existing evidence-bound Codex coordinator. Codex supplies source-cited discovery facts; the versioned policy selects a Fast, Standard or Assured profile, reviewer roles and risk-specific challenges. The policy decision and discovery file are hashed, challenged and revalidated at readiness. Plan reviews on new adaptive/amended runs require a fresh plan token. `adt_flow.py` now supports an explicit bounded `build repair` transition after a failed check and `plan amend` for reviewed, separately approved scope amendments; all old checks/reviews become historical rather than reusable PASS. Review-driven changes can enter rework after the first current valid changes verdict. `status` reports observed check/wall durations with honest attribution limits. The original Claude complexity scaling is preserved and made executable; unnecessary UX/parallelization reviewers are not selected for unrelated risk. The false-positive PHP/Node bootstrap heuristic is disabled for Codex. **v0.7.2 receipt schema compatibility is retained**, with fixed legacy reviewer requirements for runs that supplied no assessment. No automatic host-agent activation, cloud validation, PR publication or deployment is added. See `skills/agentic-dev-team/references/adaptive-policy.md`.

## 0.7.2

Both `adt_flow.py` and the legacy `adt_delivery.py` now revalidate approved plan/reviewer evidence after PASS, bind exact check commands before plan approval, and require fresh revision-specific review reports. The recommended `adt_flow.py` coordinator additionally provides mandatory check-set receipts bound to source and directly invoked tools, scoped single-writer revisions, plan design/acceptance reviews and new post-write spec/quality reviews. Legacy delivery state is isolated and upgraded to receipt schema 2. Previous schema-1 evidence is not trusted; its state may be explicitly archived before starting a new run. See `skills/agentic-dev-team/references/engineering-flow.md`. CI integration remains deferred.

## 0.7.1

- During release, a concurrent v0.7.0 plugin update was detected. This v0.7.1 release is based on that saved 0.7.0 and **preserves** its `adt_delivery.py`, tests, and `delivery-pipeline.md` for existing runs. Two separate coordinators must not cross-credit receipts.
- New `adt_flow.py` is the recommended fresh workflow, because it requires declared executed checks (not an arbitrary passing check), hashes attempt/log/source/direct tool identities, keeps plan reviews separate from final reviews, handles in-worktree plan files safely, restricts writes with optional path globs and caps revisions.
- The dispatcher returns role-specific packets for actual native Codex agents but never starts them. Caller-supplied identities and operator approval remain attestations, not authenticated proof.
- The new coordinator's fifteen focused disposable Git cases passed individually (happy path, real test failure, plan/report/source staleness, identity collisions, tool fingerprint changes, review rework, scope limits and blocked publishing commands). Six targeted pre-existing preflight/PR/agent/lifecycle regressions passed. The first combined flow suite timed out; the affected test subsequently passed alone.
- Earlier v0.7.0 `adt_delivery` tests are preserved. No application source, GitHub, branch protection, CI, or automatic local agent configuration is altered.

## 0.7.0

A new explicit, local delivery state machine in `adt_delivery.py` binds a plan, independent plan critics, an approval note, one writer, post-write checks, two independent post-write reviews, and revision cycles to recorded snapshots. Six initial disposable-Git tests pass. No host agent spawning, automatic human approval, PR publication or CI integration is introduced. End-to-end named native agent execution and broad workflow parity remain unverified.

## 0.6.1

Hardens the native lifecycle handlers without claiming automatic hook activation. `adt_lifecycle.py doctor` reports plugin-declared hooks versus observed hook-shaped payloads, with Codex trust/host activation explicitly unverified. Audit segments rotate at 2 MiB with counters for discarded history; a failed audit write generates a warning. `status --limit/--offset` paginates all retained events and retains older agent IDs beyond the previous 100-row window. Hook Python commands use `-B`. The native agent CLI identifies outdated v0.5 managed profiles and offers explicit `--upgrade-managed` preview/apply, never overwriting user edits. Dispatch can require a linked worktree, and `check-worktree` validates the executing agent's reported cwd and HEAD. It cannot authenticate subagent identity or change the host's cwd for it. No CI integration.

## 0.6.0

- Verification this release: 11 new lifecycle tests and seven selected pre-existing native ledger/preflight/publication regressions passed. The full original test/eval matrix was not run.

- 11 offline lifecycle hook tests passed: inactive-run no-op, stale changes, no fake receipts, bounded context on compaction, subagent observation, Stop warning, safe log storage, invalid payload and hook manifest safety.
- Source-specific lifecycle hooks that depended on Claude transcripts, auto-learning, automatic rollback, cost telemetry or background model calls remain explicit/manual; no silent claim of parity. The v0.6 startup no longer invokes the automatic update helper.

## 0.5.0

Adds opt-in native Codex custom-agent registration and a
scope-bound dispatch planner for the existing 62 specialist roles. It generates
valid, namespaced TOML profiles, previews changes by default, detects conflicts,
protects operator edits and allows controlled upgrades only of intact managed
files. Planning separates implementation and independent review waves. The
actual Codex host must spawn and return native agent identities; exported files
and plans alone do not establish execution or independence. The v0.4 PR gate
remains in place and CI integration remains deferred.

## 0.4.0

Adds an explicitly authorised PR creation path that consumes the
v0.3.2 native preflight gate. The new `adt_pr.py create` command refuses missing
or failed checks/reviews, stale files or tool receipts, unpushed candidates,
moved PR target heads and duplicate PRs. It binds operations to the configured
GitHub remote repository, verifies the created PR and records the result. No
auto-push, auto-merge or deployment. No GitHub Actions/CI or branch-protection
integration is included in this release.

## 0.3.2

PHPStan check discovery now resolves full CLI arguments from
reviewed Composer scripts, uniquely extractable literal CI commands, or local
PHPStan configuration and Composer autoload paths. It preserves available CI
memory/config/autoload options and rejects pathless analysis. CI-only coding
standard wrappers, conflicting commands, shell expressions and absent tools
remain INCOMPLETE until an approved executable check is configured. A
required independent review requesting changes produces FAIL even if another
required check cannot execute. Existing v0.3.1 gate evidence does not validate
the new discovery; create a fresh run for the target commit.

## 0.3.1

Composer fallback tools respect `config.vendor-dir`
(including `src/vendor`); native and coordinator gates reject substituted
commands, stale ignored executable/script files and missing per-attempt tool
receipts; optional failures are explicitly reported; check logs use owner-only
permissions. The package's checks are not a full deployment environment or
supply-chain attestation. Existing v0.3.0 preflight runs must be restarted.

## 0.3.0

Introduced the executable read-only pre-PR check-only gate on top of the v0.2.1 single-plugin package. The gate executes discovered PHP/Composer and Node checks against an explicit base and pinned candidate, records results, and requires two independent reviewer attestations before PASS. The existing 120 workflow routes and 62 specialist roles were retained.

## 0.2.1

Single-plugin Codex package baseline. See [port progress](PORT-PROGRESS.md) for the original comparison, scope and outstanding parity work.
