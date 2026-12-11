# Workflow: dev-team:review-summary

Source: [plugins/dev-team/skills/review-summary/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/review-summary/SKILL.md). Source SHA-256: `624f72bd44d5928361cef6f851f86e15e82e38b04025916f16eb65786d82a196`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:review-summary [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--from <json-file>]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/review-summary/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Review Summary

Role: orchestrator. This skill summarizes and persists review results — it does not review code.

You have been invoked with the `dev-team:review-summary` skill. Generate a compact summary of the most recent code review.

## Orchestrator constraints

1. **Do not re-analyze code.** Summarize existing review results only.
2. **Keep summaries under 150 words.** Compact summaries replace
   full conversation history for future sessions (per
   [Minimum CD session closure](https://migration.minimumcd.org/docs/agentic-cd/agent-configuration/)
   pattern).
3. **Use the template exactly.** Structured output enables machine parsing.
4. **Be concise.** The 150-word limit is a ceiling, not a target. Shorter is better. No filler phrases.

## Parse Arguments

Arguments: $ARGUMENTS

- `--from <json-file>`: Read review results from a JSON file (output
  of `dev-team:code-review --json`). If not provided, summarize from the
  most recent `dev-team:code-review` output in the conversation.

## Steps

### 1. Gather review data

If `--from` is specified, read the JSON file. Otherwise, look for
the most recent code review results in the current conversation
context.

Extract: overall status, agent statuses, issue counts by severity, and top issues.

### 2. Generate compact summary

Write a summary under 150 words following this template:

```markdown
## Review: <branch> @ <short-sha> — <date>

**Status**: <PASS|WARN|FAIL> (<N> agents, <N> issues)

**Findings**:
- <top 3-5 findings, one line each, severity prefix>

**Blocked by**: <agent names that returned fail, or "none">

**Action items**: <1-3 concrete next steps>
```

### 3. Save summary

Write the summary to `.codex/review-summaries/<date>-<short-sha>.md`.

Create the `.codex/review-summaries/` directory if it doesn't exist.

### 4. Report

Display the summary to the user. Note that it will be available as context in future sessions.
