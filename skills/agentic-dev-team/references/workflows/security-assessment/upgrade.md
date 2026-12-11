# Workflow: security-assessment:upgrade

Source: [plugins/security-assessment/commands/upgrade.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/security-assessment/commands/upgrade.md). Source SHA-256: `7f98e78cc9e8f7d6a8aeb9d47a1632f34b2420587f1875c3143c137ede6e75ff`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team security-assessment:upgrade [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/security-assessment`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/security-assessment/commands/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/security-assessment/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Codex-specific execution adjustments

Resolve cross-plugin primitives through the catalogue and assets/plugins/dev-team. Store artifacts in the target run's state/output directory, never the installed pack. Bound tool and reviewer fan-out by actual host concurrency. Validate required phase artifacts on resume; missing inputs cannot be waived merely by a flag.

# Upgrade the Codex pack

Identify the installed Codex pack version with `adt.py version` and its actual
distribution source. A source upstream release is not a release of this port.
Read release notes and compare the target revision before applying an update.

For a local/Git marketplace installation, inspect current `codex plugin` help
and refresh the configured marketplace with `codex plugin marketplace upgrade
<marketplace>`. Use supported installation/update operations for the selected
plugin and verify `codex plugin list` plus the resulting manifest and catalogue.
For a standalone copied skill, replace only that owned skill from an identified
release, preserving deliberate local customisations. Personal saved skills use
the host's Skill Creator lifecycle. Never edit generated plugin caches in place.

Verify compatibility of dependent components and compare the new declared
security primitives contract before running the security pipeline. Run structural
validation and a representative workflow after an update. Report old/new version,
source revision, changed capabilities and any unverified host integration.
Do not auto-enable an update schedule, invent a Codex autoUpdate JSON flag,
silently uninstall/reinstall, copy authentication or publish a new release.
