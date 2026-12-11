# Workflow: marketplace-dev:add-plugin

Source: [plugins/marketplace-dev/skills/add-plugin/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/marketplace-dev/skills/add-plugin/SKILL.md). Source SHA-256: `dd392ed9156929487bc94e9777bb0eb0202ff656f00e67aaae3f3d2f977ff245`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team marketplace-dev:add-plugin [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<name@marketplace> [--repo <owner/repo>]`. Component: `assets/plugins/marketplace-dev`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/marketplace-dev/skills/add-plugin/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/marketplace-dev/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Add a Codex plugin

Resolve the exact plugin and marketplace requested. Inspect the source and
its capabilities, dependencies and existing installation before mutation.
Use the current installed Codex CLI help, then supported commands:

```bash
codex plugin marketplace add <local-path-or-repository>
codex plugin add <plugin>@<marketplace>
```

Reuse an existing marketplace when present. Record the source/ref and plugin
identity in project documentation only if team-replicable setup is requested;
keep machine-specific paths in personal configuration. Existing session
authorisation to install is sufficient; connector authentication and native
hook trust remain owned by the host. Do not transplant tokens or create
Claude `enabledPlugins`/`extraKnownMarketplaces` JSON.

Inspect `codex plugin list` and the next session's skill discovery. Report
installed, configured and discovered as separate observed states. If this
client lacks the plugin CLI, provide the supported local skill-folder route
or the concrete desktop catalogue steps instead of guessing flags.
