# Waiting on long-running work

Use the current host's real process, monitoring and scheduling capabilities.
Do not assume a cloud recycle cadence, automatic wake-up, persisted scratch
storage or a particular scheduling API. A checkpoint survives only if its
storage survives.

| Situation | Mechanism |
| --- | --- |
| A command is still running | Poll its actual process/session identifier with the available tool and bounded waits. |
| Progress is in a log | Read bounded new output and stop on completion, failure, cancellation or deadline. |
| A later or repeated check is requested | Use a documented available scheduler with the status command, actual run identifier and stop conditions. |
| No persistent process or scheduler is available | Save an honest checkpoint and provide the exact resume/status commands. |

Never substitute an unbounded shell sleep or loop for a scheduler. Keep waits
short enough to provide useful progress updates. Do not report a scheduled
check until its tool returns a successful result and identifier.

## Scheduling contract

Read the actual available tool schema. Supply its required fields rather than
inventing a generic wake-up tool or call shape. Include the work to do, how
to locate the exact run, the requested cadence or time, a completion condition
and a deadline. State which durable storage holds the checkpoint. If the
scheduler cannot access that environment, it cannot supervise the process.

Recurring work must be within the user's authorised scope. A request for a
single status check does not imply an indefinite recurring task. On completion
or cancellation, use the scheduler's documented update/delete operation with
the returned identifier and verify the result.

## Resume and cancellation

Inspect checkpoint fingerprints before resuming. Changed fixtures, prompts,
models or grading rules may invalidate partial results. Report missing files,
unknown process state and transport failures separately from failed test cases.

Stopping a monitoring loop does not terminate a worker. Use the actual process
or native-agent cancellation operation when stopping the work itself. Conversely,
do not kill a shared process merely because one monitor has finished.
