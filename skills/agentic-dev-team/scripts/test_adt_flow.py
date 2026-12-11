"""Disposable Git/real-command tests of the v0.7 coordinator. No model calls.

The IDs used below are synthetic test identities, NOT observed host subagents.
They validate receipt/state logic only. Live native agent dispatch is a separate
Codex Desktop acceptance test.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("adt_flow.py")


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="adt-flow-fixture-")
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_TERMINAL_PROMPT="0")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.repo / "tests").mkdir()
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b\n")
        (self.repo / "tests/test_calc.py").write_text("import unittest\nfrom calc import add\nclass T(unittest.TestCase):\n    def test_add(self): self.assertEqual(add(2,3),5)\n")
        (self.repo / ".gitignore").write_text("__pycache__/\n*.pyc\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.git("checkout", "-qb", "feature/fixture")
        self.meta = self.repo / ".git"
        self.plan = self.meta / "plan.md"
        self.plan.write_text("# Change plan\nAdd subtraction with happy, error and edge test coverage.\n")
        self.reports = {}
        for role in ("design", "acceptance", "spec", "quality", "strategic", "correctness", "security", "ux", "parallelization"):
            report = self.meta / (role + ".md")
            report.write_text("Fixture review for " + role + ": scoped to plan and test evidence.\n")
            self.reports[role] = report

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        cp = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(self.repo), *args],
                            env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if cp.returncode:
            raise AssertionError(cp.stderr)
        return cp.stdout

    def cli(self, *args, exit=0):
        cp = subprocess.run([sys.executable, "-B", str(SCRIPT), "--repo", str(self.repo), *args],
                            env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35)
        self.assertEqual(cp.returncode, exit, f"COMMAND {args}\nSTDOUT {cp.stdout}\nSTDERR {cp.stderr}")
        return json.loads(cp.stdout or cp.stderr)

    def initialise(self, *, allow=None, max_revisions=2, check_command=None):
        argv = ["start", "--goal", "Add subtraction", "--base", self.base,
                "--expected-head", self.base, "--check", "test", "--max-revisions", str(max_revisions)]
        if allow:
            for pattern in allow:
                argv.extend(["--allow", pattern])
        self.cli(*argv)
        self.cli("plan", "submit", "--file", str(self.plan))
        if check_command is None:
            check_command = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
        self.cli("check", "bind", "test", "--", *check_command)
        return self.cli("status")

    def review(self, stage, role, snapshot, *, verdict="pass", identity=None, mode="independent", exit=0):
        if stage == "review":
            token = self.cli("status")["review_token"]
            self.reports[role].write_text(
                "Fixture independent " + role + " review for completed snapshot\n"
                + "ADT-Review-Token: " + token + "\n"
            )
        elif stage == "plan":
            status = self.cli("status")
            if status["selected_profile"] or status["amendment_count"]:
                self.reports[role].write_text(
                    "Fixture independent " + role + " reviewed current plan/assessment\n"
                    + "ADT-Plan-Token: " + status["plan_review_token"] + "\n"
                )
        argv = [stage, "review" if stage == "plan" else "record", "--role", role,
                "--agent-id", identity or "fixture-" + role, "--snapshot", snapshot,
                "--report", str(self.reports[role]), "--verdict", verdict, "--mode", mode]
        return self.cli(*argv, exit=exit)

    def accept_plan(self):
        scope = self.cli("status")["current_snapshot"]["sha256"]
        self.review("plan", "design", scope)
        self.review("plan", "acceptance", scope)
        self.cli("plan", "accept", "--approval-note", "Fixture operator expressly approved plan")

    def write_good(self):
        (self.repo / "calc.py").write_text("def add(a, b):\n    return a + b\ndef subtract(a, b):\n    return a - b\n")
        (self.repo / "tests/test_calc.py").write_text("import unittest\nfrom calc import add, subtract\nclass T(unittest.TestCase):\n    def test_add(self): self.assertEqual(add(2,3),5)\n    def test_subtract(self): self.assertEqual(subtract(5,2),3)\n")

    def run_test(self, exit=0):
        return self.cli("check", "run", "test", "--timeout", "15", "--",
                        sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v", exit=exit)

    def to_review(self):
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Added subtract and tests")
        self.run_test()
        return self.cli("verify", "seal")["snapshot"]

    def create_policy(self, **risks):
        from adt_policy import RISK_KEYS
        risk = {key: False for key in RISK_KEYS}
        risk.update(risks)
        value = {"schema": 1,
                 "complexity": {"slices": 1, "waves": 1, "files": 2, "complex_steps": 0, "parallel_waves": 0},
                 "risks": risk, "evidence": {k: "source: calc.py:1" for k, v in risk.items() if v}}
        path = self.meta / "assessment.json"
        path.write_text(json.dumps(value))
        return path

    def initialise_adaptive(self, policy):
        self.cli("start", "--goal", "Add subtraction", "--base", self.base,
                 "--expected-head", self.base, "--check", "test")
        self.cli("plan", "submit", "--file", str(self.plan), "--assessment", str(policy))
        self.cli("check", "bind", "test", "--", sys.executable, "-B", "-m",
                 "unittest", "discover", "-s", "tests", "-v")
        return self.cli("status")

    def test_adaptive_fast_reduces_reviewers_but_keeps_receipts(self):
        current = self.initialise_adaptive(self.create_policy())
        self.assertEqual(current["selected_profile"]["profile"], "fast")
        self.assertEqual(current["required_plan_roles"], ["acceptance"])
        self.assertEqual(current["required_code_roles"], ["quality"])
        self.assertEqual(len(self.cli("dispatch", "--stage", "plan")["agents"]), 1)
        snap = current["current_snapshot"]["sha256"]
        self.review("plan", "design", snap, exit=2)
        self.review("plan", "acceptance", snap)
        self.cli("plan", "accept", "--approval-note", "User approved fast plan")
        final = self.to_review()
        self.assertEqual(len(self.cli("dispatch", "--stage", "review")["agents"]), 1)
        self.review("review", "quality", final)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")
        self.assertEqual(self.cli("status")["outcome"], "PASS")

    def test_adaptive_high_risk_requires_correctness_and_strategic(self):
        policy = self.create_policy(runtime_upgrade=True, persistent_state=True, hard_rollback=True)
        doc = json.loads(policy.read_text())
        doc["complexity"].update(slices=6, waves=6, files=111, complex_steps=4)
        policy.write_text(json.dumps(doc))
        current = self.initialise_adaptive(policy)
        self.assertEqual(current["selected_profile"]["profile"], "assured")
        self.assertEqual(current["required_plan_roles"], ["acceptance", "design", "strategic"])
        self.assertEqual(current["required_code_roles"], ["spec", "quality", "correctness"])
        snap = current["current_snapshot"]["sha256"]
        self.review("plan", "acceptance", snap)
        self.review("plan", "design", snap)
        self.cli("plan", "accept", "--approval-note", "No strategic signoff yet", exit=2)
        self.review("plan", "strategic", snap)
        self.cli("plan", "accept", "--approval-note", "Approved scope")
        final = self.to_review()
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.cli("review", "decide", exit=2)
        self.review("review", "correctness", final)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")

    def test_assessment_tamper_after_pass_revokes_success(self):
        assessment = self.create_policy()
        state = self.initialise_adaptive(assessment)
        snap = state["current_snapshot"]["sha256"]
        self.review("plan", "acceptance", snap)
        self.cli("plan", "accept", "--approval-note", "Approved")
        final = self.to_review()
        self.review("review", "quality", final)
        self.cli("review", "decide")
        assessment.write_text(assessment.read_text() + " ")
        self.assertEqual(self.cli("status")["outcome"], "INCOMPLETE")

    def test_failed_verification_has_controlled_repair_transition(self):
        self.initialise(max_revisions=1)
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text("def add(a,b): return a+b\ndef subtract(a,b): return 999\n")
        (self.repo / "tests/test_calc.py").write_text(
            "import unittest\nfrom calc import subtract\nclass T(unittest.TestCase):\n"
            " def test_sub(self): self.assertEqual(subtract(5,2),3)\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Broken")
        self.run_test(exit=1)
        self.cli("build", "repair", "--agent-id", "different-writer", "--reason", "Fix failure", exit=2)
        moved = self.cli("build", "repair", "--agent-id", "fixture-writer", "--reason", "Test failed")
        self.assertEqual(moved["phase"], "revisions-required")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Fixed")
        self.cli("verify", "seal", exit=2)
        self.run_test()
        final = self.cli("verify", "seal")["snapshot"]
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")
        self.cli("build", "repair", "--agent-id", "fixture-writer", "--reason", "No", exit=2)

    def test_changes_requested_by_single_spec_reviewer_can_enter_rework(self):
        self.initialise(max_revisions=1)
        self.accept_plan()
        final = self.to_review()
        self.review("review", "spec", final, verdict="changes")
        result = self.cli("review", "decide", exit=1)
        self.assertEqual(result["phase"], "revisions-required")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text((self.repo / "calc.py").read_text() + "# second cycle\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Completed rework")
        self.run_test()
        final = self.cli("verify", "seal")["snapshot"]
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")

    def test_amended_plan_requires_fresh_challenge_and_verification(self):
        self.initialise(max_revisions=2)
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text("def add(a,b): return a+b\ndef subtract(a,b): return 999\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Partial")
        newplan = self.meta / "amended.md"
        newplan.write_text("# Amended plan\nBounded compatibility change and unchanged check contract.\n")
        outcome = self.cli("plan", "amend", "--file", str(newplan), "--reason", "New compatibility issue")
        self.assertEqual(outcome["outcome"], "INCOMPLETE")
        self.cli("plan", "accept", "--approval-note", "Unreviewed attempt", exit=2)
        snap = self.cli("status")["current_snapshot"]["sha256"]
        self.review("plan", "design", snap)
        self.review("plan", "acceptance", snap)
        self.cli("plan", "accept", "--approval-note", "Fresh user approval")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Fixed under amended plan")
        self.cli("verify", "seal", exit=2)
        self.run_test()
        final = self.cli("verify", "seal")["snapshot"]
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")
        self.assertEqual(self.cli("status")["amendment_count"], 1)

    def test_reviewed_one_file_scope_extension_without_new_run(self):
        self.initialise(allow=["calc.py", "tests/*"])
        self.accept_plan()
        prior = self.cli("status")["run_id"]
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        newplan = self.meta / "scope-extension.md"
        newplan.write_text("# Approved correction\nAdd the explicitly named source file and verify it.\n")
        amendment = self.cli("plan", "amend", "--file", str(newplan), "--reason", "Discovered bounded Console.php correction", "--allow", "src/Console.php")
        self.assertEqual(amendment["phase"], "plan-review")
        current = self.cli("status")
        self.assertEqual(current["run_id"], prior)
        self.assertEqual(current["amendment_count"], 1)
        self.assertEqual(current["check_status"]["test"], "missing")
        self.cli("plan", "accept", "--approval-note", "No fresh reviewer", exit=2)
        snap = current["current_snapshot"]["sha256"]
        self.review("plan", "design", snap)
        self.review("plan", "acceptance", snap)
        self.cli("plan", "accept", "--approval-note", "Operator approved one exact new path")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "src").mkdir()
        (self.repo / "src/Console.php").write_text("<?php // compatible migration connection\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Added scoped source file")
        self.run_test()
        sealed = self.cli("verify", "seal")["snapshot"]
        self.review("review", "spec", sealed)
        self.review("review", "quality", sealed)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")

    def test_scope_amend_rejects_broad_glob_and_traversal(self):
        self.initialise(allow=["calc.py"])
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        amended = self.meta / "amended.md"
        amended.write_text("# Correction\n")
        for invalid in ("src/**", "../elsewhere.py", "/tmp/other.py", "src/../../data.py", ".git/state.json"):
            failed = self.cli("plan", "amend", "--file", str(amended), "--reason", "Attempt unsafe extension", "--allow", invalid, exit=2)
            self.assertIn("scope", failed["error"].lower()) if "scope" in failed["error"].lower() else self.assertIn("safe", failed["error"].lower())
        self.assertEqual(self.cli("status")["amendment_count"], 0)

    def test_review_packet_uses_direct_quality_gate_not_orchestrator(self):
        self.initialise()
        self.accept_plan()
        self.to_review()
        roles = {entry["role"]: entry for entry in self.cli("dispatch", "--stage", "review")["agents"]}
        self.assertEqual(roles["quality"]["role_id"], "dev-team:quality-gate-review")
        self.assertIn("quality-gate-review.md", roles["quality"]["role_source"])
        self.assertNotEqual(roles["quality"]["role_id"], "dev-team:quality-reviewer")


    def test_open_implementation_amendment_can_be_revised_without_replacing_run(self):
        # Real Git + native CLI regression of the Talkdesk R3 -> R4 state edge.
        self.initialise(allow=["calc.py", "tests/*"])
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        source_before = (self.repo / "calc.py").read_bytes()
        first = self.meta / "r3.md"
        first.write_text("# First implementation amendment\nPrivate install contract\n")
        self.cli("plan", "amend", "--file", str(first), "--reason", "Runtime compatibility issue")
        initial_status = self.cli("status")
        self.assertEqual(initial_status["phase"], "plan-review")
        first_token = initial_status["plan_review_token"]
        first_snap = initial_status["current_snapshot"]["sha256"]
        next_plan = self.meta / "r4.md"
        next_plan.write_text("# Revised installation contract\nUse a file-only credential secret\n")
        # Submit must still reject already implemented source: no planning shortcut.
        rejected = self.cli("plan", "submit", "--file", str(next_plan), exit=2)
        self.assertIn("Planning modified source", rejected["error"])
        revised = self.cli("plan", "amend", "--file", str(next_plan),
                           "--reason", "Correct private dependency credential transport")
        self.assertEqual(revised["phase"], "plan-review")
        status = self.cli("status")
        self.assertEqual(status["amendment_count"], 2)
        self.assertEqual(status["current_snapshot"]["sha256"], first_snap)
        self.assertNotEqual(status["plan_review_token"], first_token)
        self.assertEqual((self.repo / "calc.py").read_bytes(), source_before)
        self.assertEqual(status["plan_reviews"], {})
        # R4 replaces one of R3's command contracts before new reviewers sign.
        rebound = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v", "--failfast"]
        self.cli("check", "bind", "test", "--", *rebound)
        self.cli("plan", "accept", "--approval-note", "No fresh reviews", exit=2)
        self.review("plan", "design", first_snap)
        self.review("plan", "acceptance", first_snap)
        self.cli("plan", "accept", "--approval-note", "Explicit revised approval")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text((self.repo / "calc.py").read_text() + "\n# reviewed amendment applied\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Finalised reviewed amendment")
        self.cli("verify", "seal", exit=2)  # Old receipts cannot count.
        self.cli("check", "run", "test", "--timeout", "15", "--", *rebound)
        final = self.cli("verify", "seal")["snapshot"]
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")

    def test_open_amendment_rejects_source_drift_without_changing_ledger(self):
        self.initialise(allow=["calc.py", "tests/*"])
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        first = self.meta / "r3.md"
        first.write_text("# Revised plan\n")
        self.cli("plan", "amend", "--file", str(first), "--reason", "Real integration amendment")
        before = self.cli("status")
        revised = self.meta / "r4.md"
        revised.write_text("# Next plan\n")
        (self.repo / "calc.py").write_text((self.repo / "calc.py").read_text() + "\n# unauthorised drift\n")
        rejected = self.cli("plan", "amend", "--file", str(revised),
                            "--reason", "Attempt after source drift", exit=2)
        self.assertIn("source head/index/files changed", rejected["error"].lower())
        after = self.cli("status")
        self.assertEqual(after["amendment_count"], before["amendment_count"])
        self.assertEqual(after["plan_review_token"], before["plan_review_token"])

    def test_amendment_rejects_replayed_planning_report_even_if_source_same(self):
        state = self.initialise_adaptive(self.create_policy())
        snap = state["current_snapshot"]["sha256"]
        self.review("plan", "acceptance", snap)
        previous = self.reports["acceptance"].read_text()
        self.cli("plan", "accept", "--approval-note", "Approved initial assessment")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        newplan = self.meta / "amended.md"
        newplan.write_text("# Revised acceptance\nNew condition and unchanged build scope.\n")
        value = self.cli("plan", "amend", "--file", str(newplan),
                         "--assessment", str(self.meta / "assessment.json"),
                         "--reason", "Discovered an acceptance gap")
        self.assertEqual(value["phase"], "plan-review")
        # An old file/report cannot become a fresh independent review merely
        # by presenting the same source snapshot and its old content.
        self.reports["acceptance"].write_text(previous)
        replay = self.cli("plan", "review", "--role", "acceptance", "--agent-id", "new-native-agent",
                          "--snapshot", snap, "--report", str(self.reports["acceptance"]),
                          "--verdict", "pass", "--mode", "independent", exit=2)
        self.assertIn("revision token", replay["error"])
        self.cli("plan", "accept", "--approval-note", "Old review is not sufficient", exit=2)
        self.review("plan", "acceptance", snap)
        self.cli("plan", "accept", "--approval-note", "Fresh approved amendment")

    def test_plan_amendment_cannot_remove_high_risk_reviewer(self):
        assessment = self.create_policy(runtime_upgrade=True, major_dependency_changes=True)
        state = self.initialise_adaptive(assessment)
        snap = state["current_snapshot"]["sha256"]
        for role in state["required_plan_roles"]:
            self.review("plan", role, snap)
        self.cli("plan", "accept", "--approval-note", "Initial high-risk decision")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        newplan = self.meta / "amended.md"
        newplan.write_text("New requested scope\n")
        clean = self.create_policy()
        blocked = self.cli("plan", "amend", "--file", str(newplan),
                           "--assessment", str(clean), "--reason", "Requested fewer reviews", exit=2)
        self.assertIn("downgrade", blocked["error"])

    def test_complete_plan_build_check_independent_review(self):
        self.initialise(allow=["calc.py", "tests/*"])
        plan_wave = self.cli("dispatch", "--stage", "plan")
        self.assertEqual(plan_wave["status"], "prepared_not_dispatched")
        self.assertEqual(len(plan_wave["agents"]), 2)
        self.accept_plan()
        self.assertEqual(len(self.cli("dispatch", "--stage", "build")["agents"]), 1)
        final = self.to_review()
        wave = self.cli("dispatch", "--stage", "review")
        self.assertEqual(len(wave["agents"]), 2)
        self.assertTrue(all(x["scope_snapshot"] == final and x["read_only"] for x in wave["agents"]))
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        done = self.cli("review", "decide")
        self.assertEqual((done["outcome"], done["published"]), ("PASS", False))
        self.assertEqual(self.cli("status")["outcome"], "PASS")
        self.cli("build", "start", "--agent-id", "another-writer", exit=2)
        self.assertFalse((self.repo / ".git/agentic-dev-team/active.json").is_symlink())

    def test_missing_plan_review_and_identity_collision_block(self):
        self.initialise()
        snap = self.cli("status")["current_snapshot"]["sha256"]
        self.review("plan", "design", snap, identity="same")
        self.review("plan", "acceptance", snap, identity="same", exit=2)
        missing = self.cli("plan", "accept", "--approval-note", "Fixture decision", exit=2)
        self.assertEqual(missing["outcome"], "INCOMPLETE")

    def test_plan_modified_needs_fresh_challenge(self):
        self.initialise()
        snap = self.cli("status")["current_snapshot"]["sha256"]
        self.review("plan", "design", snap)
        self.plan.write_text("Changed scope\n")
        self.cli("plan", "accept", "--approval-note", "Fixture decision", exit=2)
        self.cli("plan", "submit", "--file", str(self.plan))
        result = self.cli("status")
        self.assertFalse(result["plan_reviews"])

    def test_real_failure_then_rerun_required(self):
        self.initialise()
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text("def add(a,b): return a+b\ndef subtract(a,b): return 999\n")
        (self.repo / "tests/test_calc.py").write_text("import unittest\nfrom calc import subtract\nclass T(unittest.TestCase):\n def test_sub(self): self.assertEqual(subtract(5,2),3)\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Bad implementation fixture")
        failed = self.run_test(exit=1)
        self.assertEqual(failed["status"], "failed")
        verdict = self.cli("verify", "seal", exit=1)
        self.assertEqual(verdict["outcome"], "FAIL")
        self.write_good()
        self.cli("verify", "seal", exit=2)

    def test_reviewer_changes_trigger_bounded_revisions(self):
        self.initialise(max_revisions=1)
        self.accept_plan()
        final = self.to_review()
        self.review("review", "spec", final, verdict="changes")
        self.review("review", "quality", final)
        result = self.cli("review", "decide", exit=1)
        self.assertEqual(result["phase"], "revisions-required")
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text((self.repo / "calc.py").read_text() + "\n# second pass\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Addressed review and updated source")
        self.cli("verify", "seal", exit=2)  # Old test receipt is stale.
        self.run_test()
        final = self.cli("verify", "seal")["snapshot"]
        self.cli("review", "decide", exit=2)  # Must dispatch new reviews, not promote old.
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.assertEqual(self.cli("review", "decide")["outcome"], "PASS")
        self.assertEqual(self.cli("status")["cycle"], 2)

    def test_writer_cannot_self_review_and_sibling_ids_must_differ(self):
        self.initialise()
        self.accept_plan()
        final = self.to_review()
        self.review("review", "spec", final, identity="fixture-writer", exit=2)
        self.review("review", "spec", final, identity="same-reviewer")
        self.review("review", "quality", final, identity="same-reviewer", exit=2)
        self.review("review", "quality", final, identity="other-reviewer", mode="single")
        incomplete = self.cli("review", "decide", exit=2)
        self.assertEqual(incomplete["outcome"], "INCOMPLETE")

    def test_edit_after_seal_invalidates_reviews(self):
        self.initialise()
        self.accept_plan()
        final = self.to_review()
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        (self.repo / "calc.py").write_text((self.repo / "calc.py").read_text() + "\n# unreviewed edit\n")
        self.cli("review", "decide", exit=2)
        self.assertEqual(self.cli("status")["outcome"], "INCOMPLETE")

    def test_changed_report_after_accept_revokes_pass(self):
        self.initialise()
        self.accept_plan()
        final = self.to_review()
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.cli("review", "decide")
        self.reports["quality"].write_text("Tampered review\n")
        self.assertEqual(self.cli("status")["outcome"], "INCOMPLETE")

    def test_missing_check_receipt_does_not_seal(self):
        self.initialise()
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Implementation")
        self.cli("verify", "seal", exit=2)
        self.run_test()
        data = self.cli("verify", "seal")
        self.assertEqual(data["outcome"], "PASS")

    def test_out_of_scope_edit_rejected(self):
        self.initialise(allow=["calc.py"])
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Outside file policy", exit=2)

    def test_ignored_check_script_change_invalidates_receipt(self):
        # The ignored executable is declared before plan review and approval.
        tool_dir = self.repo / "__pycache__"
        tool_dir.mkdir(exist_ok=True)
        tool = tool_dir / "check.py"
        tool.write_text("print('ok')\n")
        self.initialise(check_command=[sys.executable, "-B", str(tool)])
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Complete")
        # Ignored tools are not in the Git source snapshot; direct tool hashing closes that gap.
        self.cli("check", "run", "test", "--timeout", "15", "--",
                 sys.executable, "-B", str(tool))
        tool.write_text("print('changed')\n")
        result = self.cli("verify", "seal", exit=2)
        self.assertEqual(result["outcome"], "INCOMPLETE")
        self.assertTrue(any("Executable/script changed" in reason for reason in result["reasons"]))

    def test_plan_can_live_inside_source_if_only_plan_changed(self):
        self.cli("start", "--goal", "Add subtraction", "--base", self.base,
                 "--expected-head", self.base, "--check", "test")
        source_plan = self.repo / "plans" / "feature.md"
        source_plan.parent.mkdir()
        source_plan.write_text("# Reviewed change plan\nImplement subtraction\n")
        result = self.cli("plan", "submit", "--file", str(source_plan))
        self.assertEqual(result["changed_paths"], ["plans/feature.md"])
        self.assertEqual(self.cli("status")["phase"], "plan-review")

    def test_writer_cannot_be_plan_reviewer(self):
        self.initialise()
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-design", exit=2)

    def test_direct_publishing_command_is_not_quality_check(self):
        self.initialise()
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        self.write_good()
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Complete")
        for argv in (("git", "push"), ("gh", "pr", "create"), ("npm", "install"),
                     ("docker", "compose", "up"), ("kubectl", "apply")):
            blocked = self.cli("check", "run", "test", "--", *argv, exit=2)
            self.assertIn("publishing/mutating", blocked["error"])
        self.cli("verify", "seal", exit=2)

    def test_check_substitution_after_failure_rejected(self):
        self.initialise()
        self.accept_plan()
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text("def add(a,b): return a+b\ndef subtract(a,b): return 999\n")
        (self.repo / "tests/test_calc.py").write_text(
            "import unittest\nfrom calc import subtract\nclass T(unittest.TestCase):\n"
            " def test_sub(self): self.assertEqual(subtract(5,2),3)\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Broken implementation")
        self.run_test(exit=1)
        rejected = self.cli("check", "run", "test", "--", sys.executable, "-B", "-c",
                            "import ast;ast.parse(open('calc.py').read())", exit=2)
        self.assertIn("pre-approved exact command", rejected["error"])
        self.assertEqual(self.cli("verify", "seal", exit=1)["outcome"], "FAIL")

    def test_accepted_plan_and_plan_review_changes_revoke_pass(self):
        self.initialise(); self.accept_plan()
        final = self.to_review()
        self.review("review", "spec", final)
        self.review("review", "quality", final)
        self.cli("review", "decide")
        self.plan.write_text("Tampered plan after PASS\n")
        self.assertEqual(self.cli("status")["outcome"], "INCOMPLETE")
        self.plan.write_text("# Change plan\nAdd subtraction with happy, error and edge test coverage.\n")
        self.assertEqual(self.cli("status")["outcome"], "PASS")
        self.reports["design"].write_text("Changed plan-review evidence after PASS\n")
        self.assertEqual(self.cli("status")["outcome"], "INCOMPLETE")

    def test_old_review_report_reused_after_revision_is_rejected(self):
        self.initialise(max_revisions=1)
        self.accept_plan(); final = self.to_review()
        self.review("review", "spec", final, verdict="changes")
        self.review("review", "quality", final)
        old = self.reports["spec"].read_text()
        self.cli("review", "decide", exit=1)
        self.cli("build", "start", "--agent-id", "fixture-writer")
        (self.repo / "calc.py").write_text((self.repo / "calc.py").read_text() + "# changed\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Fixed")
        self.run_test()
        new_snap = self.cli("verify", "seal")["snapshot"]
        self.reports["spec"].write_text(old)
        rejected = self.cli("review", "record", "--role", "spec", "--agent-id", "new-agent",
                            "--snapshot", new_snap, "--report", str(self.reports["spec"]),
                            "--verdict", "pass", "--mode", "independent", exit=2)
        self.assertIn("revision token", rejected["error"])
        self.assertEqual(self.cli("status")["outcome"], "INCOMPLETE")

    def test_not_host_dispatch_or_publication(self):
        self.initialise()
        packet = self.cli("dispatch", "--stage", "plan")
        self.assertEqual(packet["status"], "prepared_not_dispatched")
        self.assertTrue(all(x["owner_agent_id"] is None for x in packet["agents"]))
        self.assertFalse((self.repo / ".git/agentic-dev-team/pr.json").exists())


if __name__ == "__main__":
    unittest.main()
