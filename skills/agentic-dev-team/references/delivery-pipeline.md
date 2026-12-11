> **Legacy coordinator hardened in v0.7.2.** This separate coordinator uses receipt schema 2 and cannot promote previous v0.7.0/0.7.1 schema-1 runs to PASS. Explicitly archive old state before starting fresh, using `archive-legacy --confirm ARCHIVE-LEGACY`. For new work, use [engineering-flow.md](engineering-flow.md) and `adt_flow.py`, which requires a declared check set, source/tool-bound executable receipts, bounded revisions and separate post-build review evidence. These coordinators have different ledger state and their receipts are not interchangeable.

# Plan -> build -> review evidence pipeline (Codex v0.7.2 legacy coordinator)

The `scripts/adt_delivery.py` coordinator provides **explicit, local, fail-closed hand-offs**. It does not spawn Codex agents, authenticate their IDs, approve plans on behalf of a human, or publish PRs. Continue to use the source `dev-team:plan`, `dev-team:build`, and `dev-team:code-review` workflows for substantive reasoning. The coordinator only records and checks their outcomes.

## State machine

`planning -> plan-review -> approved -> building -> review -> PASS/FAIL/INCOMPLETE`.

- The plan and two actual independent plan-review reports are hashed and revalidated on every final status, including after PASS. Required commands are defined via `define-check` before plan reviewers sign off, included in the approval contract and cannot be switched after a failed check. Roles: `acceptance` and `design`. A `changes` or `incomplete` verdict blocks approval. A real user's approval must precede `approve --note`, which only records a **caller-attested** note.
- A single named owner implements an approved plan. Record the final snapshot with `complete-build` only after the writer has stopped. Do not run independent post-build reviews against the pre-build snapshot.
- Execute at least one actual post-build check via the coordinator's `check` command, and preserve the original check output separately if required. All required checks should be run, not just one convenient test. A command exit failure yields FAIL. A check that modifies the source invalidates the snapshot.
- Two separate native agents (or two distinct native fallback agents with injected specialist instructions) independently review `correctness` and `quality` on the completed snapshot. Only their observed host identities and genuine reports may be recorded. The ledger checks distinct IDs and report hashes, **not host authenticity or semantic correctness**.
- Changes requested by reviewers yield FAIL. Missing reviews/checks or stale source/report evidence yield INCOMPLETE. Revisions generate a new build-specific review token. Each fresh review report must include an exact standalone `ADT-Review-Token: <token>` line and old report hashes cannot be reused. Revisions reset checks and reviews: `revise`, then implement, `complete-build`, rerun checks, redispatch reviewers. Never reuse old receipts.
- `status` reports readiness for this local workflow, **not PR readiness**, product acceptance, CI approval, or security assurance. Use `adt_pr.py check-only` separately when preparing a PR; no automatic promotion of delivery receipts into the PR gate.

## CLI

Resolve `<PACK>` from the installed skill. Start in a clean isolated repo/worktree. Write planning/review evidence **outside the source checkout** so its snapshot does not change during review.

```bash
D="python3 -B <PACK>/scripts/adt_delivery.py --repo <repo>"
$D start --base <base-SHA> --goal 'Implement approved behaviour'
# Author plan with dev-team:plan; dispatch real acceptance and design critics.
$D plan --file /tmp/adt-plan.md
$D define-check --name unit-tests -- python3 -B -m unittest discover -s tests
$D review-plan --role acceptance --agent-id <actual-agent-id-A> --file /tmp/acceptance.md --verdict pass
$D review-plan --role design --agent-id <actual-agent-id-B> --file /tmp/design.md --verdict pass
# After actual human approval, record the approval note:
$D approve --note 'User explicitly approved the plan in this session'
$D begin-build --owner <actual-writer-id>
# Apply the approved plan through dev-team:build in a bounded worktree.
$D complete-build --owner <actual-writer-id>
# The output includes build.review_token; send it to both NEW post-build agents.
# Their reports must include: ADT-Review-Token: <build.review_token>
# Execute safe, inspected, non-publishing tests; avoid commands that mutate the source.
$D check --name unit-tests -- python3 -B -m unittest discover -s tests
# Dispatch two actual fresh post-build reviewers against this exact source snapshot.
$D review-build --role correctness --agent-id <reviewer-id-C> --file /tmp/correctness.md --verdict pass
$D review-build --role quality --agent-id <reviewer-id-D> --file /tmp/quality.md --verdict pass
$D status
```

Existing v0.7.0/0.7.1 schema-1 states are deliberately not accepted. To preserve an old run without importing its receipts, explicitly run `$D archive-legacy --confirm ARCHIVE-LEGACY` and then start a fresh v0.7.2 run. The archive remains in Git metadata.

Do **not** paste the placeholder variables/IDs as literal credentials. `D=` is shell illustration; if the shell cannot expand it, call the full command each time. Do not record `pass` unless the actual report warrants it. Only act on a user-approved plan. CLI subcommands write local workflow state under the worktree's Git metadata directory; no GitHub/CI write is performed.

## Boundaries and limitations

- `check` runs an inspected argv, no shell interpolation, and rejects direct invocation of known publish/deploy tools. Other programs or package scripts may still have side effects. Run checks in disposable environments and inspect commands first. The coordinator detects mutations; it cannot undo them. Keep outputs/logs private and do not pass secrets in command arguments.
- The coordinator captures raw tracked/index/untracked source bytes and HEAD. It does not fingerprint every external executable/dependency, so a PASS is limited to the recorded checks and environment. Use the existing v0.4 PR gate when stronger tool-bound receipts or publication checks are needed.
- Current implementation supports one writer and one plan at a time per worktree. It coordinates but does not enforce isolated filesystem contexts or guarantee native tool dispatch. Stop on absent host independence.
- Plan/review files outside the checkout are hashed but not encrypted. The human approval note is an assertion supplied by the caller, never a cryptographic proof of authorisation.
- Native lifecycle hooks remain optional and unverified on the user's Desktop. Explicit CLI commands work without them.
