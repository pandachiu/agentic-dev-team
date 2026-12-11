# dev-team:autoship, procedure part 3


In `--dry-run` mode, print the discovered queue and stop here without
proceeding to per-dispatch-unit processing.

The `--label` flag, when given, now flows to `autoship_group.py --label
<label>` instead of `autoship_discover.py --label <label>`.

## Step 3 — Per-dispatch-unit processing loop

Process each entry in the `queue` array — each a **dispatch unit**, either
`{"type": "batch", "batch_id": ..., "issues": [n1, n2, ...]}` or
`{"type": "solo", "issue": N}` — **strictly in order** (no concurrency).

### 3a — Cost cap check

Before starting a dispatch unit, read the current round cost:

```bash
# Invoke dev-team:cost-report to get the total cost incurred since round start
```

If the accumulated cost so far meets or exceeds `--max-cost-usd`, stop the
loop with the message:

```
autoship: cost cap reached (${accumulated:.2f} >= ${max_cost_usd:.2f}).
Stopping before <unit>.
```

`<unit>` names the dispatch unit generically — `issue #<number>` for a solo
unit, or `batch <batch_id> (issues #<n1>, #<n2>, ...)` for a batch unit.

Record the round summary with `status: "cost_cap_reached"` for the remaining
dispatch units.

### 3b — Label in-progress

**Solo** — unchanged from today's single-issue behavior:

**gh present:**

```bash
gh issue edit <number> \
  --remove-label autoship:ready \
  --add-label autoship:in-progress
```

**gh absent:** `mcp__github__issue_write` (method `update`, that issue
number) — read the issue's current labels first (`issue_read` method `get`),
then pass the full `labels` list with `autoship:ready` removed and
`autoship:in-progress` added (the tool replaces the full label set, it does
not diff against `--remove-label`/`--add-label` semantics).

**Batch** — label EVERY member issue `autoship:in-progress` together, in one
operation:

**gh present:**

```bash
gh issue edit <n1> <n2> ... \
  --remove-label autoship:ready \
  --add-label autoship:in-progress
```

(the same multi-issue `gh issue edit` block pattern Step 2c's Block already
uses)

**gh absent:** `mcp__github__issue_write` per member issue — read each
issue's current labels first, then pass the full `labels` list with
`autoship:ready` removed and `autoship:in-progress` added, same
read-labels-first pattern as the solo path above.

### 3c — Invoke dev-team:ship

Before invoking `dev-team:ship` — solo or batch — capture the current ISO-8601
timestamp as `<start_iso>`; 3e passes it to the classifier as `--since`.

**Solo** — unchanged from today's single-issue invocation:

Invoke `dev-team:ship` with:

- The issue number as the feature description — the queue's solo dispatch
  unit shape is `{"type": "solo", "issue": N}` with no title field, so `dev-team:ship`
  resolves the issue's own state (including its title) via its own
  resume-guard probes; no title needs to be threaded through here.
- `--no-auto-merge` (always — the round does not auto-merge PRs)
- `explicit scoped user approval` in the environment so the pipeline does not pause
  at human-confirmation prompts

```
dev-team:ship "Issue #<number>" --no-auto-merge
```

Ensure every PR body created by this `dev-team:ship` invocation includes `Closes #<number>`.
Pass the issue number to `dev-team:ship` so it can include the closing reference when
calling `dev-team:pr`.

**Batch** — invoke `dev-team:ship` **once**, with `--issues <n1>,<n2>,...` naming
every member issue, and a feature description that names the batch, plus the
same `--no-auto-merge` and `explicit scoped user approval` environment variable as
the solo path:

```
dev-team:ship "Batch <batch_id>: issues #<n1>, #<n2>, ..." --issues <n1>,<n2>,... --no-auto-merge
```

`dev-team:ship`'s own `--issues` path already emits one `Closes #<N>` line per member
issue in the created PR body (`skills/ship/SKILL.md` Step 6) — this skill
inherits that behavior and does not restate the logic here.

Either way, capture the full output of `dev-team:ship` as `ship_output`.

### 3d — Detect stakeholder-input blocker

Scan `ship_output` for the pattern `requires-stakeholder-input` (case-insensitive).
If found:

1. Extract the blocking question(s) from the output (the text immediately
   following the `requires-stakeholder-input` marker).
2. Label EVERY member issue of the dispatch unit `autoship:blocked`,
   removing `autoship:in-progress` in the same operation — solo has one
   member, a batch has all of them, applied together:

   **gh present:**

   ```bash
   gh issue edit <number-or-n1-n2-...> \
     --remove-label autoship:in-progress \
     --remove-label autoship:batch-confirmed \
     --add-label autoship:blocked
   ```

   **gh absent:** `mcp__github__issue_write` (method `update`) per member
   issue, same read-current-labels-first pattern as Step 3b — the full
   replacement label set must also exclude `autoship:batch-confirmed`.
3. Post the SAME blocking-question comment to EVERY member issue of the
   dispatch unit. Compose the comment body in a scratch file and post it via
   `--body-file`, never inline `--body "..."` — the extracted question text
   is agent-derived and must never be interpolated directly into a shell
   command string (same rationale as Step 2c's comment):

   **gh present:**

   ```bash
   gh issue comment <number> --body-file <scratch-comment-file>
   ```

   (repeat per member issue for a batch)

   **gh absent:** `mcp__github__add_issue_comment` with the same composed
   body, per member issue.
4. Record outcome `"blocked"` with `blocked_reason: "<questions>"` for EVERY
   member issue of the dispatch unit.
5. **Skip 3d.1 and 3e's classifier** (the outcome is already `blocked`) —
   but still run 3e.1 and 3f for this unit before advancing to the next
   dispatch unit. A blocked unit does not halt the round.

### 3d.1 — Dispatch-unit ship failure/unrecognized handling

Run 3e's classifier first (below); return here only if it reports `failed`
or `unrecognized`.

This sub-step applies to ANY dispatch unit — solo or batch — whose 3e
classification comes back `failed` or `unrecognized`. The "revert every
member to a consistent label state together" instruction below already
generalizes cleanly to a solo unit's single member.

After a non-blocked `dev-team:ship` (solo) or `dev-team:ship --issues` (batch) invocation
completes, if 3e classifies the outcome as `"failed"` or `"unrecognized"`:

1. **Revert every member to a consistent label state together** — never a
   mix of in-progress/blocked across members. Relabel every member
   `autoship:blocked`, removing `autoship:in-progress` in the same
   operation, mirroring 3d's block pattern:

   **gh present:**

   ```bash
   gh issue edit <n1> <n2> ... \
     --remove-label autoship:in-progress \
     --remove-label autoship:batch-confirmed \
     --add-label autoship:blocked
   ```

   (a solo unit passes its single issue number in place of `<n1> <n2> ...`)

   **gh absent:** `mcp__github__issue_write` per member issue, same
   read-current-labels-first pattern as 3b/3d — the full replacement label
   set must also exclude `autoship:batch-confirmed`.
2. **Post a failure/unrecognized comment.** Compose the comment body in a
   scratch file and post it via `--body-file`, never inline `--body "..."`
   — this comment includes classifier/branch text that could in principle
   carry unexpected characters (same rationale as Step 2c's comment). The
   comment's REQUIRED content:

   - The batch id (or solo issue number).
   - Every member issue number.
   - The classifier's verdict word (`failed` or `unrecognized`).
   - The shared branch/PR link `dev-team:ship` produced before failing, if
     available.
   - A copy-pasteable re-queue command covering every member:

     ```
     gh issue edit <n1> <n2> ... --remove-label autoship:blocked --add-label autoship:ready
     ```

   The pipeline has no mechanism to identify which specific member issue
   caused the failure — `classify_ship_outcome.py` returns a batch-wide
   verdict from review-value/verify-log metrics, not per-issue attribution,
   and `dev-team:ship --issues` collapses the batch into one shared spec/plan/PR
   with no per-member work product to point to. The comment is therefore
   always ONE deterministic, batch-level (or solo) comment posted to every
   member — never a named-cause-for-one-member variant.

   **No idempotency check is needed here** — unlike Step 2c's repeatable
   proposal comments, this fires once per dispatch unit per round terminal
   outcome.

   **gh present:**

   ```bash
   gh issue comment <n1> --body-file <scratch-comment-file>
   ```

   (repeat for every member issue)

   **gh absent:** `mcp__github__add_issue_comment` with the same composed
   body, per member issue.
3. Record outcome `"failed"` or `"unrecognized"` (matching 3e's
   classification) for every member of the dispatch unit. Populate
   `blocked_reason` with a short synthesized string naming the classifier
   verdict — e.g. `"convergence_failure — see comment on issue(s) <n1>,
   <n2>, ... for detail"` — never leave it `null` for this outcome. See 3f
   below: a batch is logged as ONE batch entry, never one record per
   member; a solo unit logs its usual single-issue entry.

### 3e — Classify outcome

After a non-blocked `dev-team:ship` completes, record the start ISO timestamp that was
captured just before invoking `dev-team:ship` in Step 3c, then run the classifier:

```bash
python3 "${ADT_COMPONENT_ROOT}/hooks/lib/classify_ship_outcome.py" \
  --review-value .codex/metrics/review-value.jsonl \
  --verify-log   .codex/metrics/verify-log.jsonl \
  --since        <start_iso>
```

The classifier prints one of: `success`, `convergence_failure`, `unrecognized`.

Map to a display status word:

- `success` → `"shipped"`
- `convergence_failure` → `"failed"`
- `unrecognized` → `"unrecognized"`

This runs **once per dispatch unit** — a batch's single `dev-team:ship --issues`
invocation produces one `ship_output`, so it gets one classification applied
to all its members, never one classification per member issue.

### 3e.1 — Hard-block: iteration journal gate (#1168)

Before advancing to the next dispatch unit, append a structured decision
entry for this dispatch unit and confirm the gate allows advancement — this
is a hard block, not the advisory `progress-guardian` gate:

```bash
python3 "${ADT_COMPONENT_ROOT}/hooks/lib/iteration_journal_gate.py" record \
  --round-id "<round_id>" \
  --attempted "<short note: what was attempted>" \
  --outcome "<short note: shipped|failed|blocked|unrecognized>" \
  --next-action "<short note: next dispatch unit or stop>" \
  --session "$ADT_SESSION_ID"

python3 "${ADT_COMPONENT_ROOT}/hooks/lib/iteration_journal_gate.py" check \
  --round-id "<round_id>" \
  --session "$ADT_SESSION_ID"
```

The `--attempted`/`--next-action` notes name the dispatch unit the same way
3a's stop message does — `issue #<number>` for solo, `batch <batch_id>
(issues #<n1>, #<n2>, ...)` for a batch. If `check` exits non-zero, do not
advance to the next dispatch unit — the `record` call above must have
failed to land; retry it before continuing. A successful `record` followed
immediately by `check` for the same `round_id` always allows advancement.
Skip both calls in `--dry-run` mode.

`--attempted`/`--outcome`/`--next-action` must never carry `blocked_reason`,
the extracted stakeholder question, or any other issue-sourced free text —
only the fixed unit-naming templates shown above. This is the same "never
interpolate agent-derived text into a shell command string" rule Step 2c
and 3d/3d.1/3f already enforce for their own comment and log-record
composition, applied here to this inline `record` invocation too.

### 3f — Append round record

Append log entries to `.codex/metrics/autoship-log.jsonl` using the log
library. The JSON shape differs by dispatch-unit type. Compose the record in
a scratch file and pass it via `--json-file`, never inline `--json
'{...}'` — `blocked_reason` is agent-derived free text (the extracted
question, or the synthesized classifier verdict string from 3d.1) that could
break both the shell quoting and the JSON literal, matching the
`--body-file` convention already established for comments:

**Solo** — unchanged, one entry per issue:

```json
{"round_id":"<round_id>","issue":<number>,"status":"<status>","blocked_reason":"<reason_or_null>"}
```

```bash
python3 "${ADT_COMPONENT_ROOT}/hooks/lib/autoship_log.py" \
  --log-path .codex/metrics/autoship-log.jsonl \
  --json-file <scratch-log-file>
```

**Batch** — ONE entry per batch, never one entry per member issue — this
shape applies to EVERY outcome alike (`shipped`, `blocked`, and `failed`):

```json
{"round_id":"<round_id>","batch_id":"<batch_id>","issues":[<n1>,<n2>,...],"status":"<status>","blocked_reason":"<reason_or_null>"}
```

```bash
python3 "${ADT_COMPONENT_ROOT}/hooks/lib/autoship_log.py" \
  --log-path .codex/metrics/autoship-log.jsonl \
  --json-file <scratch-log-file>
```

`round_id` is an ISO-8601 timestamp generated once at round start (before
Step 1). `blocked_reason` is the extracted question string for blocked
dispatch units, the 3d.1-synthesized classifier-verdict string for
failed or unrecognized dispatch units, and `null` for every other outcome.
A batch's 3d.1 failure is logged as this ONE `"batch_id"` + `"issues"` entry
with `"status":"failed"` — structurally distinguishable from a solo entry's
single-issue `"failed"` record, and never expanded into three separate
failed-solo records for a 3-member batch. The same one-entry convention
applies to a batch's `"unrecognized"` outcome, and 3d.1 now applies
identically to a solo unit's failed or unrecognized outcome (see 3d.1).
