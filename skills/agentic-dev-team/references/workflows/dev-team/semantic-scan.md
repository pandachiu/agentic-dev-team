# Workflow: dev-team:semantic-scan

Source: [plugins/dev-team/skills/semantic-scan/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/semantic-scan/SKILL.md). Source SHA-256: `139b6f9a84f9f0c3c162d23b60e3b7d71cd34eff91c1e0fc76a8bdd35b175f33`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:semantic-scan [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[path] [--full] [--no-opus]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/semantic-scan/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Semantic Scan

Role: worker.

## Worker constraints

1. Detect and report duplicates; do not refactor.
2. Run incrementally (git-diff based) after the first scan.
3. **Be concise.** Report the duplicate table with file:line refs, no narration.

## Steps

### 1. Parse arguments

Capture the optional path and flags from `$ARGUMENTS`.

### 2. Delegate

Invoke the semantic-duplication-scan skill.

**Graph-assisted discovery.** Prefer CodeGraph/Repowise over raw `Grep`/`Read`
when locating and comparing candidate implementations — Repowise's semantic
search is especially well suited to finding duplicate implementations across
layers. See
[`knowledge/codegraph-vs-graphify.md`](../../../assets/plugins/dev-team/knowledge/codegraph-vs-graphify.md)
for tool selection and the fallback contract.

### 3. Report

Output the duplicate report.

Apply the guidelines defined in skills/semantic-duplication-scan/SKILL.md to the current task. Read the skill file and follow its process flow, pre-filter rules, annotation procedure, clustering strategy, and report format.

## Flags

- `[path]` — Optional subdirectory to scope the scan. Only files under this path are re-annotated; out-of-scope register entries are preserved.
- `--full` — Force full-scan mode regardless of whether a register exists. Bypasses the shallow-clone pre-flight check. Use when `lastScanCommit` is stale or after a major restructuring.
- `--no-inherit` — Skip inherit canonical resolution for ambiguous clusters. Ambiguous clusters are reported as `canonical: ambiguous — human review required` instead of triggering an inherit call. Use in cost-sensitive environments (CI, personal accounts).

Apply this skill to: $ARGUMENTS
