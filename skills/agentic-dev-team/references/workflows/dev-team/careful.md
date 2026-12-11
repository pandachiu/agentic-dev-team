# Workflow: dev-team:careful

Source: [plugins/dev-team/skills/careful/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/careful/SKILL.md). Source SHA-256: `299ed8aa5627d4531ae51f0851923c55159822221b1a7f96570678463b6cfb45`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:careful [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[off]`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/careful/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

# Careful

Change only the current run's destructive-command policy. Resolve the repository and active
run first with `adt_runtime.py --repo <repo> run status`. If there is no
active run, create an explicitly named guard run; never attach this change
to an unrelated project or mutate a shared plugin directory.

```bash
python3 <PACK>/scripts/adt_runtime.py --repo <repo> policy careful on
```

For an explicit off request use:

```bash
python3 <PACK>/scripts/adt_runtime.py --repo <repo> policy careful off
```

Preserve shell quoting on glob patterns; do not let the caller's shell
expand them. Multiple patterns are separate arguments. Inspect the returned
policy and report its actual run/repository scope. Native blocking requires
the supported, trusted hook bundle; without that integration this is a
recorded policy that agents must follow, not an enforced filesystem sandbox.
Disabling this policy does not disable the host's permissions or safety rules.
