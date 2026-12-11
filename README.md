**Latest release: v0.8.3.** Adds an explicitly authorised `budget extend` command for an active run that has exhausted its revision allowance in `verifying`. It permits exactly one additional cycle, up to the existing maximum of five, after checking the expected run, budget, cycle, finished source, base and branch and rejecting running checks. It records the decision while preserving the run and its evidence. Normal plan amendments still require fresh bindings, selected reviews and approval. Installing this version does not extend a run or resume application work. See the command and requirements in `skills/agentic-dev-team/references/adaptive-policy.md` and the executed validation record in `PACKAGING-VALIDATION.json`.

**Release v0.8.2.** Minimal coordinator hotfix for a blocked approved implementation amendment: permit guarded `plan-review` -> `plan-review` re-amendment when implementation already exists and the frozen source snapshot is unchanged. Preserve base/branch/scope/revision caps, invalidate stale evidence, require fresh native plan reviews and human approval. No application repository, existing local ledger, PR or deployment is modified. Includes synthetic and disposable-Git CLI regression tests. The v0.8.1 adaptive policy, scoped file amendments, independent review, native PR gate, security assessment and test-improvement workflows remain unchanged.

**Release v0.8.1.** Focused on field-tested efficiency and reliability defects from the Opia Storage and Organisation PHP upgrades: exact-file in-place plan amendments with fresh human approval/reviews (no replacement run), a direct independent quality gate role instead of the upstream quality-reviewer orchestrator, bounded ledger-lock waits, schema-2 impact-based classification distinguishing existing from affected contracts, and approved external immutable PR policies for opaque Docker/Python check wrappers. External files may be SHA-bound through `bound_inputs` and checks still execute via the native pre-PR gate. Existing v0.8.0 schema-1 assessments and default preflight discovery fingerprints are preserved. New tests cover each failure mode and receipt revalidation. No change to application repositories or automatic publication. See `skills/agentic-dev-team/references/adaptive-policy.md` and `references/workflows/dev-team/pr.md`.

**Latest release: v0.8.0.** Adds a deterministic adaptive orchestration policy (`adt_policy.py`) to the existing evidence-bound Codex coordinator. Codex supplies source-cited discovery facts; the versioned policy selects a Fast, Standard or Assured profile, reviewer roles and risk-specific challenges. The policy decision and discovery file are hashed, challenged and revalidated at readiness. Plan reviews on new adaptive/amended runs require a fresh plan token. `adt_flow.py` now supports an explicit bounded `build repair` transition after a failed check and `plan amend` for reviewed, separately approved scope amendments; all old checks/reviews become historical rather than reusable PASS. Review-driven changes can enter rework after the first current valid changes verdict. `status` reports observed check/wall durations with honest attribution limits. The original Claude complexity scaling is preserved and made executable; unnecessary UX/parallelization reviewers are not selected for unrelated risk. The false-positive PHP/Node bootstrap heuristic is disabled for Codex. **v0.7.2 receipt schema compatibility is retained**, with fixed legacy reviewer requirements for runs that supplied no assessment. No automatic host-agent activation, cloud validation, PR publication or deployment is added. See `skills/agentic-dev-team/references/adaptive-policy.md`.

**Latest release: v0.7.2.** Both `adt_flow.py` and the legacy `adt_delivery.py` now revalidate approved plan/reviewer evidence after PASS, bind exact check commands before plan approval, and require fresh revision-specific review reports. The recommended `adt_flow.py` coordinator additionally provides mandatory check-set receipts bound to source and directly invoked tools, scoped single-writer revisions, plan design/acceptance reviews and new post-write spec/quality reviews. Legacy delivery state is isolated and upgraded to receipt schema 2. Previous schema-1 evidence is not trusted; its state may be explicitly archived before starting a new run. See `skills/agentic-dev-team/references/engineering-flow.md`. CI integration remains deferred.

# Agentic Dev Team for ChatGPT and Codex

**Version 0.6.1:** Hardens the native lifecycle handlers without claiming automatic hook activation. `adt_lifecycle.py doctor` reports plugin-declared hooks versus observed hook-shaped payloads, with Codex trust/host activation explicitly unverified. Audit segments rotate at 2 MiB with counters for discarded history; a failed audit write generates a warning. `status --limit/--offset` paginates all retained events and retains older agent IDs beyond the previous 100-row window. Hook Python commands use `-B`. The native agent CLI identifies outdated v0.5 managed profiles and offers explicit `--upgrade-managed` preview/apply, never overwriting user edits. Dispatch can require a linked worktree, and `check-worktree` validates the executing agent's reported cwd and HEAD. It cannot authenticate subagent identity or change the host's cwd for it. No CI integration.

**Version 0.5.0:** Adds opt-in native Codex custom-agent registration and a
scope-bound dispatch planner for the existing 62 specialist roles. It generates
valid, namespaced TOML profiles, previews changes by default, detects conflicts,
protects operator edits and allows controlled upgrades only of intact managed
files. Planning separates implementation and independent review waves. The
actual Codex host must spawn and return native agent identities; exported files
and plans alone do not establish execution or independence. The v0.4 PR gate
remains in place and CI integration remains deferred.

**Version 0.4.0:** Adds an explicitly authorised PR creation path that consumes the
v0.3.2 native preflight gate. The new `adt_pr.py create` command refuses missing
or failed checks/reviews, stale files or tool receipts, unpushed candidates,
moved PR target heads and duplicate PRs. It binds operations to the configured
GitHub remote repository, verifies the created PR and records the result. No
auto-push, auto-merge or deployment. No GitHub Actions/CI or branch-protection
integration is included in this release.


Version 0.3.2 hardened check-command discovery in the executable **read-only pre-PR check-only gate** added in v0.3.0 to the
v0.2.1 single-plugin package. The existing 120 workflow routes and 62 specialist
roles remain. The check-only command runs actual detected PHP/Composer and
Node scripts, requires an explicit base and pinned candidate, records results
and requires two independent reviewer attestations before reporting PASS.

Changes in v0.3.1: Composer fallback tools respect `config.vendor-dir`
(including `src/vendor`); native and coordinator gates reject substituted
commands, stale ignored executable/script files and missing per-attempt tool
receipts; optional failures are explicitly reported; check logs use owner-only
permissions. The package's checks are not a full deployment environment or
supply-chain attestation. Existing v0.3.0 preflight runs must be restarted.

Changes in v0.3.2: PHPStan check discovery now resolves full CLI arguments from
reviewed Composer scripts, uniquely extractable literal CI commands, or local
PHPStan configuration and Composer autoload paths. It preserves available CI
memory/config/autoload options and rejects pathless analysis. CI-only coding
standard wrappers, conflicting commands, shell expressions and absent tools
remain INCOMPLETE until an approved executable check is configured. A
required independent review requesting changes produces FAIL even if another
required check cannot execute. Existing v0.3.1 gate evidence does not validate
the new discovery; create a fresh run for the target commit.


**v0.7.1 workflow example:**

```bash
python3 -B skills/agentic-dev-team/scripts/adt_flow.py --repo /path/to/worktree start \
  --goal "One reviewed feature" --base <base-SHA> --expected-head <feature-HEAD-SHA> \
  --check test --allow 'src/**' --allow 'tests/**'
python3 -B skills/agentic-dev-team/scripts/adt_flow.py --repo /path/to/worktree plan submit --file /path/to/plan.md
python3 -B skills/agentic-dev-team/scripts/adt_flow.py --repo /path/to/worktree dispatch --stage plan
```

Run two actual independent plan challengers, record their observed IDs/reports and attest operator acceptance before starting a single writing agent. After writing, execute all configured checks **through the coordinator** and seal fresh receipts before dispatching the final spec and quality reviewers. A changes verdict starts a bounded revision, not an automatic fix. Final PASS is a local engineering result, never GitHub PR approval. `adt_flow.py` never writes source or spawns a model. The old `adt_delivery.py` remains for compatibility and should not be mixed with it.

**Native agent setup (optional, local Codex only)**:

```bash
python3 skills/agentic-dev-team/scripts/adt_agents.py register --scope personal --preset pre-pr
python3 skills/agentic-dev-team/scripts/adt_agents.py register --scope personal --preset pre-pr --apply
python3 skills/agentic-dev-team/scripts/adt_agents.py verify --scope personal --preset pre-pr
python3 skills/agentic-dev-team/scripts/adt_agents.py plan --workflow pre-pr --repo /path/to/repo \
  --base <recorded-base-SHA> --head <candidate-SHA> --goal "Review PHP/Node upgrade"
```

Restart Codex if necessary, request two real native subagents and inspect their
threads before recording review IDs. No registration happens automatically when
the ChatGPT plugin is saved; the `register` command requires an explicit `--apply`.
See `skills/agentic-dev-team/references/native-agents.md` for limits and presets.

**Start in Codex**: Select Agentic Dev Team, open the target repository and say:

> Use dev-team:pr --check-only on this branch against the recorded base SHA.
> Verify PHP/Node migration compatibility, tests, static analysis, CI and
> runtime/container consistency. Report findings and gaps. Do not create a PR.

Direct CLI for a local Codex environment with Python 3.10+, Git and project tools:

```bash
python3 skills/agentic-dev-team/scripts/adt_pr.py --repo /path/to/repo discover --base <base-SHA> --expected-head <head-SHA>
python3 skills/agentic-dev-team/scripts/adt_pr.py --repo /path/to/repo check-only --base <base-SHA> --expected-head <head-SHA>
```

Once PASS, and only when explicitly asked to create the PR, prepare an approved
PR title and body file, then run:

```bash
python3 skills/agentic-dev-team/scripts/adt_pr.py --repo /path/to/repo create \
  --target-base master --expected-head <candidate-head-SHA> \
  --title "Upgrade compatibility" --body-file /tmp/approved-pr.md --draft
```

To test the publication prerequisites safely, append `--verify-only` to the
`create` command; it checks the gate, pushed head, target base and existing
PRs without publishing anything. Do not use `gh pr create --dry-run`, which
may still push changes.

This succeeds only when the local and pushed candidate HEADs match and the
selected remote target branch is at the exact reviewed baseline SHA. A review
against an older historical `master` snapshot cannot approve a PR into a newer
`master`. A draft PR is optional; no auto-merge is ever performed. A successful
creation is verified with `gh pr view` and its URL is returned. Tests only use a
fake GitHub CLI and local Git bare remotes; no live PR was created here.

The first check-only invocation normally reports INCOMPLETE until real
independent correctness and delivery reviewers have completed and recorded
reports. Run again with `check-only --resume` to assess the final gate.
See `skills/agentic-dev-team/references/workflows/dev-team/pr.md` for the
full instructions, optional project check policy and review-record commands.

**Safety and limits**: check-only does not install dependencies, create PRs,
push, merge, publish images or deploy. Test/build commands themselves can have
side effects, so inspect them and use isolated fixtures. The create command explicitly performs a GH write only when authorised. Local command hooks
require supported Codex installation and trust. A stored skill does not
activate hooks in a hosted session; repository CI and branch protection remain
necessary for hard enforcement. Review identities are caller-attested, not
cryptographically verified. Not all 120 workflows have been end-to-end tested.

The package keeps one root plugin manifest. The original source code is
attributed to bdfinst/agentic-dev-team commit
`b60821654a4396b0dc927706d82fde2eebbcb2c4` under the bundled MIT licence.

## v0.6.1 lifecycle hook diagnostics

An active workflow run can now provide bounded native Codex event observations via
`PostToolUse`, `PreCompact`, `PostCompact`, `SubagentStart`, `SubagentStop`,
`Stop` and `SessionEnd`. Use the existing PreToolUse guard for local command checks.
Inspect the plugin hooks and their trust status in Codex Desktop before enabling
them. After a plugin update, changed hooks may require renewed trust.

```bash
python3 skills/agentic-dev-team/scripts/adt_lifecycle.py --repo /path/to/repo status
```

This output includes `hooks_trusted: not_determined`. Neither an installed plugin
nor a synthetic hook event proves actual host activation. Observed subagent IDs
are not automatic independent-review receipts. The original session-start auto
update helper is now explicit-only. See `skills/agentic-dev-team/references/lifecycle-hooks.md`
and `hook-parity-matrix.md` for precise coverage and remaining source differences.

No repository CI integration is included.

### v0.6.1 safe upgrade and diagnostics

```bash
python3 -B skills/agentic-dev-team/scripts/adt_lifecycle.py --repo /path/to/repo doctor
python3 -B skills/agentic-dev-team/scripts/adt_lifecycle.py --repo /path/to/repo status --limit 100 --offset 0
python3 -B skills/agentic-dev-team/scripts/adt_agents.py verify --scope personal --preset pre-pr
python3 -B skills/agentic-dev-team/scripts/adt_agents.py register --scope personal --preset pre-pr --upgrade-managed
# Only after reviewing the preview and authorising local writes:
python3 -B skills/agentic-dev-team/scripts/adt_agents.py register --scope personal --preset pre-pr --upgrade-managed --apply
```

The plugin does not install/update personal agents by itself. Check `/hooks` and approve changed hook commands in the actual Codex host. Hook-manifest presence, synthetic event playback and local script execution are not proof of host invocation. The PR gate remains independent of lifecycle events.

## v0.7.0: Plan → build → review coordination

A new explicit, local delivery state machine in `adt_delivery.py` binds a plan, independent plan critics, an approval note, one writer, post-write checks, two independent post-write reviews, and revision cycles to recorded snapshots. Six initial disposable-Git tests pass. No host agent spawning, automatic human approval, PR publication or CI integration is introduced. End-to-end named native agent execution and broad workflow parity remain unverified.
