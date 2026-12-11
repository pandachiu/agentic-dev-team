# 57-registration Claude-to-Codex hook parity matrix

Pinned source: `b60821654a4396b0dc927706d82fde2eebbcb2c4`. Existing route counts: {'explicit workflow/helper': 37, 'native evidence/state replacement': 4, 'native PreToolUse bridge within active run': 16}.

Each row identifies what remains of that **specific upstream hook**. v0.6 cross-cutting lifecycle observation is **not** a substitute for every source-specific implementation.

| # | Source event | Original hook | Port route | v0.6 overlap / outstanding |
| ---: | --- | --- | --- | --- |
| 1 | SessionStart | `pending_review_notify.py` | explicit workflow/helper | State restoration already mapped |
| 2 | SessionStart | `repo_review_nudge.py` | explicit workflow/helper | State restoration already mapped |
| 3 | SessionStart | `mcp_json_repowise_nudge.py` | explicit workflow/helper | State restoration already mapped |
| 4 | SessionStart | `codegraph_bootstrap.py` | explicit workflow/helper | State restoration already mapped |
| 5 | SessionStart | `autocompact_setup_nudge.py` | explicit workflow/helper | State restoration already mapped |
| 6 | SessionStart | `post_compact_state_reinject.py` | native evidence/state replacement | State restoration already mapped |
| 7 | UserPromptSubmit | `telemetry.py` | explicit workflow/helper | Explicit workflow only; no native automatic equivalent |
| 8 | PreToolUse | `pre_tool_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 9 | PreToolUse | `contract_version_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 10 | PreToolUse | `refactor_test_freeze_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 11 | PreToolUse | `boundary_events_write_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 12 | PreToolUse | `feature_record_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 13 | PreToolUse | `verify_guard_edit_marker.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 14 | PreToolUse | `destructive_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 15 | PreToolUse | `refactor_test_bash_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 16 | PreToolUse | `pre_pr_review.py` | native evidence/state replacement | Existing active-run native bridge/replacements |
| 17 | PreToolUse | `internal_double_gate.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 18 | PreToolUse | `pre_commit_knowledge_index.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 19 | PreToolUse | `telemetry.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 20 | PreToolUse | `verify_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 21 | PreToolUse | `bash_retry_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 22 | PreToolUse | `stryker_xunit_shim_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 23 | PreToolUse | `mutation_testing_smoke_gate.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 24 | PreToolUse | `scan_bash_command_for_banned_scripts.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 25 | PreToolUse | `boundary_events_write_guard.py` | native PreToolUse bridge within active run | Existing active-run native bridge/replacements |
| 26 | PreToolUse | `telemetry.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 27 | PreToolUse | `code_intelligence_nudge.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 28 | PreToolUse | `code_intelligence_nudge.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 29 | PreToolUse | `code_intelligence_nudge.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 30 | PreToolUse | `agent_dispatch_ledger.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 31 | PreToolUse | `checkpoint_dispatch_instrument.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 32 | PreToolUse | `subagent_skill_context.py` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 33 | PostToolUse | `js_fp_review.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 34 | PostToolUse | `token_efficiency_review.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 35 | PostToolUse | `eval_compliance_check.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 36 | PostToolUse | `tdd_guard.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 37 | PostToolUse | `knowledge_index.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 38 | PostToolUse | `skills_index.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 39 | PostToolUse | `mutation_gate.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 40 | PostToolUse | `refactor_test_revert_guard.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 41 | PostToolUse | `version_check.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 42 | PostToolUse | `code_intelligence_turn_mark.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 43 | PostToolUse | `code_intelligence_turn_mark.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 44 | PostToolUse | `phase_marker.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 45 | PostToolUse | `scan_worktree_for_banned_scripts.py` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 46 | SessionEnd | `session_learning_trigger.py` | explicit workflow/helper | v0.6 observes session end; no background learning |
| 47 | Stop | `cost_meter.py` | explicit workflow/helper | v0.6 warns on incomplete gate evidence; no cost telemetry |
| 48 | Stop | `task_completion_metrics.py` | explicit workflow/helper | v0.6 warns on incomplete gate evidence; no cost telemetry |
| 49 | SubagentStop | `cost_meter.py` | explicit workflow/helper | v0.6 records observed native completion, not a review receipt |
| 50 | SubagentStop | `task_completion_metrics.py` | explicit workflow/helper | v0.6 records observed native completion, not a review receipt |
| 51 | SubagentStop | `subagent_completion_guard.py` | explicit workflow/helper | v0.6 records observed native completion, not a review receipt |
| 52 | SubagentStop | `review_verdict_recorder.py` | native evidence/state replacement | v0.6 records observed native completion, not a review receipt |
| 53 | SubagentStop | `acceptance_examination_recorder.py` | native evidence/state replacement | v0.6 records observed native completion, not a review receipt |
| 54 | PreToolUse | `redteam-guard.sh` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 55 | PreToolUse | `agent-dispatch-log.sh` | explicit workflow/helper | Existing active-run native bridge/replacements |
| 56 | PostToolUse | `static-scan-on-edit.sh` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
| 57 | PostToolUse | `agent-dispatch-log.sh` | explicit workflow/helper | v0.6 observes snapshot drift; does not run source-specific scans |
