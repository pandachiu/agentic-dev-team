# Workflow: dev-team:setup

Source: [plugins/dev-team/skills/setup/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/setup/SKILL.md). Source SHA-256: `069a2e9fa906e5010d773a625e35323d67ebd16ed775e706fa38cf3c0d93517e`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:setup [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[--yes] [--dry-run] [--autocompact-pct N] [--no-autocompact]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/setup/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Set up a repository for Codex engineering workflows

1. Resolve the repository and existing `AGENTS.md`, `.agents/skills`,
   `.codex/config.toml`, CI and build manifests. Do not overwrite them.
2. Invoke `dev-team:project-init` for stack/tool inventory, carrying through
   `--dry-run` and the user's explicitly authorised installation scope.
3. Use `adt.py doctor --repo <repo> --json` to check the pack and runtime.
4. Prepare additive, repository-relevant guidance: real test/lint/build
   commands, architecture constraints and evidence requirements. Merge into
   an existing `AGENTS.md` only when setup includes that change; otherwise
   present the proposed block. Keep machine paths and secrets out of shared files.
5. Offer role export only if persistent native agents are wanted. Use
   `adt.py export-agents <destination>` for current TOML templates; inspect
   the output and merge selected roles into `.codex/agents/`. Native prompt
   delegation works without installing all roles.
6. Use the pack's local plugin installer for optional lifecycle hooks, after
   confirming the client's supported hook configuration and trust controls.
   A skill-only installation remains useful but cannot claim hook enforcement.
7. Preserve existing test/formatter providers. Add missing mutation tooling
   only for the detected stack and only within the authorised setup scope.
   Inspect package lifecycle scripts and resolve incompatible dependencies;
   never silently disable peer-dependency validation to force an install.
8. Make generated state private to the repository/run. Do not ignore the
   whole `.codex/` tree: shared configuration or agent definitions may belong
   in version control. Propose narrow ignores for generated state only.
9. Report installed tools, changed guidance/configuration, active hooks,
   selected roles and any checks that could not run.

`--dry-run` wins over every mutation flag. `--yes` only carries explicit
user authorisation for the described setup; an unattended session is not
approval. No Claude settings JSON or autocompaction environment variable is
written. For `--autocompact-pct`, explain that the old percentage flag has no
identical Codex contract; inspect current supported configuration rather
than inventing a conversion. `--no-autocompact` leaves host configuration alone.
