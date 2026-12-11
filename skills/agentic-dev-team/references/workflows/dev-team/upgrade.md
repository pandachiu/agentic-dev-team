# Workflow: dev-team:upgrade

Source: [plugins/dev-team/skills/upgrade/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/upgrade/SKILL.md). Source SHA-256: `f04da3363a3ed9c9ff5887bd744715d9094e8366645fb5cee53f87170af418e2`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:upgrade [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `(natural-language task)`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/upgrade/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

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
