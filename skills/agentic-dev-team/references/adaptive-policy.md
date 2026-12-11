# Adaptive orchestration and recovery (v0.8.3)

Use this with `engineering-flow.md` for **new** Codex plan/build/review runs. v0.8 turns the original Claude `/plan` complexity guidance into an executable, source-attested decision policy, without weakening v0.7.2 receipt protections. The classifier does not inspect source independently: Codex must discover facts, cite concrete files/tests/requirements, and have the selected plan critics challenge them. Unknown material facts must be flagged, not guessed away.

## 1. First run bounded discovery, then classify

**v0.8.1 assessments:** prefer schema `2` with mandatory `risk_impact` covering all `RISK_KEYS`. Each signal must be one of `absent`, `present`, `affected`, `consequential` or `unknown`. Source-cite all non-absent values using the `evidence` object. `present` means a capability exists but is not affected by this change, so it does not by itself require Assured/security review. `affected` means code/configuration/behaviour touches the contract; `consequential` means an independently evidenced failure could materially affect the service; `unknown` means the impact is unresolved and escalates to Assured. The classifier enforces the structure but does not verify the truth of the agent-attested source claims. Plan reviewers must challenge omissions and weak "present only" claims. Example:

```json
{
  "schema": 2,
  "complexity": {"slices": 1, "waves": 1, "files": 4, "complex_steps": 0, "parallel_waves": 0},
  "risk_impact": {
    "authentication": "present", "security_sensitive": "absent", "payment": "absent",
    "data_migration": "absent", "persistent_state": "present", "runtime_upgrade": "affected",
    "major_dependency_changes": "absent", "native_processing": "absent",
    "external_contract": "absent", "cross_service": "absent", "hard_rollback": "absent",
    "public_ui": "absent", "unknown_material": "absent"
  },
  "evidence": {
    "authentication": "src/app/Auth.php: present but outside the planned change",
    "persistent_state": "src/app/Redis.php: unchanged, no representation changes proposed",
    "runtime_upgrade": "docker/web/Dockerfile: changing PHP 8.3 to 8.5"
  }
}
```

Schema `1` below is **retained for in-progress v0.8.0 runs**, with unchanged classification. Do not reinterpret its booleans when resuming such a run.

Place the assessment JSON **outside the worktree** (for example, in the Git metadata directory). Do not create scaffolding or edit application code during discovery. Every boolean must be explicit; `true` signals need a concise path/line, issue or observed-test reference in `evidence`. Uncertain material scope should set `unknown_material: true`, which elevates assurance. All signals and complexity fields are mandatory so omissions fail rather than silently default to low risk.

```json
{
  "schema": 1,
  "complexity": {
    "slices": 6, "waves": 6, "files": 111,
    "complex_steps": 4, "parallel_waves": 0
  },
  "risks": {
    "authentication": false, "security_sensitive": false, "payment": false,
    "data_migration": false, "persistent_state": true,
    "runtime_upgrade": true, "major_dependency_changes": true,
    "native_processing": true, "external_contract": false,
    "cross_service": false, "hard_rollback": true,
    "public_ui": false, "unknown_material": false
  },
  "evidence": {
    "persistent_state": "session/cache representation and rollback fixtures in Storage plan",
    "runtime_upgrade": "composer.json, docker/web/Dockerfile: PHP 8.1 -> 8.5",
    "major_dependency_changes": "lock and PSR/serializer/DBAL API compatibility candidates",
    "native_processing": "Imagick/PDF extension ABI and delegate-policy tests",
    "hard_rollback": "approved old/new/rollback requirements and cache integration tests"
  }
}
```

```sh
python3 -B <PACK>/scripts/adt_policy.py /path/to/assessment.json
```

The output includes the deterministic policy version, profile, risk signals, selected plan/code reviewer roles and digest. **The model judges the source facts; code decides the policy.** There is no independent authentication that an assessment correctly describes the repository. Reviewers must examine its claims and flag missing risks. `status` detects later assessment modification.

### Policy rules

- **fast**: <=1 slice/wave, <=2 affected files, no complex step, no true material risk/UI change and no parallel wave. Plan: acceptance reviewer. Post-build: independent quality reviewer. At least one real approved check remains required.
- **standard**: other bounded work without a declared high-risk trigger, including a simple, isolated runtime bump with no material state/dependency risk. Plan: acceptance + design. Post-build: spec + quality.
- **assured**: any material risk (auth, security, payments, migration, persistent state, major dependency or native-processing changes, external contracts, cross-service, difficult rollback, unknown material impact). Plan: acceptance + design, with strategic on material architectural/release decisions, a security reviewer for auth/security/payments, UX only for public UI, parallelization only for *actual parallel waves*. Post-build: spec, quality, correctness and security when relevant.

A runtime version change alone is **standard**, not automatically assured; a coordinated major dependency graph, native-processing compatibility, persistent state, rollback or other high-risk trigger escalates it. Size influences planning depth, while material risk decides assurance. The chosen policy is *locked to the plan* and checked again before PASS. Role counts depend on observed relevance, not always five planning critics. **An amendment cannot remove required reviewers or downgrade assurance.** Each review must come from a real distinct native agent/thread and cover the current source, plan, command contracts, and plan revision token. The coordinator never spawns agents.

## 2. Start and submit a policy-bound run

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo <clean-feature-worktree> start \
  --goal 'Bounded upgrade' --base <base-sha> --expected-head <head-sha> \
  --check tests --check static --allow 'src/**' --allow 'tests/**'
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> plan submit \
  --file /path/to/plan.md --assessment /path/to/assessment.json
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> check bind tests -- <inspected-full-test-command>
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> check bind static -- <inspected-analyser-command>
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> dispatch --stage plan
```

These are illustrative commands; bind **all** declared checks to actual inspected commands before either first reviewer records a verdict. The plan packet contains the exact `ADT-Plan-Token: <token>` line that every adaptive (or amended) plan report must contain. An old plan report, altered plan or stale assessment cannot count as a fresh approval. Review all selected roles, then seek real human approval and call `plan accept --approval-note ...`. Never interpret automation/no TTY as permission to approve.

`plan submit` without `--assessment` retains the old v0.7.2 two-plan/two-code review requirements for **legacy compatibility**, not an automatic low-risk determination. New work should always supply the discovery assessment. Existing v0.7.2 schema-2 receipts remain usable as historical records; do not retrospectively label them adaptive or import them into a new run.

## 3. Bounded repair and approved amendments

**v0.8.2 open amendment correction:** When an existing implementation amendment has already transitioned into `plan-review` and needs its proposed plan/command contract revised before acceptance, invoke `plan amend` again. It is permitted only if the amendments history is nonempty and the frozen source HEAD/index/file snapshot remains identical. Initial planning still uses `plan submit` and cannot use this edge. The existing amendment checks verify base, branch, exact file scope, risk non-downgrade and revision cap. The coordinator rotates the plan review token and invalidates previous checks, reviews, seal and operator approval. Rebind any changed check before review and obtain **new native reviews** and explicit human approval; prior external reviews and stale native tokens are not promotable. This does not amend the repository or automatically run a check.

A failed or incomplete check never converts to PASS. If code needs correction after `build finish`, use:

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> build repair \
  --agent-id <actual-current-writer-id> --reason 'Reproduced failed compatibility check'
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> build start --agent-id <actual-writer-id>
# Owner repairs code in approved scope, finishes, reruns ALL source-bound checks and gets fresh independent code reviews.
```

A current, independent spec/quality `changes` verdict can request a new cycle via `review decide` without wasting time on further reviews of an already rejected snapshot. An invalid/stale report cannot trigger that transition. Repair and review-driven rework both respect the existing bounded revision cap and archive old evidence without crediting it to the next pass.

If the **plan** must change during implementation, do not edit its accepted content and hope checks still pass. Explicitly reopen it:

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> plan amend \
  --file /path/to/amended-plan.md --assessment /path/to/fresh-assessment.json \
  --reason 'Observed compatibility blocker needs new acceptance decision'
```

To explicitly extend the source allowlist for a known single-file correction, append `--allow src/path/OneFile.php` (repeat for each exact file). Wildcards, traversal, broad directory grants and symlink escapes are rejected. The new file list is displayed in the amendment history. Approval is still **per amended plan and scope**, not automatically inherited. This invalidates prior plan approval, checks and implementation reviews. Any added required check names use `--check NAME` as the *complete replacement check-name set*, and changed/new commands must be rebound **before** reviewers. It grants only exact explicitly named file additions under new review and approval; no general file-scope or publication authority. Re-dispatch the current selected plan reviewers (new token), obtain genuine human approval, then begin a new bounded writer cycle, followed by all current checks and fresh post-write reviews. Broader wildcard scope changes need a separately approved run. At an exhausted revision cap, stop and obtain an explicit recovery decision; the narrowly scoped same-run option below is available only in `verifying`. Do not bypass the coordinator or start a replacement run without authorisation.

### Explicit one-cycle budget extension (v0.8.3)

The default `max_revisions=2` permits the initial build plus two further cycles. A completed third cycle therefore reaches the cap. A budget extension is a separate operator decision, not an automatic retry or approval of a changed plan. Prepare a concrete recovery proposal before requesting it.

First inspect `status` and the repository branch. Use the exact active run ID, source snapshot, base, cycle and budget from the observed state. After explicit user authorisation, a capped run at cycle 3 can receive one further cycle:

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo <worktree> --run <active-run-id> budget extend \
  --expected-max-revisions 2 --expected-cycle 3 \
  --expected-snapshot <current-source-sha256> \
  --expected-base <recorded-base-sha> --expected-branch <recorded-branch> \
  --max-revisions 3 \
  --reason 'Concrete recovery proposal requires one additional cycle' \
  --approval-note 'Operator explicitly authorised this one-cycle budget increase'
```

The current run must be active, unpublished, in `verifying`, and exactly at its exhausted cap, with a completed build and an unchanged finished HEAD/index/source snapshot. No current verification command may be running. All supplied expected values must match. The only permitted increase is `+1`, with a final maximum of five. Missing/blank approval, stale or repeated requests, source/base/branch drift, decreases and larger increases are rejected without changing the ledger.

Success changes the budget and appends an audit record of the old/new values, run, snapshot, reason and approval note. The existing phase, cycle, writer, plan, approval, check contracts, receipts, reviews, seal and history remain unchanged. `status.budget_extension_count` exposes the number of recorded extensions; older runs without the optional audit field remain compatible. The approval note is caller-attested and does not authenticate a human identity.

The increase makes a subsequent supported amendment or repair possible; it does not perform either. If the plan or a check contract changes, use `plan amend`, bind the reviewed commands, obtain all selected fresh native planning reviews and explicit approval, then start the next build. Normal evidence invalidation still applies. Existing approvals and results cannot be credited to a changed contract. Cycle 4 consumes this extra allowance; further recovery is capped again. Installation of v0.8.3 alone never extends a run or authorises application work.

## 4. Efficiency measures and limits

`status.efficiency_observations` reports wall time including human idle, retained check attempts and subprocess time, review counts and amendments. It deliberately **does not** infer model invocation time, tokens, cost or overall Codex productivity. Check attempts overwritten within a cycle and ledger events evicted under retention may be missing from summary counters; use full host session records for a complete comparison. Baseline against ordinary Codex on comparable work before claiming savings.

## 5. Stack-specific safeguards

- Never initialise a new JS project just because a PHP upgrade plan mentions Node/npm. The Codex-specific `dev-team:build` bootstrap rule requires a genuine approved new JS/TS project deliverable.
- A file-level test scanner is only a hint. Use the **native runner's discovered test identifiers and outcomes**, compare with the frozen prior suite, and explain missing, deselected or skipped tests. A scanner that misses custom paths/names cannot prove test coverage.
- Keep release-only cloud acceptance separate from local implementation when the approved scope explicitly does so. An unexecuted AWS/integration/SAST check remains outstanding, never a local or release PASS.
- Preserve exact check argv, hashes, source snapshots, independent agent roles, final review tokens, and no-push/no-deploy boundaries for every profile.

## 6. Direct quality gate and concurrency (v0.8.1)

The normal upstream `dev-team:quality-reviewer` is a **review orchestrator** and can request more agents. That is not the selected reviewer for `adt_flow.py`. The engineering-flow `quality` packet now points to the dedicated `dev-team:quality-gate-review` role file, which reads and reports directly, does not spawn delegates and does not modify source. If the host has not opted into the new native profile, dispatch a real generic native subagent with the exact role file injected, and report the actual identity. Review role aliases remain unchanged in accepted historical receipts.

Ledger writes retry short-lived contention for up to two seconds with a stable exclusive-lock record; they do **not** delete or steal an apparently stale lock. Concurrent check execution is possible when the underlying commands and fixtures are safe, but no conclusion about host concurrency or overall speed follows from this retry alone.
