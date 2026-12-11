# Review roles and dispatch contract

Use role instructions as task prompts for native subagents. These files are not automatically registered custom agents. No model name, provider SDK, persistent profile or additional connector is required.

## Shared instructions for every reviewer

Review only the supplied scope and selected snapshot. Read applicable project guidance. Inspect the raw diff, resulting code and relevant dependencies/callers. Preserve source and Git state. Run only bounded checks within the review authority; report exact commands, exits and environment. Do not delegate further or see other reviewers' conclusions before producing your findings.

Return zero or more actionable findings plus coverage notes. For each finding provide severity, current file/line location, triggering condition, failure mechanism, concrete impact, introduced/exposed cause, evidence and a focused correction. State reproduction status and any assumption. Put uncertain questions in coverage notes. Do not invent findings to fill a quota.

The coordinator supplies: repository/PR; resolved base/head/merge-base or local scope; snapshot identity; relevant changed paths; known intent/acceptance criteria; existing check commands; role-specific focus. Each reviewer may inspect surrounding unchanged files needed to trace the effect. Do not duplicate the entire codebase or transcript into each prompt.

## Correctness and compatibility

Trace observable behaviour, API/data contracts, error paths, boundary conditions, state transitions and concurrency where touched. Identify assumptions invalidated by runtime, framework or dependency changes. Check exact version-dependent claims against official documentation. An old call site newly broken by a changed dependency is in scope. Explain how the failure is reachable; a suspicious pattern alone is insufficient.

## Verification and delivery

Check whether the existing evidence exercises the changed behaviour under the intended runtime. Compare manifests, lockfiles, scripts, CI, build/final images, workers and deployment configuration when present. Trace module entrypoints and generated/native artefacts. Distinguish configured CI, observed CI for this commit, and checks personally executed. A green unit suite is not evidence that a different entrypoint works. Flag demonstrable deployment/build defects; list absent validation separately.

## Security and data integrity

Select this role when changes affect authentication/authorisation, tenant boundaries, parsing/untrusted inputs, cryptography, secrets, dependency provenance, install hooks, database writes or other material trust boundaries. Trace inputs, privileges and sinks. Require an exploitable or otherwise concrete failure path and realistic impact. Verify current advisories against the exact package/version before claiming vulnerability. Avoid unsupported CVE labels and generic hardening suggestions.

## Proportional selection

- Tiny, low-risk change: one reviewer or the coordinator's clearly labelled single-agent review.
- Non-trivial change or upgrade: correctness/compatibility and verification/delivery independently.
- Relevant security/data boundary: add the security role, within available concurrency.

If agents are unavailable, cover the relevant perspectives sequentially yourself and report single-agent mode. If a reviewer fails or returns incomplete work, retry only where useful; do not fabricate completion. An explicit request for independent review remains unmet until another agent actually reviews the evidence.
