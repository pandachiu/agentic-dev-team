# Workflow: dev-team:long-eval

Source: [plugins/dev-team/skills/long-eval/SKILL.md](https://github.com/bdfinst/agentic-dev-team/blob/b60821654a4396b0dc927706d82fde2eebbcb2c4/plugins/dev-team/skills/long-eval/SKILL.md). Source SHA-256: `de6e2986a6d2e7001301b335ffd02829d49c34f2605729943ba5ca4900cfdb45`.

Read and apply the [Codex runtime contract](../../codex-runtime.md) before this reference. Invoke through `$agentic-dev-team dev-team:long-eval [arguments]`. Treat route names as catalogue entries, not shell commands or pretend Skill tools.

Arguments: `[status|ensure-alive] --module <file> --out <dir>`. Component: `assets/plugins/dev-team`.

Resolve `<PACK>` from the installed gateway's directory. Run packaged helpers through `adt.py run-helper <namespace> <relative-script> -- <args>` so component/project/pack roots and the native subprocess bridge are set. Do not assume environment variables are already exported. Read a helper's `--help` before its first use.

Original resource directory: `assets/plugins/dev-team/skills/long-eval/` beneath `<PACK>`. Plain `references/` paths resolve there. Plain component `knowledge/` and `hooks/` paths resolve under `assets/plugins/dev-team/`; resolve a `scripts/` path against the original resource directory first, then the component root, then `assets/upstream/`, using the actual existing file. Fully qualified paths remain explicit.

## Codex-specific execution adjustments

A requested monetary cap is an unmet prerequisite unless actual comparable cost data is available. Use agent_runner.py for real Codex subprocesses; its unknown cost field is not zero. Do not silently replace a dollar budget with token/time/job limits or launch an unbounded run.

# Long (Restart-Durable) Eval

Role: worker + supervisor. Run a checkpointed eval that can resume after
interruption when its files remain available. Automatic relaunch requires a
real supervisor or scheduler available in the current environment.

## Why this exists

Processes and workspaces have different lifetimes across Codex environments.
Do not assume a recycle cadence, persistent scratch storage or an automatic
session wake. For a long-running evaluation:

1. **Checkpoint to disk** at fine granularity, and resume from the checkpoint
   rather than restarting — otherwise every recycle throws the work away.
2. **Be relaunched** after interruption by an available supervisor or by an
   explicit resume request. Record the exact command and output directory so
   the next session can resume without repeating completed samples.

This skill ships both halves so you don't rebuild them:

| File | Role |
|------|------|
| `durable_runner.py` | The engine — grades one cell at a time, checkpoints after **every sample**, resumes at the next unbanked sample. Import it or run via the CLI. |
| `run_eval.py` | CLI supervisor — `run`, `status`, and `ensure-alive` (the guard-relaunch primitive). |

`${ADT_COMPONENT_ROOT}` below is the plugin root; from this repo it is
`plugins/dev-team`.

## The eval module contract

An **eval module** is a plain Python file supplying only the eval-specific
bits. Everything durable is handled for you.

```python
SAMPLES = 5           # optional: trials per cell (majority vote)
WORKERS = 10          # optional: moderate on purpose — see note below

def cells():          # -> list of (key, payload)
    ...               # key = a STABLE string, identical every launch
def sample(payload):  # -> json-serializable; ONE independent trial
    ...
def reduce(samples, key, payload):  # optional -> the cell's record dict
    ...
def finalize(done, out_dir):        # optional -> summary (once all cells bank)
    ...
def flag(record):                   # optional -> bool: force a progress line
    ...
```

`key` is the checkpoint identity — it must be byte-identical across relaunches
(e.g. `f"{fixture}||{variant}"`). `payload` is passed straight to `sample` and
is **never persisted**, so `cells()` reconstructs it each launch.

> **Keep `WORKERS` moderate.** When `sample` collapses a result to a bool, a
> transport error (rate-limit → retries exhausted → False) is indistinguishable
> from a real negative and gets checkpointed as one. Fewer concurrent dispatches
> means fewer such errors. Durability comes from the checkpoint, not the pool
> size — there is no reason to max it out.

## Steps

1. **Write the eval module** against the contract above. Choose an `--out`
   directory under `.codex/evals/<slug>/` on storage known to persist for the
   intended run. Checkpoints survive process restarts only while those files
   survive. Record fixture, model, configuration and module fingerprints;
   use a new output directory when changes invalidate prior samples.

2. **Launch it durably** (backgrounded, from the repo root):

   ```bash
   python3 "${ADT_COMPONENT_ROOT}/skills/long-eval/run_eval.py" ensure-alive \
     --module <path-to-your-module.py> \
     --out .codex/evals/<slug>
   ```

   `ensure-alive` checks for an existing driver and starts a detached process
   when the run is unfinished. Call it serially from one supervisor: process
   discovery is best-effort, not an interprocess lock. Where detached jobs
   cannot persist, use `run` through the host's supported long-running process
   tool and preserve its real process identifier.

3. **On an authorised resume, check and re-run the same `ensure-alive`.** If
   the previous driver stopped, this resumes from the checkpoint. Then report
   progress with `status` (add `--json` for a machine-readable line):

   ```bash
   python3 "${ADT_COMPONENT_ROOT}/skills/long-eval/run_eval.py" status \
     --out .codex/evals/<slug>
   ```

4. **Use an available scheduler only when ongoing monitoring is authorised.**
   Read the actual tool's schema and create a bounded check-in that runs
   `ensure-alive` plus `status`, with a deadline and the terminal conditions
   `DONE` or user cancellation. Verify its returned schedule identifier.
   Follow [long-run waiting](../../../assets/plugins/dev-team/knowledge/long-run-waiting.md).
   If no suitable scheduler or persistent runner is available, report that
   automatic supervision is unavailable and provide the resume command.
   Never invent a wake-up tool or promise background completion.

5. **Report and stop when `DONE`.** When `status` shows `DONE=True`, read
   `summary.json` from the out-dir, report the final result, and **stop
   any actual backstop** using its documented cancellation operation and
   identifier. A `flap`-flagged cell (mixed pass/fail across
   samples) is low-confidence — surface it for quarantine/rewrite rather than
   trusting its verdict.

## Guarantees & limits

- Samples are checkpointed individually, not per-cell. An interruption can
  lose uncheckpointed work from each active worker; it is not limited to one
  sample across the whole run.
- Checkpoint writes are **atomic** (`os.replace`), so a recycle mid-write can
  never truncate `cells.json`/`samples.json`.
- A cell whose `sample` **deterministically raises** never banks and blocks
  completion across relaunches by design — the run surfaces it and the operator
  fixes the module. `ensure-alive` will not paper over a broken eval.
- This supervises **one** eval per `--out` directory; run independent evals in
  separate out-dirs.
