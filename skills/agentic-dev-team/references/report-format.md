# Review report

Lead with the result and actionable findings. Use a clean result when justified; do not pad with generic advice. Keep the default report concise, expanding for consequential findings.

## Result

- **Changes recommended:** one or more evidenced, actionable problems.
- **No actionable findings:** none found in the inspected material; include verification limits.
- **Review incomplete:** missing/stale material prevents a meaningful conclusion on the requested scope. Preserve any findings already supported.

Separately state **Verification: completed / partial / not run**, scoped to the checks selected. Missing target-runtime execution can make verification partial even when static review is complete. None of these labels is an approval, security certification or passing required CI check.

## Findings first

For each finding:

**[High/Medium/Low] Short action-oriented title**, `path:line-range`

Explain the triggering condition, introduced/exposed change and consequence. Provide code/test/official-source evidence and whether reproduced or statically established. Recommend a focused correction. Use the selected file version's line numbers; identify related unchanged locations when needed. Mark a location as approximate if the source format cannot provide exact lines.

Use **Critical** only for an evidenced immediate, severe failure requiring urgent intervention; **High** for a material release blocker, loss of access/data or exploit; **Medium** for a consequential defect in a narrower supported path; **Low** for a real but limited-impact defect. Calibrate impact to reachable conditions. Keep speculative questions and style preferences out of the findings list.

## Scope and evidence

Include a compact record of:

- Repository/PR, comparison, resolved base/head and included local changes; snapshot digest if captured.
- Review mode: independent subagents with actual roles completed, or single-agent. List missing requested perspectives.
- Checks: exact command, relevant environment/runtime, outcome and what it establishes. Observed CI runs must identify the commit and remain separate from local execution.
- Material coverage gaps: excluded/unreadable files, unavailable runtime/dependencies, unexecuted integration paths or unavailable migration documentation.
- Whether the snapshot remained stable. Re-review changed material or mark findings stale.

Prefer a small check table when several commands ran. Do not paste large logs, secrets, raw transcripts or duplicate findings. Report unknowns as unknowns. Return the report to the user; do not publish it to a PR unless requested.
