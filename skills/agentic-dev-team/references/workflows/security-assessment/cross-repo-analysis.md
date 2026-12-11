# Workflow: security-assessment:cross-repo-analysis

Source: [plugins/security-assessment/commands/cross-repo-analysis.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/security-assessment/commands/cross-repo-analysis.md). Source SHA-256: `16905645ad33048ccc42bb8992aed8da4b7034c8cc597fbfe19b5da683e5f97e`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team security-assessment:cross-repo-analysis [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<path1> <path2> [<path3> ...]`. Component: `assets/plugins/security-assessment`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/security-assessment/commands/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/security-assessment/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Codex-specific execution adjustments

Resolve cross-plugin primitives through the catalogue and assets/plugins/dev-team. Store artifacts in the target run's state/output directory, never the installed pack. Bound tool and reviewer fan-out by actual host concurrency. Validate required phase artifacts on resume; missing inputs cannot be waived merely by a flag.

# security-assessment:cross-repo-analysis

You have been invoked with the `security-assessment:cross-repo-analysis` command.

## Role

Orchestrator for cross-repo security analysis. Composes deterministic tool outputs (service-comm-parser, shared-cred-hash-match) with the `cross-repo-synthesizer` agent's narrative synthesis.

## Constraints

1. **Minimum two target repos.** Below that, this command is a no-op — use `security-assessment:security-assessment` for a single repo.
2. **No detection.** This command assumes `security-assessment:security-assessment` has already run per repo (or RECON has been generated per repo). It does not re-scan.
3. **Mermaid passthrough.** The diagram from `service-comm-parser.py` flows through unchanged to the final report.

## Parse arguments

Arguments: $ARGUMENTS

Positional: two or more directory paths. Each must contain `memory/recon-<slug>.json` (produced by an earlier `codebase-recon` run) or the command refuses.

## Steps

### 1. Verify RECON per repo

For each path, locate `memory/recon-*.json`. If any target path lacks a RECON artifact, stop and tell the user: "Target <path> has no RECON artifact — run `codebase-recon` or `security-assessment:security-assessment <path>` first."

### 2. Run service-comm-parser.py

```bash
python3 "${ADT_COMPONENT_ROOT}/harness/tools/service-comm-parser.py" <path1> <path2> ... > memory/service-comm-<slug>.mermaid
```

Where `<slug>` is a dash-joined concatenation of target repo names.

### 3. Run shared-cred-hash-match.py

```bash
python3 "${ADT_COMPONENT_ROOT}/harness/tools/shared-cred-hash-match.py" <path1> <path2> ... > memory/shared-cred-<slug>.sarif
```

The SARIF output is consumed by the synthesizer agent; it is NOT passed through the unified-finding SARIF parser at this stage (findings are shared-credential hashes, not code-level issues).

### 4. Dispatch cross-repo-synthesizer

Using the native agent dispatcher, dispatch the `cross-repo-synthesizer` agent with inputs:
- List of RECON artifact paths (one per repo)
- Path to the Mermaid file from step 2
- Path to the shared-cred SARIF from step 3

The agent produces `memory/cross-repo-analysis-<slug>.md`. Wait for completion.

### 5. Present summary

Print to stdout:
```
Cross-repo analysis complete.

  Target repos: <list>
  Mermaid diagram: memory/service-comm-<slug>.mermaid
  Shared credentials: memory/shared-cred-<slug>.sarif (<N> groups, <M> total occurrences)
  Named attack chains: <count from the synthesizer output>
  Full report: memory/cross-repo-analysis-<slug>.md
```

## Integration

- Typically run after `security-assessment:security-assessment` has completed per repo (so disposition registers exist).
- The exec-report-generator reads `memory/cross-repo-analysis-<slug>.md` when producing the cross-repo summary report (one of the four reference outputs).

## Escalation

Stop and ask the user when:
- Only one target path is passed (requires at least two).
- Any target path lacks a RECON artifact.
- `service-comm-parser.py` or `shared-cred-hash-match.py` fails with a non-zero exit code — surface the error; do not silently swallow.
