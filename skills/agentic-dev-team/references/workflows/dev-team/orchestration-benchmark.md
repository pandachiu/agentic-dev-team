# Workflow: dev-team:orchestration-benchmark

Source: [plugins/dev-team/skills/orchestration-benchmark/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/orchestration-benchmark/SKILL.md). Source SHA-256: `82139ef1f15e28c5d3f4ad94e385890d11c735dda9b42fc5731790ce4957b744`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:orchestration-benchmark [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--task-class <trivial|standard|complex>] [--runs <n>] [--dry-run]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/orchestration-benchmark/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Codex-specific execution adjustments

A requested monetary cap is an unmet prerequisite unless actual comparable cost data is available. Use agent_runner.py for real Codex subprocesses; its unknown cost field is not zero. Do not silently replace a dollar budget with token/time/job limits or launch an unbounded run. A user-supplied, verified rate table permits labelled estimates, not claims about billed spend. If a required cost or model-band observation is unavailable, mark the associated decision rule unevaluable and report available quality, time and token observations separately.

# Orchestration Benchmark (#1095)

Role: orchestrator. This command dispatches benchmark runs and aggregates
their results — it never performs the benchmark tasks itself and never edits
the code under test.

You have been invoked with the `dev-team:orchestration-benchmark` command.

> **Not `dev-team:benchmark`.** `dev-team:benchmark` measures **runtime performance of web
> pages** (Core Web Vitals, resource sizes, load times). This skill measures
> **orchestration value**: whether the dev-team pipeline's delegation earns
> its overhead against a solo session on the same task at the same rigor.
> Different subject, different instruments, different report.

## Orchestrator constraints

1. **Matched rigor is non-negotiable.** Every arm runs the identical task
   with **identical acceptance checks**. An arm may not skip or weaken
   verification — a cheap worker that reads less and passes weaker checks is
   a different product, not a cheaper version of the same one. A run that
   weakened its checks is a rigor violation: discard it, do not average it in.
2. **The protocol is pre-registered.** The decision rule below is fixed
   before the first run. Do not adjust thresholds, arms, or the task matrix
   after seeing results — report against the rule as written.
3. **Never report a single run.** Report median + spread per arm per task
   class. A difference smaller than the spread is a null result.
4. **Write results to files.** Per-run records and the final report go to
   files; present only the summary tables and verdict in chat.
5. **Be concise.** Tables and short sentences; no narration of each run.

## Parse Arguments

Arguments: $ARGUMENTS

- `--task-class <trivial|standard|complex>`: Run only one task-matrix class
  (bucket names from `knowledge/task-size-classifier.md`). Default: all three.
- `--runs <n>`: Runs per arm per task class (default: 5). Fewer than 5 makes
  the result **exploratory, not decidable** — say so in the report and do not
  apply the decision rule to it.
- `--dry-run`: Print the run plan — interleaved schedule, selected fixtures,
  each arm's effective native model/reasoning configuration, and a labelled
  cost estimate when verified rates are supplied, without dispatching anything.

## Arms (3, matched rigor)

| Arm | Configuration |
| --- | --- |
| **A — Solo** | Single session, no subagent dispatch; the session model does all reading and all work itself. |
| **B — Current orchestration** | The dev-team pipeline exactly as shipped. |
| **C — Delegation-only sweep** | Arm B plus the #1093 sweep rule: the orchestrator reads classification-sized probes and delegates bulk reading with scoped briefs per #1092. A cheaper model band requires an explicitly authorised native model configuration; inherited workers alone do not establish the cost-band hypothesis. |

All three arms run the identical task with identical acceptance checks (the
fixture's eval assertions). See constraint 1: unequal rigor invalidates the
run.

## Task matrix

Sample across the `knowledge/task-size-classifier.md` buckets
(`trivial | standard | complex`) — one task class per bucket:

| Class | Bucket | Example | Expectation |
| --- | --- | --- | --- |
| Small single-file | `trivial` | One-file bug fix from an eval fixture | Expected **worst case** for delegation |
| Medium few-file | `standard` | Feature slice touching 3–5 files | Near the predicted crossover |
| Large sweep-heavy | `complex` | `dev-team:code-review` over a 20+ file diff; repo-wide audit | Expected **best case** for delegation |

Reuse existing `dev-team:agent-eval` fixtures under `evals/fixtures/` wherever
possible; add fixtures only where a class has none.

### Speculative dispatch case (#2273)

This case compares three candidates with one on a `complex` step.
It measures whether the extra candidates earn their cost.

- **Class.** `complex` only. The fixture is a plan fixture with one `complex`
  step and its eval assertions under `evals/fixtures/`. Add it when the case
  first runs (none exists). Run that step with `dev-team:build`.
- **Pilot.** Run `dev-team:build --candidates 1` once on the fixture step. Step cost
  is the cost-meter delta across the step: `cost_meter.py report` before the
  step and after its checkpoint passes. Set the cap at 5× the pilot's step
  cost. Exclude the pilot from the runs.
- **Arms.** Two variants of Arm B, named by candidate count: N = 1
  (`--candidates 1`) and N = 3 (`--candidates 3 --max-cost-usd <cap>`).
- **Repetitions.** The ≥ 5 runs (`--runs`), interleaved order (1, 3, 1, 3,
  …), median + spread, and model-pinning rules apply unchanged. See
  [Repetitions and isolation](#repetitions-and-isolation). Runs execute one
  at a time; no run overlaps another run or the pilot.
- **Metrics.** Use the Metrics table plus the `Speculative dispatch` rows of
  the plan's `## Plan Review Summary`. Those rows give the kept candidate's
  rank inputs and the `Cost (USD)` column. Screening spend is all step cost
  outside the cap: suite runs, screening, and the winner's inline checkpoint.
  It equals the run's measured step cost − the sum of the `Cost (USD)`
  column.
- **Pre-registered rule.** N = 3 earns its cost only when both conditions
  hold:
  - Its acceptance pass rate (the Quality metric) exceeds N = 1's by at
    least 20 points. A difference of exactly 20 points at five runs
    is inconclusive; see Noise and ties.
  - Its median step cost is at most 3× N = 1's median step cost, plus the
    median screening spend of the N = 3 runs.
- **Noise and ties.** A difference under 20 points is noise at five runs. At
  five runs, a difference of exactly 20 points (one run) is inconclusive.
  Extend the case to 10 runs, then apply the rule as written.
- **If the rule fails.** The report states that N = 1 is retained. A
  follow-up PR updates the experimental note of the `--candidates` bullet
  (`skills/build/SKILL.md`, Parse Arguments) with the result.
- **Report.** Name one subsection `Speculative dispatch` under **Per-class
  results**.

## Repetitions and isolation

- **≥5 runs per arm per task class** (see `--runs`). Report median + spread
  (min/max or IQR) — never a single run. A difference smaller than the spread
  is a null result.
- **Isolation via `dev-team:headless-run`**: each run dispatches through
  `agent_runner.py run` with a fresh native session and an isolated fixture
  worktree. Never resume a previous arm. Retain the user's normal HOME,
  credentials, configuration, approvals and hook trust. Record shared
  configuration and cache effects as limits; do not claim a clean user profile.
- **Cache parity: interleave arm order** — A, B, C, A, B, C, … Never batch
  all runs of one arm together; batching gives later arms warmer caches.
- **Model pinning:** record native model IDs and reasoning configuration when
  observable, plus role prompt and pack fingerprints. All arms use the same
  authorised configuration for corresponding roles. Do not translate Claude
  aliases into guessed Codex models. If configuration cannot be observed or
  pinned, declare that limit; a model-controlled verdict is unavailable. Abort
  and restart if any controlled input changes mid-run.

## Metrics (instrument named per metric)

| Metric | Instrument |
| --- | --- |
| Dollar cost & tokens by model/thread | `python3 ${ADT_COMPONENT_ROOT}/hooks/lib/cost_meter.py report --transcript <path>` |
| Tokens moved to low band (mechanism check) | The cost meter's `by_model` / `by_thread` split from the same report |
| Quality | The fixture's eval assertions — identical across arms |
| Rework | Fix-loop iterations; `.codex/metrics/review-value.jsonl` where review checkpoints ran |
| Wall-clock | Harness transcript timestamps |

### Mechanism check (mandatory)

Arm C's cost reduction must be produced by the claimed mechanism. If Arm C's
cost drops but reading tokens did **not** shift to low-band subagent threads
(the cost meter's `by_model`/`by_thread` split shows the movement), treat the
result as a **rigor violation, not a win** — the savings came from reading
less, not from delegating the reading.

## Decision rule (pre-registered — fixed before the first run)

Apply per task class:

1. **Adopt C over B** only if **all three** hold:
   - median cost reduction ≥ 25%;
   - no quality regression — every run passes the fixture's acceptance
     checks;
   - the mechanism check passes.
2. **Retain B over A** only if B beats A on cost **or** quality. If A
   dominates B on a class, **report it** — that finding feeds
   `dev-team:harness-audit` — do not suppress it.
3. **Crossover output:** report the task-size threshold below which A/B
   beats C. That number feeds the #1093 sweep rule.
4. **Speculative dispatch case:** apply the rule in
   [Speculative dispatch case (#2273)](#speculative-dispatch-case-2273).

## Threats to validity

Each of these must be explicitly addressed in the report — not silently
skipped:

1. **Unmatched rigor** — an arm passed weaker checks; the comparison is void.
2. **Fixed-overhead asymmetry** — orchestration pays a constant dispatch tax
   that dominates small tasks and vanishes on large ones.
3. **Cache warmth** — runs batched by arm give later arms warmer caches;
   interleaving (above) is the control, state whether it held.
4. **Model drift** — a dispatched agent's native model/reasoning configuration or an underlying model changed
   mid-experiment; the abort/restart rule (above) is the control.
5. **Fixture overfitting** — the crossover threshold generalizes only as far
   as the task matrix; say so wherever the threshold is quoted.

## Report

Write the report to `.dev-team-reports/orchestration-benchmark-<date>.md`.

For the header block and closing Provenance section, follow
`knowledge/report-template.md`; the sections below are this skill's own
body.

Body sections, in order:

1. **Per-class results** — one table per task class: median + spread per arm
   for each metric (cost, tokens by band, quality pass rate, rework,
   wall-clock).
   The speculative dispatch case adds one `Speculative dispatch` subsection
   here.
2. **Crossover threshold** — the task-size threshold below which A/B beats
   C, with the fixture-overfitting caveat attached.
3. **Decision-rule outcomes** — per class: adopt/retain verdicts against the
   pre-registered rule, including the mechanism-check result.
   The speculative dispatch case's earn/retain verdict goes in its Per-class
   `Speculative dispatch` subsection.
4. **Threats to validity** — all five items above, each with how this run
   addressed it.
5. **Run log** — each agent's effective native model/reasoning configuration,
   role fingerprint, exact observable model IDs and the interleaved schedule,
   discarded runs and why.

## Relationship to other tooling

- `dev-team:benchmark` is **runtime-performance-only** (web pages); this skill
  measures **orchestration value**. They share nothing but the name shape.
- `dev-team:headless-run` is the isolation mechanism for every dispatched run;
  `dev-team:agent-eval` fixtures supply the tasks and acceptance checks;
  `dev-team:cost-report` and `hooks/lib/cost_meter.py` are the cost instruments;
  the effective native model configuration is the model-pinning source of
  truth; `dev-team:harness-audit` consumes any "A dominates B" finding.
- **Instrumentation flip belongs to the run, not to this skill.** After the
  first full documented protocol run (#1099), the instrumentation list in
  `plugins/dev-team/AGENTS.md` moves "efficiency gains" from *Not yet* to
  *Instrumented*, naming this skill as the instrument. Shipping this skill
  does not perform that flip.
