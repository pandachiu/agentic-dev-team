# dev-team:build, procedure part 2


### 7. Final test quality score (branch)

Produce a Farley Score for the tests written on this branch — the last quality signal before `dev-team:pr`.

1. Resolve the branch base: `git merge-base HEAD origin/HEAD` (fall back to `origin/main`, then `main`, `master`, `develop`).
   **Degenerate-base check (issue #916).** The fallback chain assumes at least one candidate ref sits meaningfully behind HEAD. That's false in a single-branch/no-remote repo — there's no `origin` at all (the `merge-base` call fails outright) or every commit landed directly on the fallback branch itself (e.g. `master`), so `git merge-base HEAD master` resolves to HEAD. Treat **base == HEAD, or every candidate ref unresolvable,** as a resolution failure, not a valid base — silently continuing to sub-step 2 diffs HEAD against itself and reports a false "no tests written":
   - **Fall back to the plan's recorded plan-start commit** — the same anchor a `Rollback point: plan-start` slice already resolved against (issue #865): `python3 ${ADT_COMPONENT_ROOT}/scripts/build_rollback_point.py get-by-symbolic --path .codex/memory/build-rollback.json --symbolic plan-start --repo <worktree> --ancestor-of HEAD`. `.codex/memory/build-rollback.json` is a flat store never cleared between plans sharing a worktree, so `--repo`/`--ancestor-of` matter: they reject a stale `plan-start` entry left behind by an unrelated earlier build (its SHA won't be an ancestor of this branch's HEAD) rather than trusting the first match blindly. If a qualifying entry is found, use its `sha` as `<base>` for sub-step 2 — this is the "found" case below.
   - **If no qualifying plan-start rollback point was found** (exit 1: no slice in this build declared `Rollback point: plan-start`, or the only recorded entry failed the ancestry check as stale), do not proceed to sub-step 2 as if nothing were wrong. Print an explicit warning — `Branch-base resolution degraded: origin/HEAD, origin/main, main, master, develop all resolved to HEAD or failed, and no plan-start rollback point is recorded — the Farley Score step below cannot distinguish "no tests written" from a resolution failure.` — then continue to sub-step 2 with the degraded (== HEAD) base anyway, so sub-step 3 knows to treat an empty diff as inconclusive rather than clean. This is the "not found" case sub-step 3 branches on below — distinct from the "found" case immediately above, where the plan-start SHA is a trustworthy base and an empty diff against it is genuine evidence of no tests written.
2. List the branch's changed test files: `git diff --name-only <base>...HEAD`, keeping only test files (indicators in `knowledge/test-file-indicators.md` — `*.test.*` / `*.spec.*` / `__tests__/`, xUnit/JUnit attributes, `.feature` files).
3. If no test files changed on the branch, print one line — `No tests written on this branch — skipping Farley Score.` — and continue to Step 7.6. **Exception:** when sub-step 1's degenerate-base check hit the "not found" case (no qualifying plan-start rollback point, base left at HEAD), print that sub-step's degraded-resolution warning instead of this clean line — an empty diff off an unresolved HEAD-equals-base is a resolution failure, not evidence of a clean branch. The "found" case (a validated plan-start SHA used as base) is a real base, so a genuine empty diff against it prints the ordinary clean line above. Either way, continue to Step 7.6.
4. Otherwise invoke the `farley-score` skill scoped to those files. Present the suite-level Farley Score, rating, and distribution as the final pre-PR signal. This is **informational** — a low score does not block `dev-team:pr`, but surface it so the user can decide whether to revise before opening the PR.

### 7.6. Acceptance examination

This step runs on every dev-team:build invocation, including a re-run of a fully checked plan. A source-blind examiner runs the plan's commands and reads only their output. The SubagentStop recorder hook writes the record; you never relay a verdict. The prompt template and status tables are in [`references/acceptance-examination.md`](../../../../assets/plugins/dev-team/skills/build/references/acceptance-examination.md). In this step, `acceptance_examination.py status` means the subcommand, not the plan's **Status** line.

1. Run `python3 "${ADT_COMPONENT_ROOT}/scripts/acceptance_examination.py" status --plan <plan>` first.
   - Exit 0, met record: skip dispatch, run `render`, and continue to Step 7.5. The record certifies committed state only. A later commit makes it stale.
   - Exit 0, the plan declares `**Examination**: not-applicable`: `status` prints an info line. Skip dispatch, do not run `render` (there is no record), and continue to Step 7.5. The evidence bundle lists the exemption.
   - Exit 1, message starts `Acceptance examination cannot be verified` or `Acceptance examination cannot run` (branch base unresolvable, or no commits ahead of the base): print the message and stop. Do not dispatch. There is nothing to examine.
   - Exit 1 for any other reason: dispatch once (steps 2 to 5).
   - Exit 2 (usage error, or the plan is not in a git repository): print stderr and stop. No dispatch, no `render`.
2. Check the tree is clean: no tracked changes and no non-ignored untracked files outside the plan file (`git status --porcelain --untracked-files=all -- ':(top,exclude)<plan>'`). The examiner reads the working tree, so an untracked file counts as dirty. Pass `--untracked-files=all` so a `status.showUntrackedFiles=no` setting cannot hide one. `dev-team:build` edits the plan itself, so the plan is exempt. If the tree is dirty, stop with a message that lists the dirty paths and tells the user to commit first.
3. **Dispatch-capability gate (re-confirm here — issue #1461).** Before dispatching `acceptance-examiner` below, re-verify the native agent dispatch tool is present. If it is not, STOP per the Orchestrator constraints above — do not examine the criteria inline; report the missing capability and halt.
4. Run `python3 "${ADT_COMPONENT_ROOT}/scripts/acceptance_examination.py" inputs --plan <plan>`. If it exits non-zero (for example the plan has no `## Acceptance Criteria` section), print its stderr and stop. Do not dispatch. Otherwise print `Examining N criteria with run commands only; this can take several minutes.` (N is the criteria count). Record `DISPATCHED_AT=$(date -u +%Y-%m-%dT%H:%M:%SZ)`. Dispatch `acceptance-examiner` by the selected role prompt with the template from the reference. Dispatch exactly once when status exits 1, never when status exits 0, at most once per invocation. The step never retries after a dispatch.
5. Run `python3 "${ADT_COMPONENT_ROOT}/scripts/acceptance_examination.py" status --wait 15 --after $DISPATCHED_AT --plan <plan>`. A record older than the dispatch counts as absent. The rule: render only when status reports a readable record for this plan. If `render` exits non-zero, print its stderr and stop.
   - Exit 0: `render`, then continue to Step 7.5.
   - Exit 1 with a readable record: `render`, print the status message, and stop.
   - Exit 1, record unreadable or for another plan: do not run `render`, print the status message, and stop.
   - Exit 1, no record (absent): recognised by the message prefix `Acceptance examination missing`. Print this and stop: No examination record was written after the examiner stopped. Likely causes: the SubagentStop recorder is not installed (reinstall the plugin), or the dispatch prompt lacked the marker line (see .codex/metrics/boundary-events.jsonl, rule missing-plan-marker). Fix the cause, then run: dev-team:build <plan>.
   - Exit 2 (usage error, or the plan is not in a git repository): print stderr and stop. No `render`.

**Hard stop.** On every stop above, the plan's **Status** line is not modified and Step 8 is not reached. Each bullet below is a stop. The `acceptance_examination.py status` message names the case.

- `not-met`: a criterion failed its run command; fix the delivered behavior, commit, then run `dev-team:build <plan>`; do not proceed to /pr.
- `indeterminate`: the examiner could not observe a criterion, or its result was incomplete or malformed; the `acceptance_examination.py status` message names which. Unobservable: make the criterion observable in the plan. Incomplete result: run `dev-team:build <plan>` again without changing the plan. Do not proceed to /pr.
- `tainted`: the examiner ran a command it must not (pattern detection, possibly a false positive); name a run command per criterion, then run `dev-team:build <plan>`; do not proceed to /pr.
- `missing` (status absent): no record exists for this plan; fix the cause in the absent-after-dispatch text above (the recorder is not installed, or the marker line is missing), then run `dev-team:build <plan>`; do not proceed to /pr.

The `**Examination**: not-applicable` header and any criterion edit belong to the human plan author at the plan gate. `dev-team:build` and `dev-team:fix` never add, remove, or reword them to clear a stop.

### 7.5. Assemble the evidence bundle

Before the completion report, assemble a structured evidence bundle per
`${ADT_COMPONENT_ROOT}/knowledge/evidence-bundle.md` — **no new checks, no
re-execution**; it renders data this run already produced:

- **Checks run**: the Step 5 full-suite command + result, the Step 6
  `dev-team:code-review` status, the Step 7 Farley Score command/output (or its
  skip line when no tests changed), and the Step 7.6 acceptance
  examination: the `acceptance_examination.py status` command with its
  pass or refusal line, and the record's overall verdict from
  `acceptance_examination.py show --plan <plan>` (the `overall` field,
  not `status`). Step 7.6 already ran `status`; render its outcome, do
  not run it again. A plan that declares `**Examination**: not-applicable`
  has no record; report the exemption instead.
- **Scope notes**: review agents dispatched vs. skipped across the build's
  checkpoints (sub-steps 4/6), and any gate reported "not applicable."
- **Untested regions**: read `baseline-coverage.json` / `coverage-history.json`
  if present (from `dev-team:coverage-baseline` / `dev-team:coverage-delta`); otherwise state
  "not measured — no coverage tool detected."
- **Residual risks**: derived-first from this run's `.codex/metrics/review-value.jsonl`
  entries with `outcome: "escalated"`, any non-interactive gate-bypass audit
  lines printed in Steps 2–3, and any `failed-then-fixed` runtime-verification
  entries in `.codex/metrics/verify-log.jsonl`, and a plan that declares
  `**Examination**: not-applicable` (the plan was not examined). "None identified" only when all of those are empty.

Follow the degradation rule: every one of the four section headers appears in
the completion report even when a section has nothing to show — it states why.

### 8. Update plan status

Use the Edit tool to change `**Status**: in-progress` to `**Status**: implemented` in the plan file. Briefly confirm completion, report the branch Farley Score, include the Step 7.5 evidence bundle in the completion report, and direct the user to `dev-team:pr`.

### 9. Learning loop

Invoke the [Feedback & Learning](../feedback-learning.md) skill at task completion to capture any correction turns from this session. If the user used correction language during the build (e.g. "no, actually", "revert", "that's wrong", "stop doing X"), record the pattern so it can become an instruction rule. If no corrections occurred, this step is a no-op — invoke and it will report nothing to capture.

## Escalation

A failure is a debugging task first, not a hand-back. Before escalating any test, review, or bash/command failure, run a [Systematic Debugging](../systematic-debugging.md) pass — reproduce, find the root cause, state it in one sentence — and escalate **with that diagnosis**, never just an attempt count.

Stop and ask the user when:

- A test still fails *after systematic debugging has identified the root cause* and the fix needs a decision you can't make (e.g. it requires changing the spec or the architecture)
- The plan requires architectural decisions not covered by the plan
- A review checkpoint fails after 2 correction iterations *and* the root cause is understood but unresolvable within scope
- You discover the plan is incomplete or contradictory
- **A step's required behavior cannot be tested in isolation** — the plan has an architectural gap (e.g. the step's contract depends on scaffolding no earlier step produced)
- **A step's dependency was not produced by a prior step that was supposed to produce it** (most likely in a same-wave or cross-wave parallel build, `a distinct Git worktree with an explicitly verified base SHA`) — stop and escalate rather than stubbing or guessing the missing interface inline, which would silently expand the step's scope beyond what it was dispatched to do
- The `verify_guard.py` hook blocks a verify command (`[BLOCK]` on a test/lint/build re-run) — this is the deterministic signal that the same command has run repeatedly with no intervening code change, i.e. a stuck loop rather than a progressing per-behavior cycle. Run the Systematic Debugging pass above instead of retrying the command again, and escalate with the diagnosis if it's still unresolvable in scope.
- **The step-4 repair loop hits a failure-signature dead-end** (issue #864): two consecutive repair iterations produce the same normalized failure signature (failing test IDs + error class, volatile output stripped). This is a hard stop, not another explicit preapproval: commit the current working tree as a checkpoint on the working branch — never `main` — with a conventional message explicitly marked as a dead-end checkpoint (e.g. `chore(build): dead-end checkpoint — step <N>, <M> tests still failing`), then escalate stating (a) **improved** — tests that went failing → passing since repair start, (b) **remaining** — the current failing signature, (c) the **checkpoint commit ref**. If 3 or more distinct fix attempts have failed, the escalation must also cite [Systematic Debugging](../systematic-debugging.md)'s "3+ failed fix attempts → question the architecture" rule. Leave plan status unchanged and never proceed to `dev-team:pr` over this escalation.

**Non-interactive runs: an escalation is a hard stop, not another explicit preapproval.**
The approval gates in Steps 2–3 auto-proceed because they bypass a judgment call the
human delegated by going non-interactive; an escalation exists because the agent hit
something it cannot safely decide — that authority was never delegated. When any
condition above fires and no user can answer (`--yes`, `explicit scoped user approval`, or
considered) to `.codex/memory/build-escalation-<plan-slug>.md`, leave the plan status
unchanged, report the halt as the build result, and stop. Never resolve an escalation
by picking an interpretation and continuing, and never proceed to `dev-team:pr` over an
unresolved escalation.

## Integration

- `dev-team:specs` produces the intent, architecture, and acceptance-criteria artifacts that inform the plan
- `dev-team:plan` decomposes the feature into slices, authors each slice's Gherkin, and produces the plan this command executes
- Sub-step 4.9 exercises each runtime-surface slice end-to-end, using the project's own test/verification tooling scoped to the diff, before it may be marked done (issue #727) — this is a pattern to follow, not a named `/verify` command
- `dev-team:code-review` runs the full review suite after implementation
- `farley-score` scores the branch's tests (Farley Score) as the final pre-PR quality signal
- `${ADT_COMPONENT_ROOT}/knowledge/evidence-bundle.md` defines the structured evidence bundle assembled in Step 7.5 and surfaced in the Step 8 completion report
- `dev-team:pr` creates the pull request after a successful build, assembling its own evidence bundle independently (no handoff file)
- `dev-team:continue` can resume a partially completed build across sessions
- `python3 ${ADT_COMPONENT_ROOT}/scripts/progress_guardian.py --plan <plan-file>` validates step completion and commit discipline at each step boundary; `--pre-pr` also fails closed when runtime-surface changes have no matching `.codex/metrics/verify-log.jsonl` entry (issue #727), and warns (never fails) on out-of-scope edits against declared slice `Files` (issue #865)
- `${ADT_COMPONENT_ROOT}/scripts/build_slice_scope.py`, `${ADT_COMPONENT_ROOT}/scripts/build_rollback_point.py`, and `${ADT_COMPONENT_ROOT}/scripts/run_invariants.py` implement the plan-as-contract fields (issue #865): opt-in freeze scope, rollback-point resolution/recording, and the slice invariants gate, respectively
