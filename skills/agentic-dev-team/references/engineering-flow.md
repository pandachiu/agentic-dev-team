# Evidence-bound engineering flow (Codex v0.8.3)

This is the **executable hand-off between `dev-team:plan`, `dev-team:build` and `dev-team:code-review`**. It adds a local, durable state machine without replacing the detailed upstream workflows. It is not a model runner, a code generator, a PR creator, a source-branch gate or a CI status check.

It uses the existing `adt_runtime.py` snapshot/check/report ledger and `adt_agents.py` custom-role definitions. **For new work**, read [adaptive-policy.md](adaptive-policy.md) first and submit a versioned discovery assessment to select only risk-relevant reviewers. The fixed examples below describe the original v0.7.2 compatibility path; role lists for new work are determined by the assessment, not hard-coded. **Host subagents must actually be dispatched by Codex.** A CLI dispatch packet is a proposal, not execution evidence. Every `--agent-id` is caller-attested, not authenticated by the ledger; inspect real native subagent threads and worktree observations. Fallback generic native agents with the exact role instructions are permitted but must be disclosed. Single-agent completion cannot satisfy independent reviews.

## Entrypoint and phases

Resolve `<PACK>` from `SKILL.md`. The CLI works in a **clean, isolated feature-branch worktree**; use `--repo` to avoid acting on the wrong checkout. An active older PR/workflow run must be stopped or completed explicitly rather than overwritten.

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo /path/to/feature-worktree start \
  --goal "One bounded capability" --base <reviewed-base-SHA> \
  --expected-head <initial-candidate-SHA> --check test --check lint \
  --allow 'src/**' --allow 'tests/**'
```

`start` captures the current HEAD and Git raw-file snapshot. A moving base reference is revalidated later. Plan and review artefacts are bounded regular files with SHA-256 bindings; they can live **outside** the source worktree or in a declared project plan path. When a plan is submitted inside the worktree, only that plan may differ from the clean starting snapshot at the planning stage.

### 1. Plan and challenge

Author a plan with user intent, assumptions, scoped files, acceptance criteria, observable negative cases, risk, migration/backwards compatibility and executable checks. Use `dev-team:plan` and its Gherkin/wave planning helpers where suitable; do not claim those checks occurred merely because they appear in the catalogue.

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo . plan submit --file /path/to/plan.md
# Define ALL the required exact argv checks BEFORE either independent plan review.
python3 -B <PACK>/scripts/adt_flow.py --repo . check bind test -- python3 -B -m unittest discover -s tests -v
python3 -B <PACK>/scripts/adt_flow.py --repo . check bind lint -- python3 -B -c 'import ast,pathlib; [ast.parse(p.read_text()) for p in pathlib.Path("src").rglob("*.py")]'
python3 -B <PACK>/scripts/adt_flow.py --repo . dispatch --stage plan
```

Dispatch the **policy-selected independent read-only native agents**. Legacy v0.7.2 flows without an assessment require `dev-team:plan-review-design` and `dev-team:plan-review-acceptance`. Check the actual agent working directories, Git root, and HEAD against the dispatch packet. Provide the plan and the recorded snapshot, then collect real reports. The snapshot is available from `status`.

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo . plan review --role design \
  --agent-id <observed-first-native-ID> --mode independent \
  --report /path/to/design-report.md --snapshot <plan-snapshot-sha256> --verdict pass
python3 -B <PACK>/scripts/adt_flow.py --repo . plan review --role acceptance \
  --agent-id <observed-second-native-ID> --mode independent \
  --report /path/to/acceptance-report.md --snapshot <same-plan-snapshot> --verdict pass
python3 -B <PACK>/scripts/adt_flow.py --repo . plan accept \
  --approval-note "The operator has authorised implementation of this reviewed plan"
```

Use `changes` or `incomplete` when appropriate, not `pass`. After changes to the plan, run `plan submit` again and gather **fresh** independent reviews. The `approval-note` is an operator's attestation, **not** an authenticated human approval or an invitation to broaden the authorised task.

### 2. One writer, then fresh executed checks

Only start the writing phase after the reviewed plan has been accepted. Keep work bounded to approved files; use the original `dev-team:build` test-first and small-batch method. The coordinator **never writes source code**, spawns a model, runs install commands or commits.

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo . dispatch --stage build
python3 -B <PACK>/scripts/adt_flow.py --repo . build start --agent-id <observed-writer-ID>
# Host writing agent implements the plan in the approved worktree.
python3 -B <PACK>/scripts/adt_flow.py --repo . build finish \
  --agent-id <same-observed-writer-ID> --summary "Behaviour and tests implemented"
```

Inspect each check command **before** running it; use the repository's existing scripts/CI conventions and isolated dependencies. Run the actual check **through this coordinator** to obtain its own executed receipt. A successful separate terminal run or a copied CI log does not count.

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo . check run test --timeout 300 \
  -- python3 -B -m unittest discover -s tests -v
python3 -B <PACK>/scripts/adt_flow.py --repo . check run lint --timeout 300 \
  -- python3 -B -m compileall -q src
python3 -B <PACK>/scripts/adt_flow.py --repo . verify seal
```

The commands are examples, not universal defaults. Choose the project's actual checks; do not run arbitrary scripts without inspecting side effects. The `check run` operation rejects any argv that does not exactly match its bound check contract, including replacing a failed test suite with a syntax-only check under the same name. Changing a required check requires a new, reviewed plan/run. The `seal` operation requires all declared checks to pass **against the finished snapshot**, with current log hashes, command/attempt receipts and directly invoked tool-file fingerprints. Missing, failed, stale or mutating checks cannot seal. The flow does not currently attest full transitive dependencies or remote runtimes. Every new flow run uses receipt schema 2; prior schema-1 flow evidence cannot be promoted to PASS. The coordinator revalidates plan and plan-review artefact hashes and check contracts even after the workflow is accepted.

### 3. Review the finished implementation

Once checks seal, generate **new** post-write packets. Do not reuse plan-stage or pre-write reviewer packets. Each review packet includes a fresh cycle-specific token. Require the real reviewer to include the exact line `ADT-Review-Token: <token-from-packet>` in their report; the coordinator hashes the report and rejects old-cycle reports or replacements of a recorded verdict. This is freshness evidence, not a cryptographic attestation of the host agent.

```sh
python3 -B <PACK>/scripts/adt_flow.py --repo . dispatch --stage review
python3 -B <PACK>/scripts/adt_flow.py --repo . review record --role spec \
  --agent-id <observed-spec-agent-ID> --mode independent \
  --report /path/to/spec-report.md --snapshot <sealed-snapshot> --verdict pass
python3 -B <PACK>/scripts/adt_flow.py --repo . review record --role quality \
  --agent-id <observed-quality-agent-ID> --mode independent \
  --report /path/to/quality-report.md --snapshot <sealed-snapshot> --verdict pass
python3 -B <PACK>/scripts/adt_flow.py --repo . review decide
python3 -B <PACK>/scripts/adt_flow.py --repo . status
```

Use the `dev-team:spec-compliance-review` and `dev-team:quality-reviewer` roles. Every selected reviewer must be independent of the writer and the other selected reviewers, on the **same final source snapshot**. If the host lacks distinct native agents, mark the review INCOMPLETE rather than inventing agent IDs.

- **PASS**: plan challenge and acceptance, one bounded writer, real tests and independent reviews all remain current. The run becomes complete. `published: false` always.
- **FAIL**: reviewer requests changes. `review decide` enters `revisions-required` when the required review evidence is present. No automatic edits or fixes happen.
- **INCOMPLETE**: a required review/check is absent, a runtime is unavailable, or evidence/source/tooling is stale. Do not promote it to PASS.

To address review findings, repeat `build start`, `build finish`, fresh `check run`, `verify seal`, new reviewer dispatch and `review decide`. Earlier review/check records cannot be reused for a changed snapshot. The default revision cap is **two additional passes** (configurable from 1 to 5 via `--max-revisions` at `start`); stop and reassess instead of unbounded autonomous retries. For an exhausted active run in `verifying`, v0.8.3 supports a separately authorised `budget extend` of exactly one revision, with pinned current-state checks and an audit record. Follow the full command and guard requirements in [adaptive-policy.md](adaptive-policy.md#explicit-one-cycle-budget-extension-v083). This preserves the current evidence and does not itself approve, amend, repair or execute anything. Changing the approved plan still requires the normal amendment, fresh review and explicit approval.

## Host integration and safety limits

- `dispatch` prepares pinned role packets and never calls the Codex subagent host.
- Native custom-agent TOMLs may be installed separately with `adt_agents.py`; a saved ChatGPT plugin is not a local agent installation. Fallback generic agents need explicit specialist-role injection and real, distinct host IDs.
- `adt_agents.py check-worktree` can detect an unexpected actual cwd/root/HEAD, but cannot force a host agent to inherit a different checkout. Run it **in each agent's own context**.
- Hook trust and invocation are not required for the explicit CLI. v0.6.1 lifecycle integration remains unverified in Codex Desktop.
- Operator and agent identities in the local ledger are **not cryptographically authenticated**. Reports and check receipts are hashed; source changes invalidate verification. This is a cooperative workflow, not a sandbox/security boundary.
- `adt_flow.py` is **not** `adt_pr.py`; a completed engineering flow does not authorise PR creation, publishing, merging or deploying. Run a fresh appropriate PR preflight for PR readiness. CI integration remains deferred.
- Do not claim full parity for all 120 mapped workflows because this bounded `plan → build → review` scenario passes. Verify additional stacks/variants separately.

## v0.8.1 reviewed single-file amendments

`plan amend --file <reviewed-plan> --assessment <fresh-assessment> --reason <reason> --allow src/path/ExactFile.php` permits a **precisely named** file addition to a scoped run, not wildcard/directory grants. The old plan approval, check receipts and post-write reviews are archived as historical and cannot satisfy the new plan, even if unaffected commands could theoretically be reused. A new plan review token, selected independent reviewers and explicit human approval are still required. For the final quality stage, use the native `dev-team:quality-gate-review` direct-review file, not the original coordinator persona.
