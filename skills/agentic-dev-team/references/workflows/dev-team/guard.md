# Workflow: dev-team:guard

Source: [plugins/dev-team/skills/guard/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/guard/SKILL.md). Source SHA-256: `b5061ad5cfeafe4ad3156919b570fd2dba1a14b19d1fd3880739552647f4baf8`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:guard [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `<glob-pattern>`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/guard/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Guard

Change only the current run's careful mode and allowed edit scope. Resolve the repository and active
run first with `adt_runtime.py --repo <repo> run status`. If there is no
active run, create an explicitly named guard run; never attach this change
to an unrelated project or mutate a shared plugin directory.

```bash
python3 <PACK>/scripts/adt_runtime.py --repo <repo> policy guard '<pattern>'
```

For an explicit off request use:

```bash
python3 <PACK>/scripts/adt_runtime.py --repo <repo> policy unguard
```

Preserve shell quoting on glob patterns; do not let the caller's shell
expand them. Multiple patterns are separate arguments. Inspect the returned
policy and report its actual run/repository scope. Native blocking requires
the supported, trusted hook bundle; without that integration this is a
recorded policy that agents must follow, not an enforced filesystem sandbox.
Disabling this policy does not disable the host's permissions or safety rules.
