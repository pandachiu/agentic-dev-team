# Workflow: dev-team:semgrep-analyze

Source: [plugins/dev-team/skills/semgrep-analyze/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/semgrep-analyze/SKILL.md). Source SHA-256: `f6dff5ef1bc2c0c3db1ccb06e39b069c88a955359e9c3ecc8b5b6bb0a0eb4a19`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:semgrep-analyze [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[path] [--rules <ruleset>]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/semgrep-analyze/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Semgrep Analyze

Role: worker. This skill runs Semgrep and reports findings — it does
not fix code.

You have been invoked with the `dev-team:semgrep-analyze` skill. Run a Semgrep
scan and return structured findings.

## Constraints

1. **Do not modify code.** Report findings only.
2. **Return structured JSON.** Output must match the output format below.
3. **Be concise.** No preambles, narration, or filler text.

## Parse Arguments

Arguments: $ARGUMENTS

- `path`: Directory or file to scan (default: current working
  directory)
- `--rules <ruleset>`: Semgrep ruleset (default: `auto`)
- `--programmatic`: Return structured JSON only, with no prose or
  status messages. Designed for callers like the static analysis
  pre-pass in `dev-team:code-review`. When set, skip installation guidance
  on failure — just return the skip status JSON.

Examples:

```text
dev-team:semgrep-analyze
dev-team:semgrep-analyze src/
dev-team:semgrep-analyze --rules p/security-audit
dev-team:semgrep-analyze src/utils --rules p/javascript
dev-team:semgrep-analyze --programmatic src/
```

## Steps

### 1. Check Semgrep installation

```bash
semgrep --version
```

If not installed, output:

```json
{"status": "skip", "issues": [], "summary": "semgrep not installed — install via pip install semgrep, pipx install semgrep, or brew install semgrep"}
```

If `--programmatic` is set, return the JSON above and stop — do not
add installation guidance or prose.

Otherwise (human-facing run), also tell the user: **Run `dev-team:project-init` to set
up this repo's tooling as the one-stop entry point — it installs semgrep as a
capability tool (see its `${ADT_COMPONENT_ROOT}/skills/project-init/references/capability-tools.md`) — or install semgrep
directly — `pip install semgrep` (also `pipx install semgrep` or `brew install
semgrep`).** (The direct install command is the fallback.)

Stop.

### 2. Run Semgrep scan

```bash
semgrep scan --config <ruleset> --quiet --json <path>
```

Default ruleset is `auto`. Default path is `.`.

### 3. Parse results

Map each Semgrep finding to an issue:

| Semgrep field        | Output field        |
| -------------------- | ------------------- |
| `check_id`           | `ruleId`            |
| `extra.severity`     | `severity`          |
| `path`               | `file`              |
| `start.line`         | `line`              |
| `extra.message`      | `message`           |
| `extra.metadata.cwe` | `cwe` (if present)  |

Severity mapping:

| Semgrep severity | Output severity |
| ---------------- | --------------- |
| ERROR            | error           |
| WARNING          | warning         |
| INFO             | suggestion      |

### 4. Output JSON

```json
{
  "status": "pass|warn|fail",
  "issues": [
    {
      "severity": "error|warning|suggestion",
      "file": "<path>",
      "line": 0,
      "ruleId": "<check_id>",
      "message": "<description>",
      "cwe": "<CWE-ID>",
      "suggestedFix": "<fix>"
    }
  ],
  "summary": "<N findings: N errors, N warnings, N suggestions>"
}
```

Status: `fail` if any errors, `warn` if warnings but no errors,
`pass` if clean.

## Common Rulesets

| Ruleset            | Description                                 |
| ------------------ | ------------------------------------------- |
| `auto`             | Auto-detect language, use recommended rules |
| `p/javascript`     | JavaScript-specific rules                   |
| `p/typescript`     | TypeScript-specific rules                   |
| `p/react`          | React-specific rules                        |
| `p/nodejs`         | Node.js security rules                      |
| `p/security-audit` | General security audit                      |
| `p/owasp-top-ten`  | OWASP Top 10 vulnerabilities                |
| `p/ci`             | Rules suitable for CI/CD                    |
| `p/default`        | Semgrep default ruleset                     |
