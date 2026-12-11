# v0.8.3 recovery capability (2026-11-23)

The exhausted CR-4739 verification run exposed the lack of an explicit same-run budget decision. This release adds a bounded, caller-attested `budget extend` operation, preserving state and evidence while allowing exactly one further cycle. It does not alter the scanner contract, extend a live run automatically, approve an amendment or execute application work. Default caps, risk policy, review independence and evidence invalidation remain enforced. Tests exercise the cap, exact state checks, preservation, replay rejection and fresh amendment approval. See `PACKAGING-VALIDATION.json` for executed results and limits.

# v0.8.2 hotfix (2026-11-22)

CR-4739 implementation amendment rev3 -> rev4 was blocked by the plan-review phase's missing guarded resubmission transition. This release changes only `scripts/adt_flow.py` to permit in-review amendment re-submission when prior implementation amendment exists and its Git snapshot is unchanged, plus test/docs/manifest version. Initial planning rules, frozen evidence checks, downstream receipts and review/approval gates remain mandatory. See `PACKAGING-VALIDATION.json` for exact executed tests and limits. No user repository, Codex Desktop local ledger or live provider is touched.

# v0.8.1 amendment (2026-11-21)

Field-test-driven fixes: exact reviewed file-scope amendments, direct quality gate reviewer, contention waits without stale-lock removal, schema-2 impact assessment, and SHA-bound external PR policy. The underlying v0.8.0 historical testing record below is preserved; v0.8.1 testing results are documented in PACKAGING-VALIDATION.json.

# v0.8.0: adaptive orchestration, review recovery and efficiency

Date: 21 November 2026. Source catalogue pinned to `b60821654a4396b0dc927706d82fde2eebbcb2c4` with 120 mapped workflows and 62 roles intact. Changes are Codex-specific improvements, not upstream code changes.

- `adt_policy.py` deterministic, versioned, evidence-backed Fast/Standard/Assured classifier. Explicit risk flags (including unknown material impact), complexity and source references select plan/review roles; security, UI and parallelism critics are conditional. Policy is computed, not an LLM-generated verdict.
- `adt_flow.py` binds assessment digest and review selection to the submitted plan. Fresh adaptive/amended plan token; no plan-review report reuse, assessment tampering, role downgrades or accepted check substitutions. Existing v0.7.2 runs without assessments retain their prior roles and receipts.
- Bounded `build repair` after verification issues; `plan amend` invalidates prior evidence and requires fresh independent plan challenge plus an explicit operator-approved acceptance. A genuine first reviewer changes verdict can trigger rework without dispatching all other reviewers on a rejected snapshot. Each new build cycle resets current checks while retaining historical attempts.
- Observed subprocess/wall-time counters with explicit model-token and idle-time limitations. Original Claude complexity scaling now has a Codex executable coordinator policy.
- Codex-specific Node bootstrap guidance corrected to prevent a PHP upgrade's incidental `npm` or Node mentions from triggering project scaffolding. Native runner test identities are required for coverage; the underlying scanner gap cannot be declared fully fixed without reproducing its original failing fixture.
- No changes to `adt_delivery.py`, `adt_pr.py`, native hooks, release integration or automatic publication. Source/plan/check/review evidence hardening from v0.7.2 remains mandatory for each profile.

Validation: 11 deterministic policy tests, 26 flow tests in four independent fixture batches, five selected legacy delivery regressions, two selected PR preflights and one native role-catalogue test passed. Two policy-affected flow tests were rerun after the final policy refinement and passed. Full upstream evaluation and actual Codex Desktop v0.8 performance remain unverified. Live Codex Desktop agent activation, runtime performance and actual task reductions have not yet been observed on v0.8.0. Do not compare performance with standard Codex without matched task timings.

---

# Agentic Dev Team v0.7.2: delivery evidence correctness patch

Date: 20 November 2026. Release v0.7.2. Upstream source catalogue remains pinned to `b60821654a4396b0dc927706d82fde2eebbcb2c4`.

The live v0.7.0 Desktop test found four false-PASS scenarios in 13 enforcement checks (nine expected, four failures). The saved v0.7.1 version still carried the vulnerable legacy coordinator. v0.7.2 fixes **both** `adt_delivery.py` and the recommended `adt_flow.py` (separate state stores):

1. Final readiness rechecks approved plan files and both independent plan-review files and contract fingerprints, including after PASS.
2. Every required check has a literal executable argv contract bound before plan review/approval. Failed checks cannot be replaced by weaker commands under the same name. Same-command retries remain allowed.
3. Each completed build/revision generates a fresh review token. Reports must include `ADT-Review-Token: <token>` on its own line, with cycle/snapshot binding; old reviews are not accepted as new reviews. Role verdicts cannot be silently replaced within one cycle.
4. Old `adt_delivery.py` receipt schema 1 and old `adt_flow.py` schema 1 cannot be promoted to PASS. `adt_delivery.py archive-legacy --confirm ARCHIVE-LEGACY` preserves a previous run in Git metadata, then a new run may start.

Verification: 21 focused legacy-coordinator tests passed in disposable Git repositories, including all four reported false-PASS cases and re-run/identity/tampering negatives. The recommended `adt_flow.py` happy path, changed-report revocation, stale-tool test, revision cycle and new check-substitution/plan-tamper/report-reuse cases passed in individual/targeted runs. Its full combined suite timed out, so full suite parity is not claimed. Two selected native PR-publication regressions passed, with no real PR creation. The 120 workflow routes and 62 role definitions were not individually executed. CI integration remains deferred.

Outstanding: live Desktop end-to-end validation on v0.7.2, host-backed named custom agents, native hook trust/activation, 51-item parity audit, and complete upstream evaluation coverage. The independent reviewer IDs and approval remain caller-attested. No source application repository, GitHub PR, CI or branch-protection setting was altered.

---

# Agentic Dev Team Codex port: implementation status

Date: 20 November 2026. Release: 0.7.1. Based on the pinned upstream
`bdfinst/agentic-dev-team` revision `b60821654a4396b0dc927706d82fde2eebbcb2c4`.

The detailed v0.2.1 comparison identified **51 remediation items** (18 P0,
29 P1, four P2). They are a scope baseline, **not** an automatically updated
closed-issue total. The stages below distinguish implemented, user-observed,
and unverified behaviours.

| Workstream | State | What is established / remains |
| --- | --- | --- |
| Catalogue and provenance | Mapped | 120 workflow routes, 62 role instructions. No claim that every route executes in Codex. |
| Read-only PR preflight | Implemented, observed in desktop | v0.3.0 established a real result gate; v0.3.1 bound receipts to commands/tools, supported Composer vendor-dir; v0.3.2 improves PHPStan CI/config and code-style discovery. User-observed Mirror runs returned appropriate non-PASS outcomes. A v0.4 Desktop negative-path check and a separate successful disposable positive-path fixture both demonstrated correct refusal/acceptance without creating a PR. |
| Review-gate correctness | Partially verified | Synthetic failures, absent tools, stale commands and changed reviewers block; user-observed independent reviewers requested changes. Role identity remains caller-attested. |
| PHP/Node tooling | Partially verified | Discovered PHP/Composer/Node check commands run in synthetic projects. Dynamic CI shells, nested monorepos, container-only wrappers and deployment runtimes need explicit review/host setup. |
| Actual PR creation and local hooks | Implemented; synthetic tests only | v0.4.0 has a gated `create` command: requires active PASS, same reviewed/pushed HEAD and target-base SHA, no existing PR; verifies GitHub PR metadata and records it. An additional `create --verify-only` mode checks every pre-publication condition without writing to GitHub. Active-run hook denies direct `gh pr create`. Desktop `create --verify-only` was observed to refuse incomplete Mirror evidence; a disposable-remote fixture demonstrated PASS, HEAD/base drift denial and restore-to-PASS. Actual `gh pr create` against live GitHub and host hook trust remain unverified; manual and connector publication may bypass local hooks. |
| GitHub server enforcement | Outstanding | Provide an opt-in required CI status/check and repository branch protection. Local hooks alone cannot enforce merge policy. |
| Specialist agent registration | Host fallback observed; named activation unverified | v0.5 generates and verifies all 62 namespaced native TOML profiles, with opt-in personal/project registration and no overwrite of user edits. The user installed the two pre-PR profiles, generated the dispatch plan and observed two distinct generic native fallback agents completing correctness/delivery reviews, with reports recorded against one snapshot. Named TOML profile selection and hook-backed identity corroboration remain unverified. |
| Legacy hook automation | Improved, partial | Still 57 source hook registrations: 16 bridged during an active run, four with native replacement semantics, 37 explicit/manual. v0.6 adds cross-cutting PostToolUse, PreCompact/PostCompact, SubagentStart/Stop, Stop and SessionEnd diagnostics, not a wholesale source-hook translation. 57-row matrix documents overlap and gaps. Trust on the user's Codex Desktop is unverified. |
| End-to-end plan → build → review | v0.7.1 implemented; disposable fixtures verified | Preserves the v0.7 legacy coordinator, but recommends `adt_flow.py`: SHA-bound plan design/acceptance reviewers, operator attestation, one writer, required executed checks with source/tool/attempt/log receipts, independent post-write spec/quality reviews and bounded rework. New tests passed individually; live host orchestration and actual agent identity authentication unverified. |
| Other workflow execution | Mostly unverified | 120 route references available; 30 host-specific rewrites especially need paired runtime evaluation. |
| Source regression and evaluations | Partial | Focused preflight/ledger tests available. Most original test/eval corpus is not packaged; full behavioural parity and complete CI matrix remain outstanding. |

## v0.7.1 reconciled engineering coordinator

- During release, a concurrent v0.7.0 plugin update was detected. This v0.7.1 release is based on that saved 0.7.0 and **preserves** its `adt_delivery.py`, tests, and `delivery-pipeline.md` for existing runs. Two separate coordinators must not cross-credit receipts.
- New `adt_flow.py` is the recommended fresh workflow, because it requires declared executed checks (not an arbitrary passing check), hashes attempt/log/source/direct tool identities, keeps plan reviews separate from final reviews, handles in-worktree plan files safely, restricts writes with optional path globs and caps revisions.
- The dispatcher returns role-specific packets for actual native Codex agents but never starts them. Caller-supplied identities and operator approval remain attestations, not authenticated proof.
- The new coordinator's fifteen focused disposable Git cases passed individually (happy path, real test failure, plan/report/source staleness, identity collisions, tool fingerprint changes, review rework, scope limits and blocked publishing commands). Six targeted pre-existing preflight/PR/agent/lifecycle regressions passed. The first combined flow suite timed out; the affected test subsequently passed alone.
- Earlier v0.7.0 `adt_delivery` tests are preserved. No application source, GitHub, branch protection, CI, or automatic local agent configuration is altered.

## v0.6.1 hardening and validation

- Fix audit overflow silent drops: two 2 MiB segments, retention metadata and explicit failed-write advisories. Events older than retention are evicted deliberately, never represented as complete history.
- Fix historical IDs hidden by `[-100:]`: scan all retained events; add `status --limit/--offset` and report when older events were evicted.
- Inspect hook wiring with `adt_lifecycle.py doctor`; trust, host load and authenticity remain unknown without host-side evidence. All hook Python commands use `python3 -B`, avoiding new package bytecode writes.
- Detect intact managed custom agents from older versions via `outdated_managed` and explicitly permit `--upgrade-managed --apply`, with no user-edited profile overwrite.
- Require an observed agent working directory using `adt_agents.py check-worktree`; `plan --require-linked-worktree` prevents dispatch preparation from primary checkouts where isolation was requested. This detects but cannot repair incorrect host cwd selection.
- No live hook activation, named custom-agent selection, live PR publication or GitHub CI integration was performed in this release.

## v0.6 validation and release-image follow-up

- Verification this release: 11 new lifecycle tests and seven selected pre-existing native ledger/preflight/publication regressions passed. The full original test/eval matrix was not run.

- 11 offline lifecycle hook tests passed: inactive-run no-op, stale changes, no fake receipts, bounded context on compaction, subagent observation, Stop warning, safe log storage, invalid payload and hook manifest safety.
- Source-specific lifecycle hooks that depended on Claude transcripts, auto-learning, automatic rollback, cost telemetry or background model calls remain explicit/manual; no silent claim of parity. The v0.6 startup no longer invokes the automatic update helper.
- Mirror historical release-image finding at `2ed00155` was checked against remote branch `9b59bb0f` (20 Nov 2026). The current CI override uses `build: !reset null` for web/builder/migrate/cron and the workflow builds the tagged image before development Composer installation. Hosted CI run 44533515315 for the same commit passed build, with ECR push and deploy skipped. The historical rebuild route looks mitigated. No independent image digest or production-runtime comparison was performed; do not close every image qualification gap.

## Next decisions

1. In Codex Desktop, re-trust the changed v0.6 plugin lifecycle hooks; observe real `PostToolUse`, `SubagentStart/Stop` and `Stop` events in an isolated active workflow. The previously installed custom roles were verified and two fallback agents ran, but named profile loading is still unproven.
2. Run a pinned independent pre-PR review with real observed native thread IDs; verify the correctness and delivery reports remain distinct and that the existing FAIL/INCOMPLETE behaviour is preserved.
3. Validate a representative `plan` and `build` workflow with one bounded writer, isolated changes, then a fresh post-write reviewer wave. Observe and record concurrency/ownership and the final source SHA.
4. Triage the unresolved Mirror source findings separately. The plugin changes do not remediate those application/dependency risks.
5. CI/status-check integration remains explicitly deferred at the user's request. No hard merge gate is claimed. Continue testing the 51-gap register and the remaining lifecycle hooks/120 workflow routes.

## Limitations

The current pack does not deploy, merge or auto-publish. A local preflight
PASS describes only its configured checks and attested reviews. It is not
production acceptance, a security guarantee or approval to merge.

## v0.7.0: Plan → build → review coordination

A new explicit, local delivery state machine in `adt_delivery.py` binds a plan, independent plan critics, an approval note, one writer, post-write checks, two independent post-write reviews, and revision cycles to recorded snapshots. Six initial disposable-Git tests pass. No host agent spawning, automatic human approval, PR publication or CI integration is introduced. End-to-end named native agent execution and broad workflow parity remain unverified.
