# dev-team:autoship, procedure part 4


Skip the log write in `--dry-run` mode.

## Step 4 — Round summary

After the loop ends — all dispatch units processed, cost cap reached,
dry-run, or one of Step 2's three early-exit stops (no eligible issues at
all, no unit fit `--max-issues`, or every eligible unit blocked pending
confirmation) — print a round summary to chat:

```
## Autoship round summary

Round ID : <round_id>
Issues   : <processed_issues> processed (<processed_units> unit(s)), <discovered_issues> discovered (<discovered_units> unit(s))
Deferred : <N> unit(s), <M> issue(s)
Budget   : $<accumulated:.2f> / $<max_cost_usd:.2f>

| Issue(s)         | Batch ID   | Status  | Notes            |
|------------------|------------|---------|------------------|
| #NNN             |            | shipped |                  |
| #NNN             |            | blocked | <blocked_reason> |
| #NNN             |            | skipped | cost cap reached |
| #101, #102, #103 | <batch_id> | shipped |                  |
```

A **batch dispatch unit occupies exactly ONE row** in this table —
regardless of outcome (`shipped`, `blocked`, or `failed` alike) — naming
every member issue number in the `Issue(s)` column and the batch's
`batch_id` in the `Batch ID` column. A **solo dispatch unit** occupies one
row per issue, same as today, with `Batch ID` left blank.

Status words used in the table and the log:

- `shipped` — `dev-team:ship` completed and classifier returned `success`
- `failed` — classifier returned `convergence_failure`
- `unrecognized` — classifier returned `unrecognized`
- `blocked` — `requires-stakeholder-input` detected in `dev-team:ship` output
- `skipped` — cost cap reached before this dispatch unit started

The round summary is also written to `.codex/metrics/autoship-log.jsonl` as a final
`round_summary` record (not written in dry-run mode):

```json
{
  "round_id": "<round_id>",
  "event": "round_summary",
  "processed_units": <N>,
  "processed_issues": <N>,
  "discovered_units": <N>,
  "discovered_issues": <N>,
  "deferred_units": <N>,
  "deferred_issues": <M>,
  "blocked_pending_confirmation_units": <N>,
  "blocked_pending_confirmation_issues": <M>,
  "cost_usd": <accumulated>,
  "status": "complete" | "cost_cap_reached" | "dry_run" | "no_eligible_issues" | "no_unit_fits_cap" | "blocked_pending_confirmation"
}
```

`processed_units`/`discovered_units` count dispatch units (a shipped,
blocked, or failed batch counts as ONE unit no matter how many issues it
covers); `processed_issues`/`discovered_issues` count member issues (that
same batch contributes all of its member issues to this count) — the same
units-vs-issues split `deferred_units`/`deferred_issues` already applies to
the deferred case, applied consistently to the processed and discovered
counts too, rather than silently picking one meaning for `processed`. A
round that ships one 3-issue batch and two solo issues therefore reports
`processed_units: 3` and `processed_issues: 5`. A unit counts as
`processed` only if Step 3c actually dispatched it — a unit `skip`ped by
the cost-cap check (Step 3a) is excluded from `processed_*`. `discovered_*`
counts every dispatch unit `autoship_queue.py` produced this round —
`queue` and `deferred` combined. `deferred_units` is the count of dispatch
units — batch or solo — left in `deferred`; `deferred_issues` is the sum of
their member-issue counts (a solo unit counts as 1). `blocked_pending_confirmation_units`/
`blocked_pending_confirmation_issues` are Step 2c's own tracked counts (see
that step) — always present, `0` when Step 2b/2c never ran or blocked
nothing this round, regardless of the round's eventual `status`.
`no_eligible_issues` and `no_unit_fits_cap` are two of Step 2's three
possible early-exit statuses (all three fire before Step 3's loop is ever
entered, so every `processed_*` field is always `0` for any of them); the
third, `blocked_pending_confirmation`, fires instead of `no_eligible_issues`
specifically when the queue and deferred are both empty because every
eligible issue this round was blocked pending confirmation of a proposed
batch, not because zero issues were eligible — see Step 2's empty-queue
check above.

## Notes

- **No scheduling.** There is no timer or interval mechanism in this skill.
  Run `dev-team:autoship` manually or wire it to an external scheduler.
- **Human-merge required.** All PRs opened by this round use `--no-auto-merge`.
  A human must review and merge each PR.
- **Blocked issues need human triage.** Issues labeled `autoship:blocked` will
  not be picked up again until a human resolves the question and updates the
  label back to `autoship:ready`.
- **Cost tracking.** The cost check (Step 3a) uses `dev-team:cost-report` output.
  The accuracy of the cap depends on the cost-report tool's granularity.
- **Idempotent reclaim.** Running `dev-team:autoship` when no stale in-progress issues
  exist is safe — the reclaim step reports "No orphaned issues found" and the
  round proceeds normally.
