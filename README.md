# Agentic Dev Team

Reusable engineering workflows for ChatGPT and Codex. Plan, implement, test and independently review changes with risk-based assurance and evidence-bound local gates.

This is an independently maintained Codex port of the upstream Agentic Dev Team. It includes 120 mapped workflows, 63 specialist role definitions, native CLI helpers, and optional local hooks. The coordinator tracks engineering state and checks; Codex performs the engineering work and dispatches real agents.

**Current published baseline:** [v0.8.3](https://github.com/pandachiu/agentic-dev-team/tree/v0.8.3) · [Changelog](CHANGELOG.md) · [Workflow catalogue](skills/agentic-dev-team/references/catalogue.md)

## Quick start

In Codex, select the installed **Agentic Dev Team** plugin and open the target repository. Describe the task, intended behaviour, constraints and the action you authorise. For example:

> Use dev-team:plan to plan this change against the current repository. Identify affected contracts, acceptance criteria and executable checks. Independently challenge the plan before implementation.

For an existing change you want to review rather than implement:

> Use dev-team:pr --check-only against the recorded base SHA. Execute the required checks and obtain independent reviews. Report findings and gaps. Do not create a PR.

A saved plugin does not automatically install local agents or activate native hooks. For direct CLI usage, use a local Codex environment with Python 3.10+, Git and the target repository's tooling. GitHub CLI and appropriate authentication are needed for the PR creation path. Resolve the actual package location and inspect project scripts before executing them.

From this repository's root:

```bash
python3 -B skills/agentic-dev-team/scripts/adt.py version
python3 -B skills/agentic-dev-team/scripts/adt.py doctor --repo /path/to/repo
python3 -B skills/agentic-dev-team/scripts/adt.py list --query "upgrade"
python3 -B skills/agentic-dev-team/scripts/adt.py show dev-team:plan
```

## Choose a workflow

| I want to… | Workflow |
| --- | --- |
| Define behaviour and acceptance criteria | `dev-team:specs` |
| Plan and independently challenge a change | `dev-team:plan` |
| Implement an approved plan, test and review | `dev-team:build` |
| Review existing changes | `dev-team:code-review` |
| Diagnose or fix a defect | `dev-team:triage`, `dev-team:fix` |
| Improve tests and coverage | `dev-team:test-improve`, `dev-team:test-health` |
| Understand a repository | `dev-team:repo-review`, `dev-team:explore` |
| Assess security | `security-assessment:security-assessment` |
| Resume or hand off work | `dev-team:continue`, `dev-team:handoff` |
| Check readiness for a PR without publishing | `dev-team:pr --check-only` |

See the [workflow catalogue](skills/agentic-dev-team/references/catalogue.md) and [role catalogue](skills/agentic-dev-team/references/roles.md) for all available routes.

## How the engineering flow works

For multi-step work, use the adaptive engineering coordinator (`adt_flow.py`):

```mermaid
flowchart TD
    A[Discover and assess risk] --> B[Plan and bind executable checks]
    B --> C[Independent plan review]
    C --> D[Operator acceptance]
    D --> E[One scoped writer]
    E --> F[Execute checks and seal evidence]
    F --> G[Independent implementation review]
    G -->|PASS| H[Local engineering result]
    F -->|Repair required| I[Bounded correction]
    G -->|Changes required| I
    I --> E
```

- **Fast, Standard and Assured:** deterministic policy selects reviewers using source-cited complexity and risk facts. Reviewers independently challenge those facts; classification is not independent source verification.
- **Evidence-bound checks:** exact commands are bound before approval and must actually execute against the completed source snapshot. Stale plans, reports, checks or tools prevent a PASS.
- **Scoped repair:** failed checks or review findings can trigger bounded rework. Material amendments reopen plan review and require approval; prior receipts cannot approve the new snapshot.
- **Separate delivery:** an engineering PASS does not establish PR or release readiness.

See [adaptive policy and recovery](skills/agentic-dev-team/references/adaptive-policy.md) and the [engineering flow](skills/agentic-dev-team/references/engineering-flow.md) for the complete CLI sequence. Use the adaptive guide for new work, rather than the legacy `adt_delivery.py` coordinator.

The coordinator does not itself spawn models, edit source, or approve changes. The host must supply real independent agent sessions and actual operator authorisation. The current baseline is not an unattended execution supervisor.

### Pre-PR gate

For read-only preflight, provide a reviewed comparison base and the candidate HEAD:

```bash
python3 -B skills/agentic-dev-team/scripts/adt_pr.py --repo /path/to/repo discover --base <base-SHA> --expected-head <head-SHA>
python3 -B skills/agentic-dev-team/scripts/adt_pr.py --repo /path/to/repo check-only --base <base-SHA> --expected-head <head-SHA>
```

The placeholders above must be replaced with real SHAs. Review and run the detected project checks in isolation. The initial result may be INCOMPLETE until the required independent correctness and delivery reviewers have recorded their reports. Use `check-only --resume` to reassess the gate.

Actual PR creation is a separate explicitly authorised operation. It requires current PASS evidence, a matching pushed candidate, an unchanged reviewed target branch and no duplicate PR. Use `create --verify-only` to check publication prerequisites without writing to GitHub. Do not substitute `gh pr create --dry-run`, which may still push changes.

See the [pre-PR workflow](skills/agentic-dev-team/references/workflows/dev-team/pr.md) for commands, approved external check policies, reviewer records and publication rules.

## Optional native agent and hook setup

Local custom-agent registration is opt-in. Preview first; apply only after authorising local configuration changes.

```bash
python3 -B skills/agentic-dev-team/scripts/adt_agents.py register --scope personal --preset pre-pr
python3 -B skills/agentic-dev-team/scripts/adt_agents.py register --scope personal --preset pre-pr --apply
python3 -B skills/agentic-dev-team/scripts/adt_agents.py verify --scope personal --preset pre-pr
python3 -B skills/agentic-dev-team/scripts/adt_lifecycle.py --repo /path/to/repo doctor
```

See [native agent setup](skills/agentic-dev-team/references/native-agents.md) for dispatch, worktree checks and controlled upgrades of managed profiles; see [lifecycle hooks](skills/agentic-dev-team/references/lifecycle-hooks.md) for diagnostics and trust requirements. A manifest or observed event alone does not establish host activation.

## Development and validation

Git commits and branches identify development iterations. Semantic versions are incremented when preparing tested distributable releases. Preserve the imported v0.8.3 tag as the baseline.

Run the native regression suite from this repository:

```bash
cd skills/agentic-dev-team/scripts
python3 -B -m unittest discover -p 'test_*.py'
```

From the repository root, inspect the package and verify the current checksum manifest:

```bash
python3 -B skills/agentic-dev-team/scripts/adt.py audit plugin.json
python3 -B skills/agentic-dev-team/scripts/adt.py audit .codex-plugin/plugin.json
python3 -B skills/agentic-dev-team/scripts/adt.py audit skills/agentic-dev-team
shasum -a 256 -c SHA256SUMS
```

Update affected manifest entries whenever a listed file changes and add newly packaged files. The manifest is an integrity inventory, not a signature or proof of a successful test run.

The imported baseline's [validation record](BASELINE-VALIDATION.md) reports 217 passing native regression tests. [Packaging validation](PACKAGING-VALIDATION.json) records the original v0.8.3 release checks. Both are historical evidence, not a claim that tests were rerun for this documentation revision.

## Documentation

| Reference | Purpose |
| --- | --- |
| [Codex execution contract](skills/agentic-dev-team/references/codex-runtime.md) | Host responsibilities, headless execution and integration boundaries |
| [Adaptive policy](skills/agentic-dev-team/references/adaptive-policy.md) | Risk assessment, selected reviewers, repair, amendments and revision budgets |
| [Engineering flow](skills/agentic-dev-team/references/engineering-flow.md) | Complete plan/build/check/review lifecycle |
| [Runtime and durable state](skills/agentic-dev-team/references/runtime.md) | Ledger commands and evidence |
| [PHP and Composer upgrades](skills/agentic-dev-team/references/php-upgrades.md) · [Node upgrades](skills/agentic-dev-team/references/node-upgrades.md) | Runtime compatibility and verification |
| [Changelog](CHANGELOG.md) | Release history |
| [Port progress](PORT-PROGRESS.md) | Detailed historical engineering and parity gaps |
| [Provenance](skills/agentic-dev-team/references/provenance.md) | Upstream source and retained assets |

## Safety and limitations

Local evidence and reviewer identities are caller-attested, not cryptographically authenticated. Hooks require supported installation and trust; they are not a substitute for CI and branch protection. Test and build commands can have side effects, so inspect them and use isolated fixtures. Missing checks or reviewers, unavailable runtimes and stale evidence are not successful outcomes.

No automatic push, PR creation, merge, image publication or deployment is provided by the engineering flow. Not all mapped workflows have been end-to-end tested. Local PASS is not production or security certification.

## Licence and attribution

**Maintainer and support:** [pandachiu/agentic-dev-team](https://github.com/pandachiu/agentic-dev-team). Report issues with this Codex adaptation in the [current repository's issue tracker](https://github.com/pandachiu/agentic-dev-team/issues).

**Licence:** MIT. The original upstream copyright and permission notices are retained in [LICENSE](LICENSE) and the [bundled skill licence](skills/agentic-dev-team/LICENSE). This independent adaptation is based on [bdfinst/agentic-dev-team](https://github.com/bdfinst/agentic-dev-team) at commit `b60821654a4396b0dc927706d82fde2eebbcb2c4`. Upstream author details and source links in retained assets identify their original provenance, not the maintainer of this adaptation. See [provenance](skills/agentic-dev-team/references/provenance.md).
