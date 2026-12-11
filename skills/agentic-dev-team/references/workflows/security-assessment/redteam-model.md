# Workflow: security-assessment:redteam-model

Source: [plugins/security-assessment/commands/redteam-model.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/security-assessment/commands/redteam-model.md). Source SHA-256: `58f66ab247bd99525e47b6ccd8e9a11e94a780bfc2a4df048663aac48ef4809f`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team security-assessment:redteam-model [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<target-url> [--self-certify-owned <path>] [--dry-run] [--agents <id> ...] [--start <id>]`. Component: `assets/plugins/security-assessment`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/security-assessment/commands/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/security-assessment/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Codex-specific execution adjustments

Resolve cross-plugin primitives through the catalogue and assets/plugins/dev-team. Store artifacts in the target run's state/output directory, never the installed pack. Bound tool and reviewer fan-out by actual host concurrency. Validate required phase artifacts on resume; missing inputs cannot be waived merely by a flag.

# security-assessment:redteam-model

Orchestrator entry point for the adversarial ML red-team harness. Perform
scope + consent checks, then dispatch the Python orchestrator at
`${ADT_COMPONENT_ROOT}/harness/redteam/orchestrator.py`. Interpret probe artifacts via the four
analyzer agents after the Python passes complete.

Full runtime spec — including bash invocations, exact refusal wording,
flag-interaction matrix, and step output formats — is in
`${ADT_COMPONENT_ROOT}/harness/redteam/ORCHESTRATION.md`. Read it before dispatching.

## Safety constraints (non-negotiable)

1. **Scope-enforced by default.** Targets must resolve to a self-owned
   CIDR (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`,
   `::1`). Public targets require `--self-certify-owned <path>`.
2. **Self-certification is logged.** Artifact's SHA-256 is written to
   `harness/redteam/results/audit_log.jsonl` with the run timestamp.
3. **Rate-limit + budget enforced.** All HTTP goes through `http_client`
   which enforces `RATE_LIMIT` req/sec and `QUERY_BUDGET` total queries.
   Exhaustion halts the pipeline with `budget_exhausted` status.
4. **Harness-direct invocation blocked.** The `redteam-guard.sh` hook
   refuses direct `python orchestrator.py` calls unless
   `REDTEAM_AUTHORIZED=1` is in env. This command sets it after the
   scope/consent checks pass; scoped to the child process only.

## Parse arguments

Arguments: $ARGUMENTS

**Positional:** `<target-url>` (base URL, no trailing slash).

**Flags:**

- `--self-certify-owned <path>`: authorization artifact for public
  targets. Format: `knowledge/redteam-authorization.md`.
- `--dry-run`: validate config + scope + consent; print step graph; zero
  HTTP requests. Scope enforcement still runs.
- `--agents <id> [<id> ...]`: run only these probe IDs (01-08).
- `--start <id>`: resume from this probe ID (token from prior run's
  `result_store.resume_message()`).

Flag interactions are in `${ADT_COMPONENT_ROOT}/harness/redteam/ORCHESTRATION.md` § "Flag
interactions".

## Procedure

Execute the steps in `${ADT_COMPONENT_ROOT}/harness/redteam/ORCHESTRATION.md`:

1. Resolve and validate scope (Step 1)
2. Validate config (Step 2)
3. Dispatch the Python orchestrator (Step 3)
4. Dispatch analyzer agents (Step 4) — three in parallel, then
   `redteam-report-generator` last
5. Present summary (Step 5)

## Escalation

Stop and ask the user per `${ADT_COMPONENT_ROOT}/harness/redteam/ORCHESTRATION.md` § "Escalation".

## Integration

- Paired with `security-assessment:security-assessment` for static analysis (independent
  pipelines; can run against the same or different targets).
- Paired with `security-assessment:export-pdf` for the final report.
- `redteam-guard.sh` PreToolUse hook enforces the authorization gate.
- `knowledge/redteam-authorization.md` declares `--self-certify-owned`
  artifact format.
