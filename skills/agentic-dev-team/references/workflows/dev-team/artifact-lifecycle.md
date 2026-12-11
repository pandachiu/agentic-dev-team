# Workflow: dev-team:artifact-lifecycle

Source: [plugins/dev-team/skills/artifact-lifecycle/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/artifact-lifecycle/SKILL.md). Source SHA-256: `fd268f1c5998aec2f34d41f0c6577a321c293a28c0c196d30017f3d455618a18`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:artifact-lifecycle [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/artifact-lifecycle/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Artifact lifecycle

Read real usage records for this pack and any explicitly supplied host
inventory. Classify a recorded artifact as active when used within 30 days,
stale at 30 days and an archive candidate at 90 days. Never classify an
unobserved artifact as unused: incomplete collection is a coverage gap.

Honour explicitly pinned skills/roles. Report last use, event coverage,
workflow dependencies and the reason for each proposal. A frequently called
internal dependency may not appear as a top-level invocation; include
dependency evidence before proposing removal.

Propose disabling a local skill through the host's actual supported skill
configuration, or update the pack's project-level routing preferences.
Project prose alone does not uninstall a skill. Personal saved skill removal
uses the host's Skill Creator lifecycle; never edit generated plugin caches.
Apply only requested changes, preserve a recovery path and verify discovery.
