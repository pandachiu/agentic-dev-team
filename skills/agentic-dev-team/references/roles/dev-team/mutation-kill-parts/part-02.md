# dev-team:mutation-kill, procedure part 2


```
python3 mutation_baseline_reuse.py mark-consumed --file <path> \
  --capture-commit <capture-sha> \
  --tracking <abs-tracking-path>
```

**`<abs-tracking-path>` above must be the main checkout's absolute path** —
not `StrykerOutput/mutation-kill-baseline-consumption.json` relative to the
current `--concurrency` worktree's own cwd. The same applies to
`<abs-baseline-report-path>`, the `--report` value fed to Round 1's seed when
`eligible: true`: it must be the main checkout's absolute path to
`StrykerOutput/baseline/reports/mutation-report.json`, not a worktree-relative
one. `mark-consumed` calls from concurrent worktrees are now
interprocess-locked (via `atomic_state.locked_state(strict=True)`) and safe
to run without agent-side serialization — but only across *different* files:
the lock protects the tracking file's write integrity, not double-resolve of
the same file from two workers concurrently, so each file must still be
assigned to exactly one worker per run.

**Check its `success` field.** On `success: false`, print an operator-visible
warning naming the file and the `error` reason before continuing to the next
file — a `mark-consumed` failure is never silently absorbed into a
successful-looking summary.

Once the `--all` run concludes, print the run-level summary:

```
baseline: seeded N, ran-fresh M, mark-failed K
```

`seeded` counts baseline-seeded files, `ran-fresh` counts every file whose
Round 1 ran fresh (no baseline present, or ineligible), and `mark-failed`
tallies the `mark-consumed` warnings above.

## Pre-loop feasibility gate (xunit.v3 shim-first)

On **xunit.v3** the loop is viable only through the v2 shim, because it re-runs mutation every round and that is affordable only with **per-test** coverage. Prove per-test capture works before entering — measured, not assumed. Plain xunit.v2 / other stacks skip this gate. Steps: (1) run [`xunit_v3_feature_detector.py --json`](../../../../assets/plugins/dev-team/skills/mutation-testing/scripts/xunit_v3_feature_detector.py) and feed its output straight into the arbiter (`--v3-findings-json`) — the arbiter, not you, assembles the **always-ask** operator gate (#1160/#1791) from it; (2) build the shim and run **one timed one-file probe** under `coverage-analysis: perTest`, scanning its output for the #1157 capture-failure signal; (3) arbitrate with [`mutation_feasibility_gate.py`](../../../../assets/plugins/dev-team/skills/mutation-testing/scripts/mutation_feasibility_gate.py) (`--probe-seconds --scope-files [--project] --v3-findings-json [--capture-failed] [--shim-declined]`). **`--v3-findings-json` is effectively required here** (#1870): every call into this gate is already on an xunit.v3 project by this section's own convention, so omitting it forces `ask-operator` instead of silently entering the loop — always run step (1) before step (3). **`enter-loop`** → proceed to the scripted loop.

**When the arbiter returns `ask-operator` with a `question` payload, present it — do not summarise it away.** Its `question_text` is ready to read out: what is blocking (per construct, per file, with coverage impact) plus the four options — **port**, **exclude**, **skip**, **degrade** — each with its tradeoff. The operator picks; you never pick for them, and in particular never take `degrade` on their behalf because it looks cheap. Pass `--shim-declined` only *after* the operator has actually chosen `degrade`. The same gate is enforced independently by the `stryker_xunit_shim_guard.py` PreToolUse hook, which blocks `dotnet-stryker` against that project until the choice is recorded — see the [stryker-xunit-v2-shim skill](../../../workflows/dev-team/stryker-xunit-v2-shim.md), Step 1a.

**`degrade` is unconditional only for the two hard blockers.** A declined shim (#1160) or a failed per-test capture probe (#1157) — alone or together — make the loop infeasible regardless of timing, so neither ever asks: run a single advisory `dev-team:mutation-testing` pass with `coverage-analysis: off` and record the waiver verbatim: *"mutant-kill loop not feasible on this suite (xunit.v3); ran single-pass advisory instead."*

**`ask-operator` is a distinct, third outcome for the budget-only case — a slow estimate is not a hard blocker.** When the shim wasn't declined and capture didn't fail, but the probe-derived round estimate (`probe_seconds × scope files`) exceeds the configured wall-clock budget, do not auto-degrade — ask the operator. Present the confirmation prompt with:

- the estimated round duration and the budget, both in **human-readable** form (e.g. "≈42 min" vs. "30 min budget") — never raw seconds;
- the scope-file count and the per-file probe seconds the estimate was derived from;
- each choice's concrete consequence: **"proceed anyway"** re-enters the loop for this invocation at the slower pace; **"degrade"** produces a single advisory pass (score only — no mutants killed, no commits this run) and follows the same waiver-recording path as the hard-blocker case above.

Echo back which path you are taking — proceeding at the slower pace, or degrading to a single advisory pass — before acting on the operator's answer. A reply matching neither documented choice is **re-asked** with the same two choices restated; never default or guess at an off-script answer. In a non-interactive session (no usable TTY / no operator available), default to `degrade` — the reversible, cheap choice — and log the auto-decision the same way the repo's other non-interactive defaults are logged (state it plainly in run output, not only recorded to a file).

**Never grind for hours; never fabricate a score.**

## The loop is scripted — invoke it, don't re-run its steps by hand

`mutation_kill_loop.run_for_file` drives the per-file loop deterministically:
scoped Stryker run (through the wrapper) → `mutation_report.py` scoring → survivor
check → **your** generation hook → guarded insertion → build → scoped test → commit
on green. You supply the `generate` callable and read its per-round log; the loop
owns everything mechanical:

- **Duplicate detection.** Before inserting, the loop extracts every test-method
  name from the existing file and the generated block; if any name collides it
  logs a warning and **stops the round without inserting** — it never renames or
  corrupts the file. Stop cleanly.
- **Guarded insertion.** New methods go before the test class's closing brace. The
  heuristic supports conventional block-namespace, 4-space-indented C#; for a
  file-scoped namespace or non-standard indentation it **refuses** rather than
  append into a structurally wrong location (broader C# styles are a documented
  limitation).
- **Verify + revert.** The loop builds, then runs the scoped test class. If the
  build or the scoped test run fails after insertion it reverts
  (`git checkout -- <test-file>`), logs the failure, and stops the file — never
  leaving a broken or non-compiling test file behind. A commit failure gets the
  matching **unstage + restore** revert (`git reset -q HEAD -- <test-file>` then
  `git checkout -- <test-file>`), because `git add` already staged the file before
  the commit attempt failed — a plain checkout alone would restore from that
  still-staged, still-mutated index, not HEAD. **A revert that itself fails (after
  any of these three failure kinds) is fatal**, not silently absorbed: the loop
  raises and aborts the file rather than continuing with the working tree in an
  unknown state (#1598).
- **No-improvement exit.** A round whose `survivor_count >= prev_survivor_count` does not
  reduce survivors, so the loop stops that file. This mandatory exit is what keeps
  the loop from looping forever chasing the same survivors — never loop
  indefinitely.

Commits carry a structured message citing round number, method count, and survivor
count. `--report` seeds round 1 from an existing report instead of a fresh
scoped run — manually via the flag, or automatically via [baseline
reuse](#baseline-reuse-for-round-1-all---concurrency-values) above.

## Per-language translation

The loop's C# path is scripted; the table below is the generation + verification
contract per language.

| Language | Tool | Per-test flag | Test shape | Build verify | Test verify |
| --- | --- | --- | --- | --- | --- |
| JS/TS | Stryker | `coverageAnalysis: "perTest"` | `test('…', async () => { … })` (Vitest/Jest) | `npm run build` (if present) | `npm test -- --testPathPattern=<file>` |
| Java | pitest | `withHistory` | `@Test void …()` (JUnit 5) | `mvn compile -pl <mod> -q` | `mvn test -pl <mod> -Dtest=<class>` |
| C# | Stryker.NET | `coverage-analysis: perTest` | `[Fact]` (xUnit) / `[Test]` (NUnit) | `dotnet build <proj> --nologo` | `dotnet test <proj> --filter FullyQualifiedName~<class>` |
| Go | go-mutesting | (advisory; no per-test analysis) | `func Test…(t *testing.T)` | `go build ./…` | `go test -run Test… ./…` |
| Python | mutmut | (none — no per-test coverage analysis; mutmut always runs the full scoped test command per mutant) | `def test_…():` (pytest, flat top-level function) | `python3 -m py_compile <file>` | `python3 -m pytest <file> -q` |

### Per-language prompt rules (for the generation call)

- **JS/TS** — match the existing `describe`/`it`/`test` nesting; use the project's assertion library (Jest/Vitest `expect`, Chai `.should`); add no new imports unless already present in the test file.
- **Java** — match `@Test` + the assertion library in the file (AssertJ / JUnit / Hamcrest); match the fixture lifecycle (JUnit 5 / TestNG); no new `import` for already-imported classes.
- **C#** — match `[Fact]`/`[Test]`; reuse the file's assertion library (FluentAssertions / AwesomeAssertions / NUnit `Assert`), mock library (Moq / NSubstitute), and fixture pattern (AutoFixture / builder).
- **Go** — prefer table-driven tests; use `testify/assert` if already present, else stdlib `t.Errorf`; add no new package imports without checking `go.mod`.
- **Python** — match the existing file's plain `assert` style (or `pytest.approx`/`pytest.raises`/`monkeypatch` when already used); flat top-level `def test_*():` functions only — no class wrapper (`mutation_kill_loop_python.py`'s insertion heuristic appends at end-of-file and refuses on a class-based test file); no new imports unless already present.

## Structurally unkillable files

When a file's remaining survivors are structural guards (null-checks, precondition
throws, builder guards) killable only by passing invalid input directly to the
constructor/method — and the available test surface (e.g. HTTP-layer tests) cannot
reach them — **exclude the file from the mutation denominator** rather than
manufacturing a falsely high score. This is your judgment, not the loop's. Record
the exclusion in this format:

```
EXCLUDED <file> — <reason>: surviving mutations are structural guards reachable
only by direct invalid-input invocation; available test surface is <surface>.
```

### Structurally untestable WITHOUT refactoring

Three patterns are unkillable by the test suite as it stands — do not spend
rounds attacking them. Log each as technical debt using the `EXCLUDED` format
above and move on.

1. **`#if DEBUG` / `#if RELEASE` compilation blocks.** The code under test
   doesn't exist in the test build; mutations live in Release-only code while
   the test suite always hits the Debug path.

   ```
   EXCLUDED <file>::<method> — #if DEBUG block; mutations are Release-only
   ```

2. **Service-locator pattern (`HttpContext.RequestServices.GetService<T>()`).**
   Cannot inject mocks without constructing a full `IServiceProvider` per test.
   Kills require refactoring to constructor injection.

   ```
   EXCLUDED <file> — service-locator pattern; requires refactor to
     constructor injection before mutations become testable
   ```

3. **Pure DI registration (`services.AddX()`, `builder.Services.AddX()`).**
   The test host's `TestStartup` / `TestServer` overrides the real DI
   container, so removing a real registration is invisible to any test using
   test doubles. Exclude the whole file from the `mutate` glob.

   ```
   EXCLUDED <file> — pure DI registration; TestStartup overrides the
     container so mutations are unobservable to the test surface
   ```

Never spend rounds trying to kill these — they inflate the round count and
produce zero kills.

## Convergence history across --all invocations

After each file's per-file loop concludes during an `--all` run, write or update
one entry for that file in `StrykerOutput/mutation-kill-convergence.json` (in the
target repo, alongside the other `StrykerOutput/` artifacts):

```json
{ "file": "<path>", "status": "converged", "reason": null, "commit": "<sha>" }
```

Entry shape: `file` (path, matches the mutate-glob entry), `status`
(`"converged"` or `"excluded"`), `reason` (string for `"excluded"`, `null` for
`"converged"`), `commit` (the SHA of `HEAD` at the moment the entry is written).

Two write triggers, each tied to an existing point in the loop:

- **Converged** — the loop's `survivors == 0` exit writes or updates the file's entry with `status: "converged"`, `reason: null`, and the current commit SHA. On JS/TS with `--skip-static-mutants` active, this reads the unfiltered report count, never the generation-filtered list — see [Static-mutant skip](../../../../assets/plugins/dev-team/skills/mutation-testing/references/languages/javascript-stryker.md#static-mutant-skip-skip-static-mutants).
- **Excluded** — a confirmed [infrastructure exclusion](#infrastructure-exclusion-detection-before-the-loop-starts)
  or [structurally-unkillable exclusion](#structurally-unkillable-files) writes
  or updates the file's entry with `status: "excluded"`, the same `reason` text
  used in the `EXCLUDED <file> — <reason>` log line, and the current commit SHA.

### Reading convergence history: staleness check and glob-shrinking

On a fresh `--all` invocation, read `StrykerOutput/mutation-kill-convergence.json`
**before the baseline scan** (before [infrastructure exclusion
detection](#infrastructure-exclusion-detection-before-the-loop-starts) runs). For
each entry, compare its recorded `commit` against the file's current
last-commit SHA (`git log -1 --format=%H -- <file>`):

- **Still valid** (recorded `commit` == current last-commit SHA) — this holds
  **identically for both `"converged"` and `"excluded"` entries**, regardless of
  status: append `"!<file>"` to the baseline `--mutate` glob and skip the file in
  the per-file loop entirely. Log one of:

  ```
  SKIPPED <file> — already converged at <sha>
  SKIPPED <file> — excluded: <reason>
  ```

  (matching the existing `EXCLUDED <file> — <reason>` file-first log convention).
  Only the log-line wording differs between the two statuses — the glob-shrinking
  and skip behavior are identical.
- **Stale** (recorded `commit` != current last-commit SHA) — the file changed
  since it was recorded. Drop the stale entry and include the file in scope as
  normal, exactly as if no entry existed.

Once the baseline scan completes, print a run-level summary:

```
convergence: skipped N (already converged/excluded), testing M
```

This mirrors the existing `mutation-history.json` reuse rule in
[`quality-targets-converge/SKILL.md`](../../../workflows/dev-team/quality-targets-converge.md),
which requires the analogous summary line for
the same reason: without that line, the reuse rule is invisible and the operator
can't tell whether the convergence-history mechanism actually paid off.

**Distinct from `--since`.** This mechanism is complementary to, not a
replacement for, the existing `--since` incremental-run pattern (see
[`csharp-stryker-net.md`](../../../../assets/plugins/dev-team/skills/mutation-testing/references/languages/csharp-stryker-net.md#incremental-runs-with-since)).
`--since` answers "did this source file change vs. a git ref," which cannot
express "this file's mutant set already converged under `mutation-kill`" — a file
can be unchanged since `main` yet never have been scoped by `mutation-kill` at
all. Both mechanisms can narrow the same shard config's `mutate` glob
simultaneously.

## Tiered mutation-level (Stryker.NET only)

The baseline `--all` scan runs at `--mutation-level Basic`. A file whose
Basic-level rounds reach `survivors == 0` is done — no Standard-level pass, and
no change from today's convergence-history write.

A file whose Basic-level rounds stop via the no-improvement or `--max-rounds`
exit with `survivors > 0` logs:

```
ESCALATING <file> — Standard pass: N survivors remaining after Basic
```

and gets **one** additional pass at `--mutation-level Standard`, scoped via
`--mutate` to just that file only, to surface the pickier operators
(`LinqMutation`, `StringMutation`, etc.) that `Basic` doesn't generate.

If that Standard-level pass itself stops (no-improvement / `--max-rounds`) with
`survivors > 0`, the file is left in scope with **no convergence-history entry**
written — per the [convergence-history write triggers](#convergence-history-across---all-invocations),
only `survivors == 0` or an explicit exclusion writes an entry. The file is
simply re-attempted from Basic on the next `--all` invocation, the same as any
other never-converged file today.

### CompileError trap during escalation

A file that hits the known Standard-level `CompileError` trap during its
escalation pass — the same "[Caching / key-building classes under
`mutation-level: Standard`](../../../../assets/plugins/dev-team/skills/mutation-testing/references/languages/csharp-stryker-net.md#probe-file-selection--c-specific-traps)"
plume documented in `csharp-stryker-net.md` (`LinqMutation`/`StringMutation`
operators generating calls to methods that don't exist, producing 1000+
`CompileError` mutants) — drops back to Basic-only results and logs an
`EXCLUDED` line, not a retry loop:

```
EXCLUDED <file> — Standard-level CompileError trap: LinqMutation/StringMutation
  operators produced non-compiling mutants; retaining Basic-level results
```

### Concurrency cross-reference

The Stryker.NET wrapper's `--stryker-concurrency` flag (env:
`STRYKER_MUTANT_CONCURRENCY`) defaults Stryker's own mutant-testing-process
count to `cores − 2` (`max(1, cpu_count - 2)`) — see
[`csharp-stryker-net.md`](../../../../assets/plugins/dev-team/skills/mutation-testing/references/languages/csharp-stryker-net.md#concurrency-default).
This is a **different dial** from mutation-kill's own `--concurrency` flag
(worktree fan-out, default 1, above), and the difference is what each one
*costs*. `--stryker-concurrency` is genuine **process** concurrency priced in
CPU — which is why `cores − 2` is the right bound for it. `--concurrency` is an
**agent-level actor count** priced in tokens, where cores do not govern.
`--stryker-concurrency` is unrelated to and unchanged by this default.

## Parallelism

With `--all`, files run **sequentially by default** — `--concurrency` defaults
to **1**. Each worktree runs an independent mutation-kill loop, so raising it
raises the concurrent *agent* count, not just CPU load: fan-out never *saves*
tokens, it trades them for wall-clock (#1515) — the same default the build
skill already applies to the same class of decision. Opt in when
wall-clock matters more than spend, bounding `n` by the **token budget** for
the run, not by core count; physical cores − 2 is a machine-capacity ceiling on
top of that budget decision, never the thing that picks `n`. For unattended CI,
`stryker_shard_pipeline.py` provides the compounding-worktree,
forced-`--headless` alternative described above.

### Sub-agent fan-out within a file (`--parallel`)

`--concurrency` fans **files** out across git worktrees. `--parallel <n>` fans
**sub-agents** out **within** a file's Phase-4 survivor set, using the Agent
tool directly — no worktrees, because test-file writes don't conflict with
source-file reads. The two flags are orthogonal, and this fan-out is an
agent-orchestration step (spawning generation sub-agents), not a scripted one.

With `--all --parallel <n>`:

1. Sort files by survivor count (descending); cap at the first `4 × n`
   candidates.
2. Group into `n` batches of up to 4 files each.
3. Spawn `n` sub-agents in parallel via the native agent dispatcher. Each sub-agent reads
   its files' survivor lists from the baseline JSON, clusters them by
   source line (per [above](#target-mutation-types-in-priority-order)),
   and targets mutation types in the priority order within and across
   clusters (String → ObjectInit → Equality → Negate → Conditional →
   Statement).
4. Synthesize results at the barrier; if survivors still exceed the round's
   threshold, repeat with the next batch.

`--parallel` has **no default** — off unless the operator asks, and turning it
on is a wall-clock-for-tokens trade, not a free speedup. Once opted in, the
*ceiling* per batch is **3–4** agents for easy mutation types (String /
Equality / ObjectInit) and **1–2** for hard types (Statement / Block removal) —
an upper bound on what the work tolerates, not a target to run at. Easy types
tolerate more concurrent test edits because each survivor is fixed by an
independent assertion; hard types require code-path additions where two
concurrent edits to the same test class collide.

### Interaction with `--concurrency`

`--concurrency` governs the **outer** worktree fan-out (files × worktrees) and
`--parallel` the **inner** Agent-tool fan-out (sub-agents per Phase-4 batch).
Both default to sequential, so the effective actor count is **1 unless the
operator opts into both**. When both are set it is the product (`concurrency ×
parallel`), every actor an independent agent burning tokens — so the product is
a **token-budget** decision first. Physical cores − 2 remains a machine-capacity
ceiling: fail fast when the product exceeds it rather than oversubscribing.
Passing that check does not make a large product correct, only hostable.
