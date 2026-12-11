# dev-team:harness-audit, procedure part 2


**Gate recidivism** — how often the review-corroboration gate blocked
because a fix invalidated the prior round's corroboration. This needs no new
stream; `boundary-events.jsonl` already records it. A session with repeated
blocks is the operator-visible symptom of the same churn.

#1886 moved this gate from `git commit` (`hook == "pre_commit_review"`) to
`gh pr create` (`hook == "pre_pr_review"`) — query BOTH hook names so a
session that spans the migration (or a fork still running the older cached
plugin version) is not silently undercounted:

```bash
log=".codex/metrics/boundary-events.jsonl"
[ -f "$log" ] && jq -rs '
  map(select((.hook == "pre_commit_review" or .hook == "pre_pr_review") and (.matched_rule | startswith("dispatch-evidence-"))))
  | group_by(.session_id)
  | map({session: (.[0].session_id // "unknown"), blocks: length, rules: (map(.matched_rule) | unique)})
  | sort_by(-.blocks)' \
  "$log"
```

Report all three together. State the sample size next to each number —
small-N honesty, consistent with Step 5. These metrics exist to tell whether
#1623's churn-reduction slices worked; a ratio computed from three rounds is
not evidence either way, and should be reported as such.

Flag **drop candidates**: any checkpoint+agents combination (from the
fix-applying rows only) with `fix_rate == 0` across **N ≥ 5** logged runs is a
drop candidate — it consistently adds overhead without catching defects.

Flag **high-value checkpoints**: `fix_rate ≥ 50%` — these are earning their cost and should be retained.

**Drop-candidate recommendations** (P2-S3):
For each drop candidate emit a recommendation in this form:
> `<checkpoint>/<agents>` fixed 0/<N> runs (fix rate 0%) — candidate to drop. To act: remove this checkpoint type from the relevant `dev-team:build` step-complexity tier or exclude these agents from the checkpoint's dispatch list. Do not auto-edit skills; present for human decision.

**Cite ablation evidence when available (#868).** `review-value.jsonl` alone is
observational — a zero fix-rate agent might have been shielded by another
agent, dispatched against the wrong changesets, or never given a defect to
catch. Before finalizing each per-agent drop-candidate recommendation, check
for causal evidence:

```bash
for agent in <each single-agent drop candidate>; do
  python3 "$ADT_COMPONENT_ROOT/scripts/eval_ablation.py" --find-latest "$agent" \
    --jsonl metrics/eval-ablation.jsonl
done
```

- **Record found** — cite it in the recommendation instead of (or alongside)
  the fix-rate line: `<agent> — ablation run <recorded_at> (model
  <model>): delta {issues_caught: <n>, test_commands_passed: <n>, tokens:
  <n>}, verdict "<verdict>". <If verdict is "baseline failed —
  inconclusive": state the evidence is unusable and the fix-rate signal
  above is the only basis for this recommendation.>`
- **No record found** — state the evidence is correlational-only and name
  the exact command that would upgrade it: `No ablation evidence for
  <agent> — this recommendation is based on correlational usage data only.
  Run \`dev-team:agent-eval --ablation <agent>\` to get a controlled baseline-vs-
  ablated delta before acting.`

This applies only to drop candidates that resolve to a **single** review
agent (multi-agent checkpoint combinations have no single-agent ablation
record to cite — note that explicitly rather than guessing which member
agent a record might apply to).

Do not modify any skill or agent file. The report is the only artifact.

### 4b. Harness-sourced rows — a separate, labelled population (#2051)

`evals/code-review-benchmark/` (#821) is a **replay harness**, not a live
session — it dispatches `dev-team:code-review --json` against real Defects4J/BugsJS
defects and recorded diffs, entirely outside any `dev-team:build`/`dev-team:code-review`
session an operator ran. Its runner (`runner.emit_review_value_rows()`)
writes rows in the same `review-value.jsonl` shape as the live writers
above, but with `source: "harness"` — a value distinct from
`build-checkpoint` / `build-backstop` / `code-review`, and written to the
harness's **own** results directory (`evals/code-review-benchmark/results/
review-value.jsonl` by default, `--results-dir` elsewhere), never
`.codex/metrics/`. Both are structural, not just a labelling convention:
even a caller that pointed this step at the wrong file could not
accidentally pool harness rows into the live population, because they
don't live in the same file.

**Read the harness stream separately, and never merge it into Step 3/4's
live-population computations above.** It answers a different question —
per-lens yield replayed against a fixed, real-defect corpus — not "how did
this operator's own sessions go":

```bash
harness_log="evals/code-review-benchmark/results/review-value.jsonl"
[ -f "$harness_log" ] && jq -s '
  map(select(.source == "harness"))
  | group_by(.agents_run | sort | join(","))
  | map({
      lens:          (.[0].agents_run | sort | join(", ")),
      dispatches:    length,
      no_op:         (map(select(.issues_found == 0)) | length),
      found_issues:  (map(select(.issues_found > 0)) | length),
      issues_found:  (map(.issues_found) | add // 0)
    })' \
  "$harness_log"
```

Report this as its own labelled table (`### Harness-Sourced Rows
(source: "harness")`), separate from Step 4's live tables, and state the
corpus it came from (Defects4J / BugsJS / recorded-diff, per the row's
`dataset` field) and the row count. Absent = no harness sweep has run yet;
report that plainly rather than treating a missing file as zero evidence
either way.

### 4c. Agent-vs-tool redundancy criterion (#1983 Part 2)

A seam distinct from Step 4's fix-rate/finding-rate analysis: those measure
agents against *usage*, but nothing before this caught "this lens's
findings are a subset of what an already-running deterministic tool
reported for the same rounds" — the gap the #1974 pre-pass spike
identified. `skills/harness-audit/scripts/redundancy_criterion.py`
implements this as a real, computable comparison (not prose): for one
lens's findings in a round, `is_round_redundant()` checks whether every
`{file, line}` finding it applied is within a line-tolerance of some
finding the deterministic static-analysis pre-pass
(`skills/static-analysis-integration/SKILL.md`, including the
`lizard`/`jscpd` metric adapters — #1974) already reported for the same
file that round. `classify_lens_redundancy()` aggregates that verdict
across a lens's rounds into `redundant-candidate` / `not-redundant` /
`insufficient-data` (same `N >= 5` small-N-honesty floor as Step 4's own
drop-candidate rule), excluding no-op rounds (a lens that found nothing
proves nothing about redundancy either way).

**Data sources, named precisely — read this before running it.**
`review-value.jsonl` rows alone cannot drive this criterion: the schema is
explicit that rows carry "counts and outcomes only, never code or file
content" (`knowledge/telemetry-schema.md`), so there is no `file`/`line` on
a row to compare. This criterion instead needs, for the SAME round:

1. **A lens's applied findings** (`{file, line}` pairs) — `dev-team:code-review
   --json`'s aggregated payload, `agents[].issues[]`
   (`skills/code-review/output-format.md`). Available today from a saved
   raw `--json` dispatch artifact — e.g. the code-review-benchmark
   harness's `results/raw/*.txt` (§4b above; the harness's own dispatches
   are real `dev-team:code-review --json` rounds), or an operator's own saved
   `--json` capture.
2. **The deterministic pre-pass envelope for that same round** — the
   unified finding envelope `static-analysis-integration`'s Step 6 returns
   (`findings[]`, each `{file, line, rule_id, metadata: {source}}` —
   `knowledge/security-primitives-contract.md`).

Neither is persisted as a committed metrics stream today, so running this
step means collecting a handful of real rounds' raw `dev-team:code-review --json`
output plus their pre-pass envelope by hand (or from the harness's `raw/`
directory), building the `[{"applied_findings": [...], "pretool_findings":
[...]}, ...]` shape `classify_lens_redundancy()` expects, and running:

```bash
python3 "${ADT_COMPONENT_ROOT}/skills/harness-audit/scripts/redundancy_criterion.py" \
  --rounds <path-to-rounds.json>
```

Report a **Agent-vs-Tool Redundancy** section: one row per lens with its
verdict, `rounds_with_findings`, and `rounds_fully_subsumed`. A
`redundant-candidate` verdict is evidence for a human tier-down/removal
decision, never an automatic one — same "report only, human acts" rule as
every other section in this skill.

### 5. Lesson Validation — validated-outcome weighting (#866)

Close the loop on `dev-team:feedback-learning` lessons: does an adopted lesson
measurably help, or should it become a rollback candidate? This step is
**report-only**, consistent with the orchestrator constraints above — it
never edits an agent, skill, or AGENTS.md file, and a `harmful` verdict is
always a *proposal*, never an automatic rollback.

Reads `metrics/config-changelog.jsonl` (written by `dev-team:feedback-learning`,
schema in [feedback-learning](../feedback-learning.md) → Audit Trail)
and `metrics/session-digest.jsonl` (this command's existing Step 1 input).
Both are metrics-only — no prompt or code content, consistent with the
session-review privacy boundary.

Run the deterministic helper (pure stdlib, zero model tokens for the
computation):

```bash
changelog=".codex/metrics/config-changelog.jsonl"; [ -f "$changelog" ] || changelog="metrics/config-changelog.jsonl"
python3 "${ADT_COMPONENT_ROOT}/skills/harness-audit/scripts/lesson_validate.py" \
  --changelog "$changelog" \
  --digest metrics/session-digest.jsonl \
  --apply -o memory/lesson-validation.json
```

- **`--apply`** appends new `type: "validation"` entries to
  `metrics/config-changelog.jsonl` for every newly-judged lesson — this is an
  **append-only** write (new lines only); it never rewrites or deletes an
  existing line. Verify this yourself if in doubt: a byte-for-byte diff of the
  file before and after the run must show only appended lines.
- Every **adopted lesson with structured evidence** (`amend`/`learn`/`remember`
  entries whose `evidence` field is an object, not the literal string
  `"unmeasurable"` and not absent) whose observation window has elapsed gets a
  verdict:
  - **validated** — the watched metric moved in the expected `direction`.
  - **neutral** — the window elapsed, adequate data exists, no meaningful
    movement either way.
  - **harmful** — the watched metric moved against the expected `direction`.
  - **insufficient data** — fewer than `window_sessions` digest records exist
    on either side of adoption. This is a data condition, **never** reported
    as `neutral` — small-N honesty over a false-precision judgment.
  - Comparison is **direction-only** on window means (v1 — no significance
    testing; the digest carries small-N aggregate counts where formal testing
    would be false precision).
- Entries marked `"unmeasurable"` and **legacy** entries (written before the
  `evidence` field existed, so the key is absent) are **surfaced as counts
  only** — they never receive a verdict and are never proposed for rollback
  on evidence grounds.
- Each **harmful** verdict emits a **rollback proposal** carrying the
  original entry's `timestamp`, `file_modified`, `section_modified`, and
  `previous_value` — enough for `dev-team:feedback-learning`'s existing
  [Rollback](../feedback-learning.md#rollback) flow to act on it after
  a human approves. Never auto-apply.

Include a **Lesson Validation** section in the report (Step 8) summarizing
verdict counts, the unmeasurable/legacy counts, and the full list of rollback
proposals.

### 6. Analyze model routing

For each agent listed in `knowledge/agent-registry.md` (with its `model:`/`effort:` frontmatter, resolved natively by the harness per `agents/orchestrator.md` → Model/Effort Resolution — ADR 0026):

1. **Over-tiered agents**: Agents assigned to inherit that consistently produce simple pattern-match findings may work equally well on inherit or inherit.
2. **Under-tiered agents**: Agents on inherit that frequently miss issues caught by human review may need a higher tier.
3. **Cost distribution**: Which agents consume the most tokens? Are the most expensive agents also the most valuable?

### 7. Analyze orchestration complexity

Review the current pipeline for components that may be unnecessary overhead:

1. **Phase count**: Are all three phases (Research, Plan, Implement) needed for the types of tasks being run? If most tasks are simple, suggest a fast path.
2. **Review checkpoint frequency**: Are inline reviews running on every step? If most steps are trivial, the complexity classification (see `skills/plan/SKILL.md` § Complexity Classification) should be catching this.
3. **Unused skills**: Skills loaded but never applied in logged sessions.
4. **Context pollution per phase (#1520)**: Read the per-phase resident-vs-spend ratios from the phase markers (`phase-report`) and flag phases whose context lingered rather than being one-time cost — candidates for earlier mid-phase compaction or narrower subagent scoping. Skip if the log is absent.

   ```bash
   log=".codex/metrics/phase-markers.jsonl"; [ -f "$log" ] || log="metrics/phase-markers.jsonl"
   [ -f "$log" ] && python3 "${ADT_COMPONENT_ROOT}/hooks/lib/cost_meter.py" phase-report --log "$log" --json
   ```

   A phase with a high `resident_to_spent_ratio` spent proportionally little fresh generation while carrying a large resident context — cite it in § Orchestration Simplification Opportunities as a compaction/scoping candidate. This is a session-scoped proxy (resident is sampled at the `dev-team:handoff` boundary — see `skills/cost-report/SKILL.md` § Context pollution), not exact per-phase accounting.

### 8. Produce report

When `--pdf` was passed, after writing the report render **the actual output
path** (the `--output` override when given, else `.dev-team-reports/harness-audit-<date>.md`)
to a sibling PDF per `knowledge/report-pdf-integration.md` (additive; non-fatal
if no engine):

```bash
sh "$ADT_COMPONENT_ROOT/hooks/py.sh" "$ADT_COMPONENT_ROOT/hooks/lib/report_pdf.py" <the-output-path>
```

Write the report to the output path using this structure:

```markdown
# Harness Audit Report

**Date**: <date>
**Metrics period**: <earliest to latest logged review>
**Review runs analyzed**: <count>

## Re-baseline Required

> Only present when Step 2 detects a model mismatch between
> `evals/baseline.json`'s `model` field and the current session's model.
> Omit this section entirely on a match or an absent/pre-migration field.

- **Baseline model**: <model recorded in evals/baseline.json>
- **Current session model**: <current model>
- **Action**: Re-run the eval suite and re-write the baseline
  (`dev-team:agent-eval` full suite, then `eval_variance.py --write-baseline
  --model <current-model>`) before trusting any pre/post comparison in this
  report or in a feedback-learning change contract.
- **Possibly stale scaffolding**: <any removal candidate below whose
  "zero fail" or "high false positive" verdict was measured on the old
  model — flag for re-evaluation, not automatic removal>

## Review Agent Effectiveness

### Removal Candidates (zero fail findings)
| Agent | Reviews | Pass rate | Recommendation |
|-------|---------|-----------|----------------|

### High False Positive Rate (>50% dismissed)
| Agent | Findings | Dismissed | Rate | Recommendation |
|-------|----------|-----------|------|----------------|

### Low-Value Agents (>80% minor severity)
| Agent | Findings | Minor % | Recommendation |
|-------|----------|---------|----------------|

## Review-Value Fix Rates (inline checkpoint ROI)

> Source: `metrics/review-value.jsonl`. Absent = no `dev-team:build` runs logged yet.

### Per-Checkpoint-Type Fix Rates
| Checkpoint | Agents | Runs | No-op | Fixed | Escalated | Fix rate |
|------------|--------|------|-------|-------|-----------|----------|

### Drop Candidates (fix rate 0%, N ≥ 5 runs)
| Checkpoint | Agents | Runs | Ablation evidence | Recommendation |
|------------|--------|------|--------------------|-----------------|

> To act on a drop candidate: remove the checkpoint type from the relevant `dev-team:build`
> step-complexity tier or exclude the agents from that checkpoint's dispatch list.
> Requires human decision — do not auto-edit skills.
>
> "Ablation evidence" column: the cited `metrics/eval-ablation.jsonl` verdict +
> date for single-agent candidates, or "correlational only — run
> `dev-team:agent-eval --ablation <agent>`" when no record exists.

### High-Value Checkpoints (fix rate ≥ 50%)
| Checkpoint | Agents | Runs | Fix rate | Issues fixed |
|------------|--------|------|----------|--------------|

## Harness-Sourced Rows (source: "harness", #2051)

> Source: `evals/code-review-benchmark/results/review-value.jsonl` — a
> **separate, labelled population**, never pooled with the live rows above.
> Absent = no harness sweep has run yet.

| Lens | Dataset(s) | Dispatches | No-op | Found issues |
|------|------------|------------|-------|---------------|

## Agent-vs-Tool Redundancy (#1983 Part 2)

> Source: per-round applied findings (`dev-team:code-review --json` `agents[].issues[]`)
> paired with the static-analysis pre-pass envelope for the same round — see
> §4c for why `review-value.jsonl` alone cannot drive this. Absent = no
> rounds' data collected yet for this criterion.

| Lens | Verdict | Rounds w/ findings | Rounds fully subsumed |
|------|---------|---------------------|-------------------------|

> A `redundant-candidate` verdict is evidence for a human tier-down/removal
> decision — never acted on automatically.

## Lesson Validation (validated-outcome weighting, #866)

> Source: `metrics/config-changelog.jsonl` × `metrics/session-digest.jsonl`.
> Report-only — verdicts are appended as new `type: "validation"` entries;
> harmful verdicts are rollback *proposals*, never automatic.

### Verdicts
| Lesson (`timestamp`) | Metric | Direction | Verdict |
|---|---|---|---|

### Rollback Proposals (harmful verdicts — human approval required)
| Lesson (`timestamp`) | File | Section | Recommendation |
|---|---|---|---|

> To act on a rollback proposal: run `dev-team:feedback-learning` and confirm the
> rollback against the `timestamp` above. Never applied automatically.

### Unmeasurable / Legacy (surfaced, not judged)
- Unmeasurable lessons: <count>
- Legacy lessons (no `evidence` field): <count>

## Model Routing Recommendations

| Agent | Current tier | Suggested tier | Rationale |
|-------|-------------|----------------|-----------|

## Orchestration Simplification Opportunities

- <Finding and recommendation>
- <Context-pollution candidates (#1520): any phase with a high resident/spent ratio from `phase-report` — recommend earlier mid-phase compaction or narrower subagent scoping. Omit if no phase markers logged.>

## Summary

- Agents to consider removing: <count>
- Model tier changes suggested: <count>
- Orchestration simplifications: <count>
- Review-value drop candidates: <count>
- Review-value high-value checkpoints: <count>
- Harness-sourced rows analyzed (source: "harness"): <count>
- Agent-vs-tool redundancy candidates: <count>
- Re-baseline required: <yes/no>
- Lessons validated / neutral / harmful / insufficient data: <count> / <count> / <count> / <count>
- Rollback proposals (harmful verdicts): <count>

## Next Steps

<Actionable recommendations prioritized by impact>
```
