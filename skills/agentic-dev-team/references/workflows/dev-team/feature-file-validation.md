# Workflow: dev-team:feature-file-validation

Source: [plugins/dev-team/skills/feature-file-validation/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/feature-file-validation/SKILL.md). Source SHA-256: `99c98d713bda7cdc744eb86129f03700f4c69f85cd0ea3948352f3e6971c7fbf`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:feature-file-validation [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/feature-file-validation/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Feature File Validation

Feature files are the contract between intent and implementation. This skill validates two things: (1) are scenarios well-formed, deterministic, and behavioral? (2) does every scenario have matching test automation?

## When to Run

- During `dev-team:code-review` when `.feature` or step definition files are in the changeset
- When `test-review` encounters feature files
- When a user explicitly asks to validate feature files or BDD scenarios
- Before `dev-team:build` as a pre-flight check

## Step 1: Find Feature Files

Locate all `.feature` files in scope. If reviewing changed files only, limit to `.feature` files in the changeset plus any referenced by changed step definitions. If none found, report skip and stop.

## Step 2: Validate Feature File Structure

For each feature file, check every category below. Read `references/validation-rules.md` for detailed patterns and examples.

| Category | What to flag | Severity |
|----------|-------------|----------|
| **Gherkin syntax** | Missing Given/When/Then, bad Background, empty Examples, orphan steps, blank feature name | warning |
| **Determinism** | Time-dependent steps, order-dependent scenarios, environment-dependent steps, probabilistic assertions, uncontrolled concurrency | error |
| **Implementation coupling** | Technology names, code-level details, CSS selectors, performance constraints, data structure specifics in step text | warning |
| **Scenario quality** | Multiple When steps, vague assertions ("it works"), missing negative/edge cases | warning/suggestion |

## Step 3: Verify Test Automation Coverage

For each scenario, check whether test automation exists using two strategies. A match from either is sufficient. Read `references/validation-rules.md` for framework detection patterns and naming conventions.

- **Strategy A — Step definition matching**: Find step definition files (per framework conventions) whose patterns match the scenario's step text. Covered when all steps have definitions.
- **Strategy B — Test file naming**: Find test files named after the feature file (e.g., `login.feature` -> `login.test.ts`) that reference the scenario name.

**Graph-assisted lookup.** Prefer CodeGraph/Repowise over raw `Grep`/`Glob` for locating step definition files and matching test files under either strategy — see [`knowledge/codegraph-vs-graphify.md`](../../../assets/plugins/dev-team/knowledge/codegraph-vs-graphify.md) for tool selection and the fallback contract.

Report per feature file: total scenarios, covered, uncovered, partially covered.

## Step 4: Output

```json
{
  "status": "pass|warn|fail",
  "issues": [
    {
      "severity": "error|warning|suggestion",
      "confidence": "high|medium|none",
      "file": "features/login.feature",
      "line": 12,
      "message": "Description of the issue",
      "category": "determinism|implementation-coupling|structure|coverage",
      "suggestedFix": "How to fix it"
    }
  ],
  "coverage": {
    "total_scenarios": 0,
    "covered": 0,
    "uncovered": 0,
    "partial": 0
  },
  "summary": "One-line summary"
}
```

Severity and confidence mappings are in `references/validation-rules.md`.
