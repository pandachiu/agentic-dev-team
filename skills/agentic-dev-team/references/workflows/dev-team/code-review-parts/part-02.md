# dev-team:code-review, procedure part 2


```bash
python3 "$ADT_COMPONENT_ROOT/skills/code-review/scripts/change_shape.py" --files <target files>
```

It prints `{"hasRuntimeSurface": <bool>, "isTestOnly": <bool>, "isProseOnly":
<bool>, "skipLenses": [...]}`. When `skipLenses` is non-empty, exclude those
agents from this run and note the skip in the report (they were gated by
change shape, not by `Scope:`).

`isProseOnly` (#2104) reports a third, independent property: every changed
file is `.md`/`.mdx`. Unlike `hasRuntimeSurface`, this makes **no** exception
for functional Claude-config markdown (`agents/`, `skills/`, `knowledge/`,
`.codex/`, …) — that markdown drives agent behavior, so `performance-review`
and `correctness-review` still apply to it, but a `.md` file cannot exhibit an
injection/auth/data-exposure vulnerability, a domain-boundary leak, a
test-coverage gap, or a resource leak/N+1 query regardless of whether it also
happens to be functional config. When `isProseOnly` is true, `skipLenses`
additionally drops `security-review`, `domain-review`, `test-review`, and
`performance-review` — each of those four agents' own `## Skip` clause
already self-reports skip on a documentation-only target, so keeping them in
the roster either pays for a self-reported skip or, worse, produces an
ungrounded finding stretched to fit the lens (the motivating case: a 9-agent
panel dispatched against a single-file skill-markdown diff produced
elaborate security/domain/test/performance framing for what were really
prose nits). `correctness-review`, `spec-compliance-review`, `doc-review`,
`structure-review`, `naming-review`, and `arch-review` stay in the roster —
they meaningfully review markdown-as-instructions. This is narrower than
`select_lenses.py`'s own `NON_EXECUTABLE_SKIP_ELIGIBLE` allowlist, which
considered and rejected filtering `security-review`/`domain-review` for its
broader "non-executable" category (docs **and** config/lockfiles/assets) —
see that module's comment. This gate never widens to config, so that
rejection does not apply here.

`isTestOnly` (#1964) reports a second, independent property: every changed file
is *provably* a test file (`knowledge/test-file-indicators.md`). It currently
**gates nothing** — `change_shape.py`'s `TEST_ONLY_SKIP_LENSES` ships empty —
and exists so `dev-team:build` can stamp `diff_shape` on its `review-value.jsonl` rows
and `dev-team:harness-audit` can split per-lens outcomes by it. Populating that list is
a separate, per-lens decision that must cite the measured split, exactly as the
architectural-impact gate requires for widening `GATED_LENSES`. Read the field
for telemetry; do not narrow a roster on it until it does gate something. The gate is **fail-safe**: any
file it cannot prove is doc/config (source, an unknown extension, or functional
Claude-config markdown under `agents/`, `skills/`, `knowledge/`, `.codex/`, …)
counts as runtime surface and keeps every lens. This never fires on a pure-docs
changeset — that is already handled earlier by the documentation-only
short-circuit; this gate covers the doc/config-**mixed** and config-only diffs
the short-circuit does not. Bypassed by `--force` and by `--agent <name>` (an
explicit single-agent request always runs that agent).

**Change-size gate for small changesets (#1339).** After `Scope:` eligibility
and the change-shape gate above have both been applied, apply this gate —
never before, and never in a way that re-adds an agent either already removed.
It narrows the `Scope: always` roster by diff *size* rather than file *type*:
the pre-PR hook (`hooks/pre_pr_review.py`, #1886) requires a `.pr-review-passed`
hash match **and** (#1461, floor lowered to 1 by #2147) >= 1 distinct, recent,
registered review-agent dispatch recorded in the dispatch ledger — so this
gate must never narrow `keepAgents` below 1, and today's four-agent floor
(`security-review`, `correctness-review`, `spec-compliance-review`,
`doc-review`) clears that with room to spare. Which specific agents to keep at
a given diff size remains this step's decision, not the hook's — the hook
only enforces the *count*
floor, never which agents satisfy it.

**Applies only to diff-scoped reviews** — auto-scoped uncommitted changes, or
`--since <ref>`. `--path`, `--all`, and the full-repository fallback review
complete files, not a diff, so this gate never engages for those scopes
(existing eligibility unchanged).

Compute the numstat lines and feed them to the shared helper — for auto-scope,
union unstaged and staged the same way step 1 unions `--name-only`:

```bash
# Auto-scope (uncommitted changes):
{ git diff --numstat; git diff --cached --numstat; } | python3 "$ADT_COMPONENT_ROOT/skills/code-review/scripts/change_size.py" --numstat-from -

# --since <ref>:
git diff --numstat <ref>...HEAD | python3 "$ADT_COMPONENT_ROOT/skills/code-review/scripts/change_size.py" --numstat-from -
```

It prints `{"filesChanged": <int>, "addedLines": <int>, "qualifiesForFastPath":
<bool>, "keepAgents": [...]}`. When `qualifiesForFastPath` is `true`, drop
every `Scope: always` agent **not** in `keepAgents` (today: `security-review`,
`correctness-review`, `spec-compliance-review`, `doc-review` — the four lenses
that stay meaningful at any diff size; the rest are code-quality-at-scale
concerns a diff this small essentially cannot exhibit meaningfully) and note
the drop in the report (gated by change size, not by `Scope:`).
`Scope:`-glob-matched agents are unaffected — they already run only against
matching file types, so a diff this small already narrows their incremental
cost to near-zero. The gate is **fail-safe**: any `git diff --numstat` error,
binary-file marker, or unparseable line disqualifies the run (full panel), as
does any file under `hooks/` or `skills/code-review/` (the enforcement
machinery and this gate's own orchestration) — a change there is exactly the
case where a cheap, self-certifying review is a problem, so it never qualifies
for the shortcut it defines, regardless of size. Bypassed by `--force` and by
`--agent <name>`, matching the change-shape gate's bypass list.

**Diff-signal gate for structural and concurrency lenses.** Apply this
**third**, after `Scope:` eligibility, the change-shape gate, and the
change-size gate — never before, and never to re-add an agent an earlier gate
already removed. It narrows by *what the diff's content proves is absent*
rather than by file type or diff size, and it gates two lenses:
`arch-review` (structural signals) and `concurrency-review` (concurrency
primitives, #1975).

`arch-review` is `Scope: always` and inherit-tier, so it runs on every non-empty
changeset — including diffs that cannot exhibit what it looks for. Its scope
is ADR compliance, layer-boundary violations, dependency direction, and
pattern consistency: all properties of *structure*. A diff that adds a guard
clause inside an existing function, with no import change, no added/moved/
deleted file, no manifest edit, and no public-interface change, has moved no
boundary for it to evaluate. Decide deterministically:

```bash
# Auto-scope (uncommitted changes):
{ git -c diff.relative=false diff --no-color; git -c diff.relative=false diff --cached --no-color; } \
  | python3 "$ADT_COMPONENT_ROOT/skills/code-review/scripts/change_impact.py" --files <target files>

# --since <ref>:
git -c diff.relative=false diff --no-color <ref>...HEAD \
  | python3 "$ADT_COMPONENT_ROOT/skills/code-review/scripts/change_impact.py" --files <target files>
```

It prints `{"signals": [...], "hasArchitecturalImpact": <bool>, "skipLenses":
[...], "reason": <str|null>}`. Exclude any agent in `skipLenses` and note the
skip in the report (gated by diff signal, not by `Scope:`). The seven signals
are `structure` (file added/deleted/renamed), `dependency` (an import/require
line added or removed), `manifest`, `infra`, `interface` (a public/exported
symbol declaration added or removed), `adr`, and `concurrency` (a concurrency
primitive added, removed, **or visible in a hunk's context lines** —
async/await, threads, locks, channels, atomics; removing synchronization is a
concurrency change exactly as much as adding it, and the context lines are
what keep the lens on a body-only edit inside an already-locked block, which
carries no primitive on its own changed line). `hasArchitecturalImpact` reports only the first six: a diff whose
sole signal is `concurrency` has moved no boundary, so it keeps
`concurrency-review` while `arch-review` still drops.

The gate is **fail-safe and include-biased**: an unparseable diff, an empty
diff, or any file it cannot classify all count as impact and keep every lens.
It can only remove a lens it can prove has nothing to look at. Bypassed by
`--force` and `--agent <name>`, matching the other two gates' bypass list.

**Only these two lenses are gated, deliberately.** Both pass the same test —
the lens's subject must be *provably absent* from the diff, not merely
unlikely to appear in it: `arch-review` reviews structure, and
`concurrency-review` reviews races, async ordering, idempotency, and
shared-state safety, none of which can exist where no concurrency primitive
does. `domain-review`
is the obvious next candidate and is excluded on purpose: its scope covers
"business logic placement", and putting business logic into a controller
method body is a real violation introduced by a *body-only* edit with no
structural signal — exactly the diff shape this gate skips. Widen
`GATED_LENSES` from #1624's measured per-agent data, not from intuition about
which lens probably no-ops. Same evidence-first discipline
`knowledge/verification-mode.md` applies to tier-down opt-ins.

### 4. Run each enabled agent

**Dispatch-capability gate (re-confirm here, not just at the top of this file — issue #1461).** Before spawning anything below, re-verify the native agent dispatch tool is present in this toolset. If it is not, STOP per the Orchestrator constraints above — do not fall back to reviewing the files yourself, inline, as a stand-in for the panel; report the missing capability and halt the run before any agent is spawned.

**Dispatch batching — bounded dispatch waves (issue #1752).** A real run that spawned all 16 eligible agents as parallel `Agent` calls in one message lost its last 6 to `[Tool result missing due to internal error]` — see `dispatch_waves.py`'s module docstring for the full incident account; not restated here to avoid two copies drifting apart. Before spawning, compute the wave split deterministically instead of guessing a safe batch size by eye:

```bash
sh "$ADT_COMPONENT_ROOT/hooks/py.sh" "$ADT_COMPONENT_ROOT/skills/code-review/scripts/dispatch_waves.py" --agents "<comma-separated eligible agent names, cheap-first order as select_lenses.py returned them, filtered by the change-shape/change-size/change-impact gates but not re-sorted>"
```

Prints `{"maxParallel": N, "waves": [[...], [...]]}` — `maxParallel` defaults to **10**, overridable with `DEV_TEAM_MAX_PARALLEL_REVIEW_AGENTS` (see the script's own docstring for the exact fallback rule; don't re-derive it here). Dispatch **exactly the waves the script printed, in that order** as parallel subagents in a single message per wave using the native agent dispatcher — exactly as before, just bounded per message — waiting for each wave to fully return before dispatching the next, and for the last wave before aggregating. A roster no larger than `maxParallel` is always a single wave; nothing changes from today's behavior in that case.

**Optional: shared context pack (#2006, opt-in — off by default).** `scripts/review_context_pack.py` can prepare the panel's file context **once** — changed-file list, diff, and complete line-numbered file bodies — so each lens reads one prepared artifact instead of opening the same changed files itself.

**Do not use it unless the caller explicitly opts in** (`DEV_TEAM_REVIEW_CONTEXT_PACK=on`). The default dispatch path is the per-agent context payload described below, unchanged.

Why it is off by default: [ADR 0034](../../../../assets/upstream/docs/adr/0034-do-not-build-shared-context-pre-pass-for-duplicate-full-file-reads-1611.md) declined exactly this pre-pass after measuring duplicate full-file reads at **0.38%–4.86% of a round's total input spend, median 0.8%** (#1618). A later re-measurement with the same tool (`scripts/measure_full_file_duplication.py`) put it at **0.22%**. The 4.31x figure sometimes quoted for this is a *read-volume ratio*, not a share of spend — a different denominator, and not the one this decision turns on. The pack ships full file bodies rather than the structural skeleton ADR 0034 warned would degrade line-level lenses, so it carries no known quality risk; it simply has not been shown to pay for itself. #2024 tracks measuring panels of >= 8 agents, which is the shape that could change the answer.

When opted in:

```bash
git -c core.quotePath=false diff --name-status <base> \
  | sh "$ADT_COMPONENT_ROOT/hooks/py.sh" "$ADT_COMPONENT_ROOT/skills/code-review/scripts/review_context_pack.py" \
      --name-status-from - --base <base>
```

Prints a manifest naming the pack path, its byte size, and `files_omitted`. Pass the pack path to each dispatched agent, and observe both rules:

- **The pack narrows repeated reads, not the review.** A lens may still open anything not in the pack — a caller in an unchanged file, a sibling module. Never instruct an agent to treat the pack as the complete world.
- **`files_omitted` is not optional to relay.** When the manifest reports omissions (a file over the per-file cap, a binary, a body that would exhaust the budget), name those paths in each agent's prompt and tell it to open them directly. The pack body says so too, but a silently skipped file is a coverage hole that reads as a clean review.

- **File scope**: pass only files matching each agent's declared scope. Skip the agent if no files match.
- **Ledger-scoped dispatch (#2167).** Once every agent's File scope above is known, consult the per-lens verdict ledger before building any dispatch prompt — a repeat review must not pay to re-derive an outcome an exact `(lens, file, content)` match already recorded:
  ```bash
  python3 "$ADT_COMPONENT_ROOT/scripts/verdict_scope.py" --root . --lens-files '<JSON: {"<agent>": [<its File-scope files from the bullet above>], ...} for every agent surviving step 3''s gates>'
  ```
  Prints `{"toDispatch": {<agent>: [...]}, "skipped": {<agent>: [{"file": ..., "verdict": {...}}]}, "fullySkippedLenses": [...]}`.
  - Narrow each agent's File scope to `toDispatch[<agent>]` before building its dispatch prompt and Scope marker (below) — its ledger-cleared files are simply removed from both, never added to. An agent named in `fullySkippedLenses` gets exactly the same treatment the File-scope bullet above already describes for "no files match": do not dispatch it this round, and leave its wave slot unused — no change to how `dispatch_waves.py` is invoked above.
  - **Report loudly, never silently.** A second `dev-team:code-review` over an unchanged target set must dispatch zero lenses AND say why: the report (step 7) and `--json` output name every ledger-skipped `(lens, file)` pair together with the matched row's `ts`/`file_content_hash`/`plugin_version` (`verdict_scope.py`'s own `skipped[<agent>]` entries carry this verbatim). A run whose entire roster lands in `fullySkippedLenses` states so explicitly ("N lenses skipped via ledger evidence, 0 dispatched this run") — an empty per-agent table with no such note is indistinguishable from a broken run and must never appear.
  - **Fail closed.** `verdict_scope.py` skips a file only on an exact `(lens, file_path, current content hash)` match whose most-recent ledger row is `outcome: "pass"`. A missing/unreadable ledger, a hash it couldn't compute (deleted/unreadable/oversized file), a `findings`-outcome row, or a stale `plugin_version` row (`hooks/lib/review_verdicts.py`'s own `_is_usable_version`) all dispatch that file normally — see that script's module docstring for the exhaustive list. This step only ever narrows the File scope computed above; it never widens it.
  - **The PR gate needs no change here.** `hooks/pre_pr_review.py`'s dispatch-ledger corroboration (step 9, below) is keyed on the branch/staged-diff's own `subject_hash`, independent of this per-file ledger: an unchanged target set that fully ledger-skips also has an unchanged `subject_hash`, so the same dispatch-ledger row a prior, genuine dispatch already stamped for that hash still corroborates the gate — "reviewed, nothing to do" and "never reviewed" stay distinguishable through that pre-existing mechanism, not a new one this step would have to invent. Whenever at least one file's content actually changed, at least one real dispatch happens for it and stamps a fresh row for the new `subject_hash`, exactly as before this step existed.
  - **`overall` (step 5) is unaffected by which files were skipped here.** A fully ledger-skipped agent contributes no *new* finding (its last verdict for this exact content was already `pass`), so it can never turn `overall` to `warn`/`fail` on its own — `--json` computes the same `overall` a from-scratch full-panel run over this exact content would.
- **Scope marker (#2166)**: append one structured, single-line marker to every dispatch prompt, listing the exact files passed under File scope above (as narrowed by Ledger-scoped dispatch, immediately above), comma-separated: `Files in scope for this review: <path>, <path>, ...`. This is metadata for `hooks/review_verdict_recorder.py` (#2166 Step 2.3), the `SubagentStop` verdict recorder that parses it back out of the transcript.
- **Context payload** (controlled by the agent's `Context needs`):
  - `diff-only` → diff output only (for auto-scope or `--since` only)
  - `full-file` → complete files
  - `project-structure` → full files + directory tree + the changed-file list (path + change type — `A`/`M`/`D`/`R`/`C`) computed in step 3 via `changed_file_list.py`, for diff-scoped runs (auto-scope or `--since`). Omit the changed-file list for `--path`/`--all`/full-repository scope — there is no diff to describe. Every `project-structure` agent (`arch-review`, `doc-review`, `domain-review`) has no Bash grant and must never invoke `git` itself to "see what changed" — that call is denied and surfaces as a spurious error (#1734); this payload is what makes that unnecessary.
  - When reviewing full repository (clean auto-scope, `--all`, or `--path`), always pass full files.
- **Model**: pass each agent's declared `model:`/`effort:` frontmatter. The harness resolves both fields natively before dispatch, per `agents/orchestrator.md` → Model/Effort Resolution (ADR 0026).
- **Static analysis context**: if step 2b produced findings, inject into every agent's prompt using the format in `skills/static-analysis-integration/SKILL.md`: "These issues were detected by static analysis. Do not re-report them. Focus on semantic concerns."
- **Per-agent output**: the shared contract in [`knowledge/review-agent-output-contract.md`](../../../../assets/plugins/dev-team/knowledge/review-agent-output-contract.md), wrapped with `agentName`/`modelTier` (full aggregation shape in `output-format.md`).

**Graph-assisted review**: pass tool availability to **all read-only review agents** — the structural lenses (`arch-review`, `component-architecture-review`, `structure-review`, `domain-review`) benefit most from resolved call graphs, but every lens gains cheaper verified reads — so they may consult the index for impact/dependency context before flagging findings. Tool selection and the fallback contract are the same as step 1c above; see [`knowledge/codegraph-vs-graphify.md`](../../../../assets/plugins/dev-team/knowledge/codegraph-vs-graphify.md).

**Dispatch failure handling — retry once, never drop silently (issue #1752).** After **each wave** returns, check every agent dispatched **in that wave** (not the full eligible roster — a later wave hasn't dispatched yet) for a valid per-agent result matching [`review-agent-output-contract.md`](../../../../assets/plugins/dev-team/knowledge/review-agent-output-contract.md).

**Contract-valid is a per-agent classification, computed, never eyeballed (issue #1998).** Session-report analysis found 18.2% of review-agent outputs silently discarded because "does this look like the contract?" was a judgment call with no record of what it decided or why. For **each** agent that returned *something* this wave (not the ones that errored out with no return at all — those go straight to `dispatch_reconcile.py`'s missing set), write its raw final-turn text with the **Write tool** — never a shell heredoc, `echo`, or `printf`, which would interpolate agent-produced text into a command line — to a file named `.codex/memory/contract-raw-<agent>.md` (the `.md` suffix matters: only that suffix, not an arbitrary filename under `.codex/memory/`, is covered by this repo's own `.gitignore`; project-local), then classify it deterministically before deciding whether it belongs in `--returned` below. Delete the file once classification completes — including when `validate_review_output.py` itself errors out — so unredacted raw agent output never lingers on disk longer than necessary:

```bash
sh "$ADT_COMPONENT_ROOT/hooks/py.sh" "$ADT_COMPONENT_ROOT/skills/code-review/scripts/validate_review_output.py" --agent "<name>" --file "<path to that agent's raw output>"
```

Exit 0 (`"valid": true`) means include this agent's name in `dispatch_reconcile.py`'s `--returned` list below and proceed to parse its JSON normally. Exit 1 means it does **not** go in `--returned` — the script has already appended a diagnostic (agent name, a secret-redacted prefix of the raw output, and the specific validation error, classified by `shape` — see [`knowledge/telemetry-schema.md`](../../../../assets/plugins/dev-team/knowledge/telemetry-schema.md)'s `contract-failures.jsonl` section for the closed set of shapes, not re-enumerated here to avoid the two copies drifting apart) to `.codex/metrics/contract-failures.jsonl`, so this is no longer a silent drop. A `schema-drift` or `malformed-json` failure additionally carries `extraction`, naming which extraction path (`clean`/`fenced`/`prose-preamble`) recovered the object before it failed, so that information survives even when the object arrived fenced or behind a prose preamble. Carry the printed `shape`/`extraction`/`error` forward into this agent's step 4 item 3 `dispatchFailures` entry below (as their own fields, not concatenated into `error`) instead of the generic `"output that doesn't parse against the contract"` text, so the report names the actual reason. `skills/code-review/scripts/contract_failure_report.py --json` joins that log against `agent_dispatch_ledger.py`'s dispatch counts to report a real per-agent contract-parse failure *rate* — consult it before citing any per-lens `$/finding` figure, which divides by this same denominator.

Now compute the dispatched-vs-returned coverage check deterministically over the resulting `--returned` set instead of eyeballing the two lists:

```bash
sh "$ADT_COMPONENT_ROOT/hooks/py.sh" "$ADT_COMPONENT_ROOT/skills/code-review/scripts/dispatch_reconcile.py" --dispatched "<this wave's dispatched agent names, in the order dispatch_waves.py listed them>" --returned "<this wave's contract-valid agent names>"
```

Both flags are required — pass an empty string (`--returned ""`) when no agent in the wave returned a contract-valid result (the whole-wave-loss case #1752 exists for). Prints `{"missing": [...]}` — every name it returns is a **dispatch failure**: a call that came back as `[Tool result missing due to internal error]`, with no `agentId`, or with output that doesn't parse against the contract per the deterministic check above, so it never produced a contract-valid return. Distinct from `skip` (agent had nothing to review this run — [`review-agent-output-contract.md`](../../../../assets/plugins/dev-team/knowledge/review-agent-output-contract.md#status-values)) and from `fail` (agent ran and found errors); it means the lens never actually ran.

1. Retry each failed agent **exactly once**, individually — same prompt, model, context payload, and file scope as the original call, dispatched on its own (not re-batched with the rest of that wave).
2. Run the retry's raw output through `validate_review_output.py` the same way as the first attempt above before deciding it succeeded. If it comes back valid, use its result and continue as normal — this never shows up as a failure in the final report. A recovered dispatch — one that fails once but succeeds on its single retry — never reaches the dispatch-failure emission point in step 3 below: no `dispatch-failure` boundary event is ever emitted for it.
3. If the retry also fails contract validation, do **not** proceed as if that lens's coverage were complete:
   - Carry it into step 5's aggregation as a `dispatchFailures` entry (`{agentName, attempts: 2, error, shape, extraction}`), using the retry attempt's `validate_review_output.py` `shape`/`extraction`/`error` when the retry returned unparseable output — the same specific reason already logged to `contract-failures.jsonl` — or the transport error text (`"Tool result missing due to internal error"`, etc.) in `error` with `shape`/`extraction` both `null` when it never returned at all. The `dispatchFailures` key itself is always present in `--json` output (an empty array when there are none, per `output-format.md`); the prose report's `## Dispatch Failures` section renders only when the array is non-empty, and is never omitted in that case because "the rest of the panel passed."
   - At this same moment — the point an unrecovered failure is determined — also emit a `dispatch-failure` boundary event, bound to the `subject_hash` in effect for this dispatch (the same `branch_diff_gate_hash(default_base_ref(cwd), cwd)` value this file's doc-only/single-agent exemption calls already compute, per #1886) — so `hooks/pre_pr_review.py`'s own `_dispatch_failure_verdict` can find it at `gh pr create` time:
     ```bash
     HASH=$(python3 "${ADT_COMPONENT_ROOT}/hooks/lib/review_gate_hash.py" --branch-diff)
     python3 "${ADT_COMPONENT_ROOT}/hooks/lib/boundary_events.py" --event dispatch-failure --agent "<name>" --subject-hash "$HASH"
     ```
   - Treat it as fail-equivalent for step 9's gate-write condition — the same treatment step 3's `unreadable-registry`/`unreadable-files-from` handling already gets: a lens that never ran is a coverage gap, not a passing result, so `.pr-review-passed` must not be written while any dispatch failure is outstanding.
   - State plainly, in both prose and `--json` output, which agent(s) failed twice and the error text — a missing lens must always be visible, never inferred from a shorter-than-expected agent table.

### 5. Aggregate results

**Fold in dispatch failures first (issue #1752).** Before scoring or suppression, add every step 4 `dispatchFailures` entry (agents that failed dispatch, then failed their single retry) to the aggregation. They are not agent results — they carry no `issues[]` and never enter ACCEPTED-RISKS suppression or health scoring — but they are never dropped either: carry the full `dispatchFailures` list through to the report (step 7) and the `--json` object (`output-format.md`) unchanged, and remember it for step 9's gate condition.

**A non-empty `dispatchFailures` forces `overall: "fail"`, unconditionally (issue #1752).** This is not the same rule as step 9's gate-blocking condition below — it belongs here, in the aggregate itself, because step 9 (and its gate) is **skipped entirely under `--json`** (step 7), while `overall` is the one field every `--json` caller reads. `dev-team:pr --json` (the sole such caller) checks only `overall`/`status` before proceeding to open a PR; without this rule here, a lens that failed dispatch twice could sit invisibly behind an `overall: "pass"` computed only from the agents that did return, and `dev-team:pr` would open the PR anyway — the exact silent-coverage-gap failure mode #1752 exists to close, just reached through a different caller than the interactive gate. Apply this override after health scoring computes what `overall` would otherwise be, so it always wins regardless of the per-agent severity mix.

**Fold in ledger skips the same way (#2167).** Carry step 4's `verdict_scope.py` `skipped` map through to the report and the `--json` object as `ledgerSkipped` (`output-format.md`), unchanged and never dropped, even when it is every agent in the roster. Unlike `dispatchFailures`, a ledger skip does **not** force `overall` toward `fail`/`warn` — it means a lens already reached `pass` on this exact content, not that it never ran — so score `overall` from the agents that actually dispatched this round exactly as if the ledger-skipped ones were absent from the roster entirely (never absent from the *report*, only from the score). A roster that is ENTIRELY ledger-skipped therefore reports `overall: "pass"` with zero `agents[]` entries and a non-empty `ledgerSkipped` — the report and summary text must say so explicitly (see step 4's "report loudly" rule) so that state is never mistaken for an empty, broken, or unreviewed run.

#### 5a. Apply ACCEPTED-RISKS.md

If `ACCEPTED-RISKS.md` exists at the repo root, parse its `rules:` YAML frontmatter per `knowledge/accepted-risks-schema.md`. For each finding, check rules in declaration order; the first match suppresses and emits one audit entry:

```
SUPPRESSED: <file>:<line> [<rule_id>] by ACCEPTED-RISKS rule <rule.id>
```

- Expired rules become inert: stop suppressing, emit a WARN naming the rule and owner, list in an Expiry Report section.
- Rules with `broad: true` (wildcard `rule_id` or multi-file globs) emit an informational notice for auditor attention.
- Schema-invalid rules fail the run with a parse error naming the rule id.

Suppressed findings are removed from scoring, listed under "Suppressed by ACCEPTED-RISKS" in the report (grouped by rule id), and bypass the fix loop.

#### 5b. Health scoring

Read `knowledge/review-rubric.md` for the formula. Compute the overall health score; security failures auto-escalate to 🔴.

Classify each issue by actionability:

| Severity | Confidence | Actionable? |
| --- | --- | --- |
| error or warning | high or medium | **Yes** — auto-apply |
| error or warning | none | No — report only (human judgment) |
| suggestion | any | No — report only |

**Actionable issues** drive the fix loop.

#### 5b-i. Record round 1 (#1624)

The initial panel is **round 1**. Append its row to
`.codex/metrics/review-value.jsonl` now, before any fix is applied — this
stream is what makes #1623's "is this churn or value?" question answerable at
all, and a row written only on the happy path would bias every derived metric:

> **Reading this stream later.** `scripts/review_value_coverage.py` reconciles
> these rows against `agent_dispatch_ledger`'s deterministic dispatch records
> and rules on whether the sample can support a per-lens pruning decision
> (`no-data` / `unverifiable` / `undercollected` / `insufficient` / `biased` /
> `usable`). Both writers of this stream are triggered by agent instruction
> rather than by mechanism, so rows skew toward rounds that found something
> (#2019). `dev-team:harness-audit` step 4 consults it before citing any per-lens
> value; nothing in this skill needs to run it.

```bash
python3 "$ADT_COMPONENT_ROOT/skills/code-review/scripts/review_round_log.py" \
  --round 1 --agents "<comma-separated agents dispatched>" \
  --findings <path-to-this-round's-findings.json> \
  --purpose discovery --outcome "<fixed|no-op|escalated>"
```

Round 1 never passes `--fix-diff`: it has no preceding fix, so its
`fix_provenance_new` is `0` by definition. The script writes counts, agent
names, and enum values only — never file paths, code, or finding text.
Full schema: `knowledge/telemetry-schema.md` § `review-value.jsonl`.

Every later round records itself the same way from step 6a — see that step's
"Record each round" item for the `--fix-diff` argument that turns
`fix_provenance_new` into the "the previous fix introduced this" signal.

#### 5c. Consolidate cross-agent findings

When multiple agents flag the same `file:line`, emit one `topFindings` entry: `severity` = the single **highest** enum for that finding, `agents` = an array of the reporting agents (e.g. `["structure-review", "correctness-review"]`). Never pack multiple values into `severity` or any agent scalar — no slash- or comma-joined strings. Every scalar field stays single-valued; multi-agent attribution lives only in the `agents: []` array. Schema: [`output-format.md`](../../../../assets/plugins/dev-team/skills/code-review/output-format.md#aggregated-json-result---json-flag).

**Dedup across agents, not just across identical lines — prose only, never the `topFindings` array itself.** The `topFindings` JSON array keeps the existing exact `file:line` dedup key unchanged — one entry per distinct `file:line`, matching `output-format.md`'s contract and `scripts/consolidate.py`'s sliced-mode dedup key. The instruction below governs only how findings are *described in the human-facing prose summary/report*: when writing that prose, collapse any two findings — from different agents, even at slightly different lines — that describe the same underlying defect into a single description; do not restate the same defect twice in prose just because two agents (or two nearby lines) reported it.

**Condensation cap.** Condense each surviving finding to ≤ 3 lines per finding before final synthesis output — the essential defect description and fix, not each agent's full reasoning. Applies only to the human-facing summary/report; `topFindings` entries keep their full `message`/`suggestedFix` text unchanged.

### 6. Present findings and ask for direction

If zero actionable issues, skip to step 7.

Otherwise present the Review Findings prompt (template: [`output-format.md`](../../../../assets/plugins/dev-team/skills/code-review/output-format.md#review-findings-prompt-interactive--step-6)) and ask: **"Fix these issues automatically, or save as report only?"**

- "Fix" / "apply" / "yes" → step 6a
- "Report" / "no" / "don't fix" → step 7 (no code modified)

**Exception — non-interactive mode**: skip this prompt when the run is non-interactive.

- (a) If `--json` (or `--yes`), **default to report only** — proceed to step 7 and emit the aggregated JSON; **never modify code** without an explicit caller opt-in. `--json` is contractually non-interactive (CI-safe): it never blocks on this prompt.
- (b) If running inside `dev-team:build`, `dev-team:pr`, or `dev-team:test-improve`, proceed to the fix loop. The caller owns the human gate (the orchestrator's Phase 3 approval for `dev-team:build`; the pre-PR confirmation for `dev-team:pr`; for `dev-team:test-improve`, the Phase 3 Story-set approval gating entry to Phase 4 and the `[r]evise/[w]aive/[q]uit` prompt raised after 2 failed iterations of its own end-of-phase review loop — see `../test-improve/SKILL.md`'s Phase 4/5 "End-of-phase review loop" sections).
