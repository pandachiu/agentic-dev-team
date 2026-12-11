"""Bounded budget recovery tests using disposable Git repos and actual CLI calls.

All reviewer IDs and approval notes are synthetic fixtures, not native-agent or
human approvals. Negative state fixtures only edit their temporary test ledger.
No application repository, Docker resource, credential or real run is used.
"""
from __future__ import annotations

from copy import deepcopy
import json
import subprocess
import sys
import unittest

import test_adt_flow as fixtures


class BudgetTests(unittest.TestCase):
    # Reuse helpers, not the test class: inheriting FlowTests would discover and
    # run its entire suite again when this module is discovered.
    setUp = fixtures.FlowTests.setUp
    tearDown = fixtures.FlowTests.tearDown
    git = fixtures.FlowTests.git
    cli = fixtures.FlowTests.cli
    initialise = fixtures.FlowTests.initialise
    review = fixtures.FlowTests.review
    accept_plan = fixtures.FlowTests.accept_plan

    def exhausted(self):
        """Reach the cap through the public lifecycle, preserving real receipts."""
        self.check_argv = [sys.executable, "-B", "-c", "raise SystemExit(1)"]
        status = self.initialise(allow=["calc.py", "tests/test_calc.py"],
                                 max_revisions=2, check_command=self.check_argv)
        self.run_id = status["run_id"]
        self.ledger = self.meta / "agentic-dev-team/runs" / (self.run_id + ".json")
        self.active = self.meta / "agentic-dev-team/active.json"
        self.accept_plan()
        for cycle in range(1, 4):
            self.cli("build", "start", "--agent-id", "fixture-writer")
            source = self.repo / "calc.py"
            source.write_text(source.read_text() + f"# synthetic cycle {cycle}\n")
            self.cli("build", "finish", "--agent-id", "fixture-writer",
                     "--summary", f"Completed synthetic source change {cycle}")
            self.cli("check", "run", "test", "--timeout", "5", "--",
                     *self.check_argv, exit=1)
            if cycle < 3:
                self.cli("build", "repair", "--agent-id", "fixture-writer",
                         "--reason", "Synthetic failing command needs scoped repair")
        current = self.cli("status")
        self.assertEqual((current["phase"], current["cycle"], current["max_revisions"]),
                         ("verifying", 3, 2))
        return current

    def state(self):
        return json.loads(self.ledger.read_text())

    def write_fixture(self, value):
        """Only used for isolated negative state fixtures, never real workflow work."""
        self.ledger.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

    def extension_args(self, **overrides):
        flow = self.state()["engineering_flow"]
        values = {
            "--expected-max-revisions": flow["max_revisions"],
            "--expected-cycle": flow["cycle"],
            "--expected-snapshot": flow["build"]["snapshot"]["sha256"],
            "--expected-base": flow["base_sha"],
            "--expected-branch": flow["branch"],
            "--max-revisions": flow["max_revisions"] + 1,
            "--reason": "Synthetic reviewed command repair needs one further cycle",
            "--approval-note": "Fixture operator explicitly approves this bounded budget only",
        }
        values.update(overrides)
        argv = ["--run", self.run_id, "budget", "extend"]
        for key, value in values.items():
            argv.extend([key, str(value)])
        return argv

    def rejected(self, argv, *, contains=None):
        """A rejected command must leave both ledger and active pointer byte-identical."""
        before = self.ledger.read_bytes(), self.active.read_bytes()
        cp = subprocess.run(
            [sys.executable, "-B", str(fixtures.SCRIPT), "--repo", str(self.repo), *argv],
            env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        self.assertEqual(cp.returncode, 2, f"{argv}\n{cp.stdout}\n{cp.stderr}")
        if contains:
            self.assertIn(contains, cp.stderr + cp.stdout)
        self.assertEqual((self.ledger.read_bytes(), self.active.read_bytes()), before)
        return cp

    def test_extension_preserves_evidence_then_amendment_requires_fresh_approval(self):
        status = self.exhausted()
        self.assertEqual(status["budget_extension_count"], 0)
        before = self.state()
        old_flow = before["engineering_flow"]
        self.assertNotIn("budget_extensions", old_flow)  # v0.8.2-compatible state.
        self.assertEqual(len(old_flow["history"]), 2)
        self.assertEqual(before["checks"]["test"]["status"], "failed")
        self.assertTrue(old_flow["tool_receipts"])
        new_plan = self.meta / "amended-plan.md"
        new_plan.write_text("# Revised synthetic plan\nRepair the bounded verification command.\n")
        amend = ["plan", "amend", "--file", str(new_plan), "--reason", "Reviewed fixture correction"]
        self.rejected(amend, contains="Revision cap")
        self.rejected(["build", "repair", "--agent-id", "fixture-writer", "--reason", "Fixture"],
                      contains="Revision cap")

        args = self.extension_args()
        pointer = self.active.read_bytes()
        index = (self.meta / "index").read_bytes()
        source = (self.repo / "calc.py").read_bytes()
        extended = self.cli(*args)
        after = self.state()
        new_flow = after["engineering_flow"]
        self.assertEqual((extended["phase"], extended["cycle"], extended["max_revisions"]),
                         ("verifying", 3, 3))
        self.assertEqual(extended["outcome"], "INCOMPLETE")
        self.assertFalse(extended["host_identity_authenticated"])
        self.assertEqual(extended["budget_extension_count"], 1)
        for key, value in old_flow.items():
            if key != "max_revisions":
                self.assertEqual(new_flow[key], value, key)
        for key, value in before.items():
            if key not in {"engineering_flow", "updated_at", "events"}:
                self.assertEqual(after[key], value, key)
        self.assertEqual(after["events"][:-1], before["events"])
        self.assertEqual(self.active.read_bytes(), pointer)
        self.assertEqual((self.meta / "index").read_bytes(), index)
        self.assertEqual((self.repo / "calc.py").read_bytes(), source)
        self.assertEqual(self.cli("status")["current_snapshot"], status["current_snapshot"])
        audit = new_flow["budget_extensions"][0]
        self.assertEqual(audit, extended["extension"])
        self.assertEqual((audit["old_max_revisions"], audit["new_max_revisions"], audit["cycle"]),
                         (2, 3, 3))
        self.assertEqual(audit["run_id"], self.run_id)
        self.assertEqual(audit["source"], status["current_snapshot"])
        self.assertEqual(audit["base_sha"], self.base)
        self.assertEqual(audit["branch"], "feature/fixture")
        self.assertTrue(audit["reason"] and audit["approval_note"] and audit["recorded_at"])
        self.assertFalse(audit["approval_identity_authenticated"])
        self.rejected(args, contains="Budget or cycle changed")  # Replayed approval.
        self.rejected(["build", "start", "--agent-id", "fixture-writer"], contains="phase")

        self.cli(*amend)
        amended = self.state()
        amended_flow = amended["engineering_flow"]
        self.assertEqual(amended_flow["phase"], "plan-review")
        self.assertEqual(amended_flow["budget_extensions"], new_flow["budget_extensions"])
        self.assertNotEqual(amended_flow["plan_review_epoch"], old_flow["plan_review_epoch"])
        self.assertEqual(amended_flow["history"][-1]["checks"], before["checks"])
        self.assertEqual(amended_flow["history"][-1]["tool_receipts"], old_flow["tool_receipts"])
        self.assertEqual(amended_flow["plan_review_history"][-1], old_flow["plan_reviews"])
        self.assertEqual(amended_flow["check_contracts"], old_flow["check_contracts"])
        self.assertEqual(amended["checks"], {})
        self.assertEqual(amended["reviews"], {})
        for key in ("approval_note", "approval_contracts_sha256", "build", "writer", "sealed"):
            self.assertIsNone(amended_flow[key], key)
        self.assertEqual(amended_flow["plan_reviews"], {})
        self.assertEqual(amended_flow["tool_receipts"], {})
        self.rejected(["plan", "accept", "--approval-note", "Cannot approve unreviewed amendment"])
        self.rejected(["plan", "review", "--role", "design", "--agent-id", "fixture-stale-design",
                       "--snapshot", amended_flow["plan_snapshot"], "--report", str(self.reports["design"]),
                       "--verdict", "pass", "--mode", "independent"], contains="revision token")
        revised_check = [sys.executable, "-B", "-c", "raise SystemExit(7)"]
        self.cli("check", "bind", "test", "--", *revised_check)
        self.assertEqual(self.state()["engineering_flow"]["check_contracts"]["test"], revised_check)
        self.accept_plan()
        self.assertNotEqual(self.state()["engineering_flow"]["approval_contracts_sha256"],
                            old_flow["approval_contracts_sha256"])
        fourth = self.cli("build", "start", "--agent-id", "fixture-writer")
        self.assertEqual(fourth["cycle"], 4)
        (self.repo / "calc.py").write_text((self.repo / "calc.py").read_text() + "# fourth cycle\n")
        self.cli("build", "finish", "--agent-id", "fixture-writer", "--summary", "Fresh fixture correction")
        self.rejected(["verify", "seal"])  # Neither prior check receipts nor reviews survived.
        self.rejected(["check", "run", "test", "--timeout", "5", "--", *self.check_argv],
                      contains="pre-approved exact command")
        self.cli("check", "run", "test", "--timeout", "5", "--", *revised_check, exit=1)
        self.rejected(amend, contains="Revision cap")
        self.rejected(["build", "repair", "--agent-id", "fixture-writer", "--reason", "Fixture"],
                      contains="Revision cap")

    def test_explicit_run_and_all_decision_fields_are_required(self):
        self.exhausted()
        argv = self.extension_args()
        flags = ["--run"] + [x for x in argv[4:] if x.startswith("--")]
        for flag in flags:
            with self.subTest(missing=flag):
                missing = list(argv)
                index = missing.index(flag)
                del missing[index:index + 2]
                self.rejected(missing)
        for flag, value in (
            ("--run", "different-run"), ("--expected-max-revisions", "1"),
            ("--expected-cycle", "2"), ("--expected-snapshot", "0" * 64),
            ("--expected-base", "0" * 40), ("--expected-branch", "feature/unrelated"),
            ("--expected-snapshot", "bad"), ("--expected-base", "not-a-sha"),
            ("--expected-max-revisions", "invalid"), ("--max-revisions", "invalid"),
            ("--reason", "  "), ("--approval-note", "\n\t"),
            ("--reason", "x" * 4097), ("--approval-note", "x" * 4097),
        ):
            with self.subTest(flag=flag, value=value[:80]):
                changed = list(argv)
                changed[changed.index(flag) + 1] = value
                self.rejected(changed)

    def test_git_source_index_head_base_and_branch_drift_are_rejected(self):
        self.exhausted()
        args = self.extension_args()
        source = self.repo / "calc.py"
        original_source = source.read_bytes()
        source.write_bytes(original_source + b"# unreviewed source drift\n")
        self.rejected(args, contains="HEAD/index/files changed")
        source.write_bytes(original_source)

        self.git("add", "calc.py")
        self.rejected(args, contains="HEAD/index/files changed")
        self.git("reset", "-q", "HEAD", "--", "calc.py")

        self.git("commit", "--allow-empty", "-qm", "Unreviewed synthetic HEAD")
        self.rejected(args, contains="HEAD/index/files changed")
        changed_commit = self.git("rev-parse", "HEAD").strip()
        self.git("update-ref", "refs/heads/feature/fixture", self.base)

        self.git("branch", "-m", "feature/drift")
        self.rejected(args, contains="branch differs")
        self.git("branch", "-m", "feature/fixture")

        # Use a live base ref in this disposable state to prove actual ref drift.
        state = self.state()
        state["engineering_flow"]["base_ref"] = "refs/heads/main"
        self.write_fixture(state)
        self.git("update-ref", "refs/heads/main", changed_commit)
        self.rejected(args, contains="Comparison base moved")
        self.git("update-ref", "refs/heads/main", self.base)
        self.assertEqual(self.cli(*args)["max_revisions"], 3)

    def test_guard_matrix_rejects_without_ledger_changes(self):
        self.exhausted()
        baseline = self.state()
        args = self.extension_args()

        def set_flow(key, value):
            return lambda state: state["engineering_flow"].__setitem__(key, value)

        cases = [("phase " + phase, set_flow("phase", phase)) for phase in
                 ("planning", "plan-review", "ready-to-build", "building", "reviewing",
                  "revisions-required", "accepted")]
        cases += [
            ("inactive", lambda s: s.__setitem__("status", "interrupted")),
            ("terminal", lambda s: s.__setitem__("status", "complete")),
            ("required check running", lambda s: s["checks"]["test"].__setitem__("status", "running")),
            ("undeclared check running", lambda s: s["checks"].__setitem__("extra", {"status": "running"})),
            ("missing completed build", set_flow("build", None)),
            ("unfinished build", lambda s: s["engineering_flow"]["build"].pop("finished_at")),
            ("missing frozen snapshot", lambda s: s["engineering_flow"]["build"].pop("snapshot")),
            ("invalid extension history", set_flow("budget_extensions", {})),
            ("extension audit bound", set_flow("budget_extensions", [{"synthetic": True}] * 4)),
        ]
        try:
            for label, mutate in cases:
                with self.subTest(guard=label):
                    changed = deepcopy(baseline)
                    mutate(changed)
                    self.write_fixture(changed)
                    self.rejected(args)
        finally:
            self.write_fixture(baseline)

        for maximum, cycle, requested in ((2, 2, 3), (2, 4, 3), (2, 3, 1), (2, 3, 2),
                                          (2, 3, 4), (2, 3, 6), (5, 6, 6), (0, 1, 1)):
            with self.subTest(maximum=maximum, cycle=cycle, requested=requested):
                changed = deepcopy(baseline)
                changed["engineering_flow"].update(max_revisions=maximum, cycle=cycle)
                self.write_fixture(changed)
                self.rejected(self.extension_args(**{"--max-revisions": requested}))
        self.write_fixture(baseline)

        active = self.active.read_bytes()
        self.active.write_text(json.dumps({"run_id": "unrelated-active-run"}))
        self.rejected(args, contains="does not match the active run")
        self.active.write_bytes(active)

        plan_bytes = self.plan.read_bytes()
        self.plan.write_bytes(plan_bytes + b"Unreviewed plan drift\n")
        self.rejected(args, contains="stale plan or scope")
        self.plan.write_bytes(plan_bytes)

    def test_later_bounded_extensions_preserve_prior_audit_and_archived_receipts(self):
        self.exhausted()
        first = self.cli(*self.extension_args())["extension"]
        state = self.state()
        # Simulate the next completed cycle in a negative/edge-state fixture.
        # The main lifecycle test separately proves the real fourth-cycle path.
        state["engineering_flow"]["cycle"] = 4
        state["engineering_flow"]["history"][0]["checks"]["test"]["status"] = "running"
        self.write_fixture(state)
        history = deepcopy(state["engineering_flow"]["history"])
        second = self.cli(*self.extension_args())["extension"]
        self.assertEqual(self.state()["engineering_flow"]["budget_extensions"], [first, second])
        self.assertEqual(self.state()["engineering_flow"]["history"], history)
        self.assertEqual(second["new_max_revisions"], 4)

        state = self.state()
        state["engineering_flow"]["cycle"] = 5
        self.write_fixture(state)
        third = self.cli(*self.extension_args())["extension"]
        self.assertEqual(third["new_max_revisions"], 5)
        self.assertEqual(self.cli("status")["budget_extension_count"], 3)
        self.assertEqual(self.state()["engineering_flow"]["budget_extensions"], [first, second, third])
        state = self.state()
        state["engineering_flow"]["cycle"] = 6
        self.write_fixture(state)
        self.rejected(self.extension_args(), contains="maximum of 5")


if __name__ == "__main__":
    unittest.main()
