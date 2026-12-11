# Workflow: dev-team:pr (Codex preflight and authorised PR creation)

This is the **canonical Codex implementation** of the upstream [Claude `/pr` workflow](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/pr/SKILL.md) at commit `b60821654a4396b0dc927706d82fde2eebbcb2c4`. Read `../../codex-runtime.md` before acting. Unlike the source, **no automatic PR, auto-fix or auto-merge is authorised by invoking a review or preflight**.

## Mode and permission contract

- `--check-only` is the default safe workflow: evaluate readiness and report. **Never create a PR, push, merge, stage, commit, install dependencies or deploy.** It may execute repository-defined tests/builds, which can have their documented side effects. Inspect those commands and use an isolated environment.
- Actual `--check-only` executable: `python3 <PACK>/scripts/adt_pr.py --repo <repo> check-only --base <recorded-base-ref-or-SHA> --expected-head <candidate-SHA>`.
- `--resume` repeats the gate assessment after real reviewers record their results. `--resume --rerun-checks` reruns missing/failed checks; neither creates a PR.
- **`create` is the explicit publication operation.** Only run it after the user asks to open a PR and after `check-only --resume` has returned PASS. It is a native CLI subcommand, not an alias for `gh pr create`. It never pushes or enables auto-merge. Merging requires separate authorisation.
- `--skip-review` is not a supported way to pass the Codex preflight. A required review may be changed only by a clearly versioned policy change and explicit governance; default is independent `correctness` and `delivery` reviews.
- `--base` is required for check-only. Do not assume `main`, `master`, latest origin branch or a merge base. For historical upgrade reviews, use the recorded original master SHA. **PR creation is a separate decision:** `create --target-base <branch>` requires the remote PR target head to equal the reviewed base SHA. If master has advanced since an old upgrade snapshot, reconcile the branch and run a new review of the actual intended PR diff; do not claim the old review covers new mainline.
- The code review remains **report-only**. Never inherit the original `/code-review --json` automatic fix loop into this mode.

## Gate procedure

1. Resolve the installed skill's directory as `<PACK>`. Confirm target repository, branch, immutable head SHA and original baseline SHA. Use a clean isolated worktree; preserve unrelated work.
2. Inspect repository guidance, test commands, CI workflows and any `.agentic-dev-team/pr-checks.json`. Start with `adt_pr.py --repo <repo> discover --base <base> --expected-head <head>` to see planned commands. If a discovered command would mutate services or install dependencies, do not execute it; report INCOMPLETE and arrange a safe, explicit override.
3. Run `adt_pr.py --repo <repo> check-only --base <base> --expected-head <head>`. Its first exit is usually `2`/INCOMPLETE because independent reviews have not yet been recorded. **That is expected**, not a successful gate. It creates an evidence run under Git metadata and executes available checks without shell interpolation.
4. Prepare an exact native role plan with `python3 <PACK>/scripts/adt_agents.py plan --workflow pre-pr --repo <repo> --base <recorded-base-SHA> --head <candidate-SHA> --goal "Pre-PR correctness and delivery review"`. Refer to [native-agents.md](../../native-agents.md). The plan does not itself dispatch any agents. Spawn the named profiles in the local Codex host when registered, or use separate generic native subagents with injected role instructions when custom agent selection is unsupported. Never claim host activation from TOML presence alone. Dispatch **two actual native, independently scoped reviewers** for `correctness` and `delivery` (choose the respective role instructions from `references/roles/`). Give both the exact base/head scope and required behaviour. For PHP/Node upgrades, apply `php-upgrades.md` and `node-upgrades.md`; assess CI, containers, workers, dependencies, migration compatibility and acceptance rather than only changed lines. If native independent agents cannot run, leave the gate INCOMPLETE. Do not call a single-agent review independent.
5. Save each actual review report outside the working tree, e.g. under the Git metadata directory. Obtain the current native snapshot via `python3 <PACK>/scripts/adt_runtime.py --repo <repo> snapshot`. Record a report with its **actual agent ID**, distinct from the other reviewer, via:

   ```bash
   python3 <PACK>/scripts/adt_runtime.py --repo <repo> review record --role correctness --agent-id <observed-agent-id> --report <absolute-report-path> --snapshot <snapshot-sha256> --verdict pass --mode independent
   python3 <PACK>/scripts/adt_runtime.py --repo <repo> review record --role delivery --agent-id <other-observed-agent-id> --report <absolute-report-path> --snapshot <snapshot-sha256> --verdict pass --mode independent
   ```

   Record `changes` or `incomplete` when appropriate. The ledger validates report hashes and snapshots but **does not authenticate agent IDs**. Do not fabricate or infer identities.
6. Run `python3 <PACK>/scripts/adt_pr.py --repo <repo> check-only --resume`. Do not call the gate PASS unless exit code `0` and JSON `outcome: PASS`. Exit `1` means FAIL (executed check failed). Exit `2` means INCOMPLETE (missing/failed prerequisites, staleness, or reviews).
7. Report findings, exact commands, results/log paths, runtime coverage, independent reviewers, skipped/unavailable tools and residual risk. A PR readiness PASS is **not** production acceptance or deployment/rollback approval.

## Native check discovery

The coordinator detects PHP (`composer.json` scripts, PHPUnit/Pest, PHPStan/Psalm, PHPCS/Pint and CI recipes), Node (`package.json` scripts, package manager, tests/typecheck/lint/build) and explicit local repo policy. PHP fallback binaries use Composer's `config.vendor-dir`, including nonstandard paths such as `src/vendor/bin`; they never assume `vendor/bin`. For PHPStan, the priority is **an existing reviewed Composer script**, then a **unique literal analyser invocation extracted from checked-in CI**, then an explicit path-bearing command resolved from PHPStan configuration and Composer autoload source directories. Its flags may include CI's memory limit, configuration and autoload paths. The tool is not executed with an empty analysis target. Discovery does not execute Docker or CI shell syntax: nonportable container-only wrappers and conflicting CI commands become **required but unavailable** checks until a reviewed, executable policy command is supplied. A different command which happens to pass does not satisfy the receipt. CI-derived CLI checks do **not** prove the container runtime is equivalent; delivery reviewers must assess that separately.

Discover code-standard checks from Composer scripts or literal CI PHP_CodeSniffer commands. If CI runs a container-only test-code-style wrapper with no safe local equivalent, report a required `php-lint` check as unavailable and INCOMPLETE rather than quietly dropping it or substituting an unverified PHPCS invocation. A CI or test command with shell metacharacters is never converted into a direct executable check; inspect it and provide a safe explicit policy. Currently only root `composer.json`, selected PHPStan configuration and directly listed GitHub/GitLab CI files are parsed, not arbitrary nested monorepos or dynamic shell expressions. Define and inspect policy checks for other layouts.

No command is treated as passing just because it is absent. Unavailable tools and missing required test commands result in INCOMPLETE; executed failures of **required** checks, or required independent reviews requesting changes, result in FAIL. Failed optional checks are reported as warnings, not silently dropped. If a result contains both unresolved findings and missing tooling, report the findings alongside the FAIL, not as a passing or merely incomplete review.

Every successful required check must be executed under the coordinator to obtain an evidence receipt. Running an equivalent command separately in a container or terminal does not satisfy the native gate. Prepare the same safe toolchain in the isolated worktree, then use `--resume --rerun-checks` to execute missing, failed or stale checks through the coordinator. If an external image/worker/Redis check cannot be run through it, keep that qualification separate and mark the delivery review incomplete where it is required for readiness. Do not fabricate successful receipts from log excerpts.

The current gate verifies the **exact required command**, check attempt, launcher and direct script hashes, including ignored Composer vendor-bin files, at execution and at resume. Both `pr --check-only` and the native `gate check --action publish` reject substitutions and stale tool receipts. Old preflight runs without these receipts are invalid: stop the old run and start afresh. The receipt does not fingerprint the complete ignored dependency tree, environment variables, loaded PHP extensions, Node modules, Docker image or remote services. A reviewer must assess these separately. Raw check logs are private to the local user (`0600`) but may still contain sensitive output; do not paste unredacted dependency-manager logs into PRs or chats.

Discovery does **not** establish runtime/FPM/worker/container compatibility, database safety or real integrations. Explicitly include these in the delivery review and note unavailable qualification environments. A PASS covers only the configured gate and review evidence, **not** production rollout, ECR publication or rollback approval.

Optional repository policy `.agentic-dev-team/pr-checks.json` (tracked and reviewed alongside source):

```json
{
  "schema_version": 1,
  "timeout_seconds": 300,
  "checks": [
    {"name": "php-test", "argv": ["composer", "run-script", "test"], "required": true},
    {"name": "php-analyse", "argv": ["composer", "run-script", "analyse"], "required": true}
  ],
  "required_review_roles": ["correctness", "delivery"]
}
```

Use argument arrays only. No shell command strings, implicit package installation or remote actions. `not_applicable` is supported only with a meaningful reason and cannot eliminate all required checks. The policy may override discovered checks by their name; treat changes to it as code changes requiring fresh verification.

## Gate scope and limitations

- The run binds its checks and reviewer reports to the current HEAD, raw tracked/index/unignored files, comparison base ref/SHA and policy. Changing the candidate, base ref or files invalidates evidence. Checks that alter source/index cannot pass.
- Local hooks are active **only in trusted local Codex installations with an active run**. Within that scope, the hook now denies direct `gh pr create` and points to the verified `adt_pr.py create` path. Invoking `gh pr create` without an active run, through nested scripts, via connectors or cloud-hosted tools can still bypass local hooks. **Without CI and branch protection, this is cooperative local PR workflow enforcement, not organisation-wide merge enforcement.** An explicit coordinator `create` invocation always checks its own native gate, regardless of hook availability.
- The new host-native preflight replaces the source's `progress_guardian.py` and `.pr-review-passed` marker as the entrypoint. Existing planned acceptance steps and approvals still require inspection; a detached/no-plan check cannot infer acceptance.
- No automatic preflight for manual PR creation outside the workflow is claimed. The executable `create` path revalidates the current run, recorded source snapshot, discovered commands and reviewer attestations immediately before publication. A commit, rebase, moved target branch, unpushed candidate or changed tool receipt blocks publication.

## Creating the PR after explicit authorisation (v0.4.0)

**Never invoke `gh pr create` directly for an Agentic Dev Team-managed PR.** The executable coordinator is the only supported publication path, whether or not hooks have been installed:

```bash
python3 <PACK>/scripts/adt_pr.py --repo <repo> check-only --resume
# After JSON outcome: PASS and explicit user authorisation:
python3 <PACK>/scripts/adt_pr.py --repo <repo> create \
  --target-base <actual-PR-target-branch> \
  --expected-head <reviewed-candidate-HEAD-SHA> \
  --title "<approved concise title>" \
  --body-file <absolute-approved-PR-body-file> \
  --draft
```

Run the same command with `--verify-only` appended to validate the preflight, remote refs and duplicate-PR check **without** creating anything. Do not use `gh pr create --dry-run` as a substitute: that command may still push Git changes. Remove `--verify-only` only after explicit authorisation to create a PR.

`--draft` is optional. `--target-base` is mandatory and **different from** the historical review base argument. Select the intended GitHub target explicitly. The PR body should follow the repo's `.github/PULL_REQUEST_TEMPLATE.md` if it exists and should describe the diff, exact checks run, unresolved findings, assumptions and unverified regions; avoid accidental GitHub issue-closing keywords. Keep the body file outside the tracked working tree. Never copy raw check logs that may include credentials into a PR.

The `create` executable requires: active PR preflight; native and coordinator gate both PASS; two actual distinct independent reviewer receipts; an explicitly matching pinned HEAD; clean source and unchanged tool receipts; matching pushed candidate HEAD on the chosen remote (default `origin`); and remote target-base head **exactly equal** to the reviewed baseline SHA. This deliberately refuses a previously reviewed historical baseline when the current PR target has moved. It performs no automatic fetch, push, rebase or merge. Only an HTTPS/SSH GitHub remote with an identifiable owner/repo is supported, and `gh` receives that exact `--repo`. Forked cross-repository PRs are not automated by this command.

Before publication it checks for an existing open PR on the head/base pair, rejects duplicates, rechecks the local gate and both remote heads, and calls `gh pr create` with explicit `--head`, `--base`, `--title`, `--body-file` and optional `--draft`. The explicit `--head` avoids interactive push/fork prompting. It then verifies the created URL, target repository, base branch, head branch, head SHA and draft flag via `gh pr view`. It records the verified PR in the Git metadata ledger and refuses a second creation from the same run. No auto-merge, CI configuration, branch protection, image publication or deployment occurs.

Failures before calling GitHub produce `INCOMPLETE` and `published:false`. When `gh` reports a failure or times out during creation, the result is `published:"unknown"`: inspect GitHub before retrying. When the PR exists but post-creation verification fails, the result is `published:true`, `INCOMPLETE` with its URL. **Do not confuse an incomplete post-create verification with no PR having been created.** Publication is not production readiness or permission to merge.

Local command hooks remain cooperative and optional; this version explicitly does **not** add GitHub Actions or branch-protection configuration.


## v0.8.1 external policy for opaque container wrappers

Some PHP repositories only expose Docker-wrapped PHPStan and style checks. The safe default discovery may mark these INCOMPLETE rather than launching an incorrect host PHP. With explicit operator approval, write a versioned policy JSON in a protected **external** location and use:

```sh
python3 -B <PACK>/scripts/adt_pr.py --repo <repo> discover --base <base-sha> --expected-head <head> --policy-file /absolute/path/pr-checks.json
python3 -B <PACK>/scripts/adt_pr.py --repo <repo> check-only --base <base-sha> --expected-head <head> --policy-file /absolute/path/pr-checks.json
python3 -B <PACK>/scripts/adt_pr.py --repo <repo> check-only --resume
```

The JSON uses the repository policy shape (`schema_version: 1`, `checks` with literal argv, `required_review_roles`, `timeout_seconds`) and optionally `bound_inputs` containing `[{"path":"/absolute/context.json","sha256":"<actual-64-hex>"}]`. Bound files are rehashed on discover, resume and the publish gate; any change returns INCOMPLETE. No existing discovered required check may be downgraded to optional, and `not_applicable` is disallowed in external policy. Previously bound checks are not credited if the policy changes. Inspect each referenced command and environment before running: checking a policy hash does not magically authenticate external Docker images, package caches, credentials or executing tools. The coordinator itself must execute each approved check to produce a receipt. Keep this policy outside the checkout to avoid task-specific repository changes where practical.
