# Workflow: dev-team:continue

Source: [plugins/dev-team/skills/continue/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/continue/SKILL.md). Source SHA-256: `028c47da3a397087c34ea6dcd03b43f31b6a5130bdfb99f7de987b455e2f9b0c`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:continue [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/continue/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Continue Session

Role: orchestrator. This command resumes work from a prior session — it does not start new work.

Arguments: optional — a phase or plan name to resume; defaults to the most recent.

You have been invoked with the `dev-team:continue` command.

## Orchestrator constraints

1. Resume from .codex/memory/ progress files; do not restart completed phases.
2. Summarize prior state; do not replay full history.
3. **Be concise.** Report where work resumes, no narration.

## Steps

### 1. Scan for in-progress work

Find phase progress files with `Glob(".codex/memory/*.md")` — never `Read` the bare `.codex/memory/` directory to see what it contains (`${ADT_COMPONENT_ROOT}/knowledge/directory-enumeration.md`). These follow the pattern:

- `.codex/memory/research-progress-*.md` — Research phase output
- `.codex/memory/plan-progress-*.md` — Plan phase output
- `.codex/memory/implementation-progress-*.md` — Implementation phase output
- `.codex/memory/decisions.md` — Accumulated decision log

Also check (same rule — `Glob`, not a directory `Read`):

- `plans/` directory for active plan files
- `docs/specs/` for design documents without corresponding implementation — or, on a repo that opted into `dev-team:specs`' issue-first persistence convention, a `--spec-issue <url>` reference recorded in the active plan instead of a file
- `.codex/review-summaries/` for recent review results
- `corrections/` for unapplied code review fixes

### 2. Check git state

Run `git status` and `git log --oneline -5` to understand:

- Current branch and its relationship to main
- Any uncommitted changes
- Recent commit messages for context

### 3. Summarize current state

Present a structured summary:

```markdown
## Session State

**Branch**: feature/xyz (ahead of main by 3 commits)
**Last phase completed**: Plan (2026-03-17)
**Next phase**: Implement

### In-Progress Work
- [Plan] Widget refactor — 8/12 steps complete
- [Review] 2 unapplied corrections from last review

### Uncommitted Changes
- `src/widget.ts` — modified
- `src/widget.test.ts` — modified

### Recommended Next Action
Continue implementation from step 9 of the widget refactor plan.
```

### 4. Ask for confirmation

Present the recommended next action and ask: "Resume from here, or would you like to do something else?"

If the user confirms, load the appropriate phase context and continue execution.

### 5. Load phase context

Based on the identified phase:

- **Research**: Load research progress file + relevant design doc
- **Plan**: Load plan progress file + design doc
- **Implement**: Load implementation progress file + plan + any review corrections

Follow the Context Loading Protocol for phased loading.
