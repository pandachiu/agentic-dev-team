# Workflow: dev-team:explore

Source: [plugins/dev-team/skills/explore/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/explore/SKILL.md). Source SHA-256: `6352b5ab466d04256224e5153ba336a2e448e2f3153c64421bd556810991421a`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:explore [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `--charter '<goal>' [target] [--probe-budget <n>] [--invariants '<expr,...>'] [--no-adversarial] [--force]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/explore/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Explore

Role: worker. This command is a thin entry point: it parses arguments, runs the
charter-quality + reachability pre-flight, then runs the
[`exploratory-testing`](exploratory-testing.md) skill as the
probe loop. It does not probe directly — the skill owns the protocol.

## Worker constraints

1. Probe a **running** target; do not fix anything. Critical defects go to `dev-team:triage`.
2. Stop at or before the probe budget; always leave a usable (possibly partial) report.
3. **Be concise.** Stream one line per probe to chat; detail lives in the report.

## Parse Arguments

Arguments: $ARGUMENTS

- `--charter '<goal>'` — **required**. `Explore [target] with [approach] to discover [concern]`.
- `target` — URL/endpoint/command under test (may be implied by the charter).
- `--probe-budget <n>` — default `15`.
- `--invariants '<expr,...>'` — per-probe invariants; a violation is Critical-immediate.
- `--no-adversarial` — skip adversarial expansion (on by default).
- `--force` — proceed past a charter-quality warning.

If `--charter` is absent, do not probe and do not write a report — emit exactly:

```
What should I investigate? Provide a charter: --charter '<goal>'
```

## Steps

1. **Charter quality** — evaluate the charter against the field-guide anti-patterns. On a match, emit a one-line warning and prompt to refine or re-run with `--force`; do not probe until acceptable or forced.
2. **Reachability** — baseline-request the target. If unreachable, report the URL + error and stop (no report).
3. **Run the skill** — invoke `exploratory-testing` with the parsed charter, budget, invariants, and flags. It runs the probe loop, adversarial expansion, defect classification, auto-triage, and writes `.dev-team-reports/explore-<YYYYMMDDThhmmss>.md` incrementally — ending with a "Next Exploration" section of 2–3 follow-up charters.

Surface the report path and any triaged defects in chat. On `/stop`, the skill finalizes a partial report.
