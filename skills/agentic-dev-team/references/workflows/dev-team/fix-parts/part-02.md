# dev-team:fix, procedure part 2


### Step 6: Delegate to dev-team:pr for review and merge

Once Step 5 has closed the record and committed the closure, invoke `dev-team:pr`
with no `--skip-review` flag. Do not pass `--skip-review` — that flag is
what would skip the human-requested code review; the human explicitly asked
for "code review of the fix and then raise a pull request." `dev-team:pr`'s own
quality gate already runs `dev-team:code-review --since <merge-base> --json` as a
sanctioned, non-interactive caller, correctly scoped to this branch's diff
against its base branch. `dev-team:fix` does not dispatch `dev-team:code-review` itself —
matching the Orchestrator constraints above; that scoped, sanctioned call is
`dev-team:pr`'s own internal step, not a second dispatch from `dev-team:fix`. `dev-team:pr`'s own
default of enabling auto-merge once checks pass is left unchanged; `dev-team:fix`
exposes no flag to override it.

`dev-team:fix` delegates entirely to `dev-team:pr`'s own gate and failure handling — it does
not intercept, retry, or reimplement any of `dev-team:pr`'s steps. `dev-team:pr` can end
this invocation several distinct ways — distinguish each explicitly, never
collapse them into one generic "stop": three stop cases below ((i)-(iii))
leave no PR open, a fourth (iv) opens a PR despite an overridden failure,
and the clean run described after them opens a PR outright.

**(i) Pre-flight stop.** `dev-team:pr` stops at its own pre-flight check: the
current branch is `main`/`master`, there are no commits ahead of the base
branch, or — only when a plan file happens to be present under `plans/` —
its plan-completion gate (`progress_guardian.py --pre-pr`) reporting
incomplete steps, or that same invocation's `check_verify_log`, which Step
5's verify-log entry above satisfies when it runs — not a surprise stop
for `dev-team:fix`. That gate also refuses without a current `met`
acceptance examination for the plan, unless the plan declares
`**Examination**: not-applicable`; the remedy is `dev-team:build <plan>` (Step
7.6 examines the plan). A dirty working tree does not itself stop `dev-team:pr`
here: per `dev-team:pr`'s own contract, it asks whether to commit or stash — an
interactive prompt, not a hard block. Report that pre-flight outcome
verbatim in Step 7's report. Do not report a PR URL.

**(ii) Quality-gate stop.** `dev-team:pr` stops at its own quality gate — tests,
type check, or lint failing — before code review even runs. Report that
quality-gate outcome verbatim in Step 7's report. Do not report a PR URL.

**(iii) Code-review `overall: fail`, declined.** `dev-team:pr`'s code review
returns `overall: fail`; per `dev-team:pr`'s own contract, `dev-team:pr` shows the remaining
findings and asks the human whether to proceed anyway or stop and fix. In
this case, the human declines to proceed, at `dev-team:pr`'s prompt — mirroring how
(iv) already correctly attributes the override to "the human." Report that
outcome verbatim in Step 7's report. Do not report a PR URL.

**(iv) Code-review `overall: fail`, overridden.** `dev-team:pr`'s code review
returns `overall: fail`, and the human tells `dev-team:pr` to proceed anyway. Report
the PR URL **and** state that code review had unresolved findings which
were overridden.

**Clean run.** When `dev-team:pr` completes without hitting any of the above —
tests/typecheck/lint pass and code review returns `overall: pass` or
`overall: warn` (or `status: skipped` for a documentation-only diff) —
report the PR URL with no override caveat.

**Known residual gap, not fixed here.** `dev-team:pr`'s `--json` call to
`dev-team:code-review` cannot currently distinguish a clean pass from a
round-cap/iteration-limit escalation whose remaining issues are all
warning-severity — both compute `overall: "warn"` and `dev-team:pr` proceeds either
way. This is a pre-existing gap in `../code-review/output-format.md`'s
`overall` computation that `dev-team:pr`'s call inherits (filed as issue #1880),
inherited through delegation — not introduced by `dev-team:fix` and not fixed by
this skill.

### Step 7: Final report

**Early stop (before Step 6).** If the run stopped at any earlier gate —
Step 1's checks (including the bug-description-or-`--triage-record` guard),
Step 2's stops, Step 3's non-reproduction stop or branch check, or one of
Step 4's four per-cycle stops (the does-not-fail-at-all stop and the
wrong-reason-failure stop in 4(a), the fix-unsuccessful stop in 4(b), or the
regression stop in 4(c)) — report only: the gate that stopped the run, its
specific reason, whatever verification output was produced up to that
point, and the state left behind — which cycles were committed, that a
Step 4(a)-onward stop leaves an uncommitted test and/or fix on disk for the
stopped cycle in place (per Constraint 2), and that the record was not
modified — record closure is Step 5, which is unreached on an earlier stop.
Omit the `dev-team:pr` bullet on this path.

**Full run (reached Step 6).** Report:

- the triage-record path obtained in Step 1
- a root-cause summary restating the record's diagnosis — when
  `confidence: unconfirmed`, explicitly name the fix as addressing an
  unconfirmed contributing factor, not a confirmed root cause, matching the
  caveat Step 5 carried into `## Resolution`
- the tests added, one per cycle from Step 4
- full verification output — the Step 3 reproduction output, and each
  cycle's verification output from Step 4: RED/GREEN/regression-check for a
  normally-executed cycle, or RED output plus the regression-check output
  (no GREEN step) for a cycle recorded as subsumed
- for any cycle recorded as subsumed (Step 4(a)), name it and state which
  earlier cycle's fix satisfied it
- `dev-team:pr`'s own outcome, per Step 6's four cases: pre-flight stop,
  quality-gate stop, declined `overall: fail`, or overridden `overall:
  fail` — each stated verbatim, with no PR URL except the overridden case
  (PR URL plus the overridden-findings caveat) and the clean-run case (PR
  URL, no caveat)
