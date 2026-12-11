# dev-team:gherkin-derive, procedure part 2


## Step 5b — Adversarial Gherkin Quality Review

Whenever this run wrote or merged at least one `.feature` file in Step 5,
dispatch the adversarial review before Step 6's report — no operator opt-in
required. **Skip entirely** in `none` mode (no `.feature` files exist) or on a
run that wrote/merged zero `.feature` content.

Follow `knowledge/gherkin-quality-review-dispatch.md` for the shared dispatch,
aggregation, failure-handling, and zero-findings mechanics — this step states
only what's specific to `dev-team:gherkin-derive`: each of the two
`gherkin-quality-critic` instances receives, for every surface reviewed, that
surface's `.feature` file content plus its Step 3 `# Source:` header (the
route, OpenAPI path, test file, or signature it was derived from), so the
agent can check scenarios against the actual cited source. The resulting
`agreed`/`single-source` buckets feed Step 6's two new report sections below.

## Step 6 — Report

Print the mode, the count of surfaces by discovery source (OpenAPI / route /
test / signature / message-queue / scheduled-cron / websocket-graphql), the
specification-vs-characterization split, and the paths written. In `none`
mode, print only the one-line recommendation.

**Print Step 5b's two Gherkin quality sections — "Agreed Gherkin quality
findings" and "Single-source (unconfirmed) Gherkin quality findings":**
whenever Step 5b ran (skip this pair of sections entirely when it was skipped
— `none` mode or zero `.feature` writes), follow
`knowledge/gherkin-quality-review-dispatch.md`'s Report section format for the
exact per-finding line format, the zero-findings sentence, and the
failure-handling wording.

Neither section is folded into the characterization, possibly-stale,
title-mismatch, or skipped-duplicate callouts below — this is semantic
gap/balance judgment from an independent reviewer, not a structural-presence
check.

**Call out characterization scenarios separately — never fold them into the
same summary line as specification scenarios.** Print a distinct line: "N
scenarios captured from existing tests — confirm these are intended behavior,
not bugs, before treating them as spec," listing which had no cross-check
signal. This is what the operator uses to affirmatively accept each
characterization scenario at the human gate (`dev-team:test-improve` Phase 3's
review, before Phase 4 proceeds) before it is treated as accepted
living documentation rather than an unverified hypothesis.

**Call out possibly-stale retained scenarios separately (issue #1420) — never
fold them into the general summary,** mirroring the characterization
call-out above. Print a distinct "possibly stale existing scenario" section
listing every `check-stale` finding as `<file>:<line> — asserts <X>, code now
does <Y> — verify whether the code regressed or the requirement changed
before editing either the scenario or the code`. This is the same
action-oriented framing the characterization call-out already uses, not a
bare data dump — it tells the operator what decision to make, not just that
one exists.

**Call out `check-stale` title mismatches too, distinctly from staleness
findings (issue #1420).** `check-stale --json`'s `unmatched_titles` array
lists every `--observed` title that isn't an exact key among the retained
scenarios — this is a different problem from a stale assertion: it means the
title-extraction step and the retained scenario's exact text have diverged,
not that the code's behavior changed. Report each as "title mismatch: `<X>`
not found among retained scenarios in `<feature-title>` — check for a typo or
drift between the observed title and the scenario it should describe",
separate from the "possibly stale" section above. The operator action
differs (fix title extraction vs. verify a behavior change), so folding the
two together would obscure which one applies.

**Call out `merge`'s skipped duplicate scenarios too (issue #1420).**
`merge --json`'s `skipped_duplicate_titles` lists every candidate scenario
that was *not* written — either it matched a title already in the file (the
scenario is present either way, low stakes), or it collided with another
candidate authored in the same run (the dropped one is not written anywhere
and never will be, unless re-authored). Report each as "skipped duplicate:
`<title>` — a scenario with this exact title already exists in
`<feature-title>`, or two authored candidates shared it; confirm the
retained one actually covers the intended behavior before treating the
surface as covered." Do not fold this into the surface-count summary — a
dropped candidate is exactly the kind of silent gap this report exists to
surface.

**Call out `gherkin_stub_merge.py`'s skipped duplicate steps too, mirroring
the scenario-merge callout above (issue #1421).** `merge --json`'s
`skipped_duplicate_patterns` lists every candidate step that was *not*
written — either it matched a pattern already bound in the file (the step
is present either way, low stakes), or it collided with another candidate
authored in the same run (the dropped one is not written anywhere and never
will be, unless re-authored). Report each as "skipped duplicate step:
`<pattern>` — a binding with this exact pattern already exists in `<path>`,
or two derived candidates shared it; confirm the retained binding actually
covers the intended step before treating the surface as covered." Do not
fold this into the surface-count summary — a dropped candidate is exactly
the kind of silent gap this report exists to surface, the same reasoning
that already applies to `skipped_duplicate_titles` above.

**Call out step-definition merge structural errors, distinctly from the
scenario-merge callouts above (issue #1421).** When Step 4's
`gherkin_stub_merge.py merge` invocation exits 2, report it using this exact
template, naming the concrete problem, file, and sentinel: `"Could not merge
step-definition stubs into <path>: <language> structure not recognized
(<sentinel>). No changes were made — fix the file's syntax and re-run, or
report the file:line if the structure looks valid."` for the two
step-definition-specific structural sentinels the `stub_extractors` package
returns (`unbalanced-braces` — the existing file's braces/parens don't
lexically balance; `dangling-annotation` — a step marker has no attached,
boundable body). The other four sentinels `gherkin_stub_merge.py` can return
are **not** step-definition syntax problems and need their own remediation,
reusing Step 4's own per-cause text rather than the template above:
`unsafe-path` — "fix how the surface name was derived into a path; do not
retry with the same value" (a bug in how this skill composed the path, not
in the operator's file); `malformed-candidates` — "re-author the candidates
text for that surface and retry" (this skill's own scratch file, not the
operator's step-definition file); `unreadable-candidates` — "re-check how
this skill wrote that scratch file for the surface before retrying" (this
skill's own scratch file was missing or couldn't be read, not the
operator's step-definition file); `unsupported-extension` — "fix how this
skill derived `--ext` from the surface's language before retrying" (a bug
in how this skill chose the extension, not in the operator's file). This is
a distinct failure mode from the scenario-merge callouts above: no scenario
was skipped or retained here, the step-definition file was never written at
all.

**`bdd-runner` mode — state completion plainly, as the report's headline
(issues #1391, #1420).** Choosing `bdd-runner` mode is a decision to end up
with fully executing, Gherkin-bound tests, not just scaffolded placeholders —
but this skill's own Step 4 only ever *generates* pending stubs; it never
fills them in (that happens later, in `dev-team:test-improve` Phase 5 or whatever
follow-up work the operator does after a standalone run). Run the gate:

```
python3 "${ADT_COMPONENT_ROOT}/scripts/gherkin_stub_gate.py" --dir <step-definitions-dir>
```

- **Pending stubs remain → print one consolidated statement as the FIRST
  line of this mode's report**, replacing (not sitting alongside) the
  previous secondary aside about binding status: `This run is not done — N
  step definition(s) pending, listing each file:line the gate names. Run
  dev-team:build against the derived scenarios to fill them in.` This applies identically
  regardless of caller (standalone or a `dev-team:test-improve` Phase 3 sub-step) —
  it is one shared code path, not a standalone-specific branch. **No other
  part of this report** (the surface-count summary, the characterization
  call-out, the possibly-stale-scenario section, the failure-path gate
  section) may use unqualified "complete"/"done"/"success" language for this
  run when this statement applies — the not-done headline governs the whole
  report's tone, not just its own line.
  - **Proactive hand-off (standalone invocations only).** After printing the
    statement, ask the operator whether to continue into `dev-team:build` now,
    rather than only printing the recommendation and moving on. When
    gherkin-derive runs as a `dev-team:test-improve` Phase 3 sub-step, **do not ask**
    — Phase 3's own human gate, Phase 4's triage, and Phase 5's fill-in loop
    already own that decision (see below).
  - **Non-interactive fallback.** When no interactive response is possible
    (headless/CI invocation), print the statement and the `dev-team:build`
    recommendation in full and never ask the question — it is best-effort
    and never blocks the run.
  - **Never fills in an already-pending stub itself.** Reporting this state
    never modifies a step-definition file or clears an existing pending
    marker — that is distinct from, and never blocks, Step 4's normal job of
    scaffolding *new* pending stubs for newly-discovered scenarios, which
    legitimately changes the pending-stub count on an ordinary re-run.
- **Zero pending stubs → print `bdd-runner binding complete — 0 pending step
  definitions`**, with no recommendation and no continue-into-`dev-team:build`
  question.
- **The gate exits 2 when it did not run** (no step-definition files were
  found under `--dir` — most often a mistyped or mis-probed directory, not
  an empty-but-legitimate `0 pending`). Never report this as `bdd-runner
  binding complete`; print "gate did not run — no step-definition files
  found under `<dir>`, re-check the step-definitions directory" instead.
- Skip entirely in `none` and `xunit-with-annotations` modes (no step
  definitions are generated in either).

**Consistency with `dev-team:test-improve` Phase 5's own gate.** Phase 3's headline
statement and Phase 5's later hard block (`../test-improve/SKILL.md`'s Phase 5
section) describe the *same* pending-stub state at two different
checkpoints, not two different requirements — both name `dev-team:build`
(Phase 5's own per-Story build loop) as the remediation, so an operator never
receives two conflicting instructions for the same fact.

**Every mode that writes `.feature` files — report the failure-path
coverage gate (issue #1420).** Unlike the pending-stub gate above, which is
`bdd-runner`-only, this one is **not `bdd-runner`-only** — `xunit-with-annotations`
mode is in scope here too, since the coverage gap this checks for exists
whenever `.feature` files exist, independent of whether `bdd-runner` mode
wired a runner:

```
python3 "${ADT_COMPONENT_ROOT}/scripts/gherkin_failure_path_gate.py" --dir <feature-files-dir>
```

Print the gate's result as its own report section, never folded into the
general summary: `N Feature block(s) missing a failure-path scenario`,
listing each `file:line — <feature title>` the gate names, or `OK: all
Feature block(s) have a failure-path scenario` when it exits 0. **A third
outcome exists — exit 2 means the gate did not run** (no `.feature` files
were found under the scanned directory, most often a mistyped or
mis-probed `--dir`); report this as "gate did not run — no `.feature`
files found under `<dir>`, re-check the feature-files directory," never as
an `OK`/all-clear (a scan of zero files finding zero problems is not the
same as zero problems). Skip entirely in `none` mode (no `.feature` files
are written).

**Every mode that writes `.feature` files — report the cross-feature
duplicate-title gate (issue #1526).** Same scope as the failure-path gate
immediately above — not `bdd-runner`-only, since the collision this checks
for exists whenever `.feature` files exist:

```
python3 "${ADT_COMPONENT_ROOT}/scripts/gherkin_cross_feature_duplicate_titles_gate.py" --dir <feature-files-dir>
```

Print the gate's result as its own report section, never folded into the
general summary: `OK: no scenario title is duplicated across distinct
Feature blocks` when it exits 0, or `N scenario title(s) duplicated across
distinct Feature blocks` when it exits 1, listing each finding as `"<title>"
appears in <feature-title-A> (<file>:<line>) and <feature-title-B>
(<file>:<line>) — confirm these are genuinely the same behavior, or rename
one to be surface-specific`. **A third outcome exists — exit 2 means the
gate did not run** (no `.feature` files were found under the scanned
directory, most often a mistyped or mis-probed `--dir`); report this as
"gate did not run — no `.feature` files found under `<dir>`, re-check the
feature-files directory," never as an `OK`/all-clear. Skip entirely in
`none` mode (no `.feature` files are written).

**Every mode — report the analysis-coverage gate (issue #1450).** Unlike
the two gates above, this one runs even in `none` mode: the surface
inventory (and its `## Analysis Coverage` section) is written regardless of
binding mode, since the mandatory in-depth analysis (Step 2) happens before
mode-specific output does:

```
python3 "${ADT_COMPONENT_ROOT}/scripts/gherkin_analysis_coverage_gate.py" --file <inventory-path>
```

Print the gate's result as its own report section: `OK: all 8 analysis
categories recorded` when it exits 0, or `N analysis categor(y/ies) missing
from the coverage record`, listing each missing category, when it exits 1.
**A third outcome exists — exit 2 means the gate did not run** (no
`## Analysis Coverage` section was found in the inventory, or the inventory
file itself is missing); report this as "gate did not run — no Analysis
Coverage section found in `<path>`, re-check the surface inventory," never
as an `OK`/all-clear.

## Key differences from `dev-team:gherkin-public`

- Does **not** require any prior assessment file — derives the surface itself
  from code.
- Does **not** create tracker Stories — the calling orchestrator (e.g.
  `dev-team:test-improve` Phase 4) owns triage.
- Usable standalone or as `dev-team:test-improve` Phase 3.
- `dev-team:gherkin-public` remains a separate public-boundary Gherkin authoring
  worker.

## Notes

- Characterization scenarios capture *what the code does now* — never treat an
  existing test as ground truth on its own. They are hypotheses about intended
  behavior, not confirmed specs: cross-check them against any other signal
  (docstrings, comments, adjacent OpenAPI/route info, status-code conventions),
  record "none found" when no cross-check exists, and call them out separately
  in the Step 6 report so the operator must affirmatively accept each one
  before it becomes living documentation.
- Where a UI flow cannot be inferred from code alone, emit a stub `.feature` with
  the header and a `# TODO: hand-author scenarios here` block — surface the gap
  rather than invent steps.
