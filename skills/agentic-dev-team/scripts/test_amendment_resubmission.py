"""Proposal-only API regressions: synthetic in-memory stores, no Git or real run.

All reviewer identities/tokens here are fixtures, never native approvals.
ADT_FLOW_MODULE selects the original or proposed source for RED/GREEN validation.
"""
from contextlib import nullcontext
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("flow_under_test",
    os.environ.get("ADT_FLOW_MODULE", str(Path(__file__).with_name("adt_flow.py"))))
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class MemoryStore:
    def __init__(self, repo, state):
        self.repo, self.state, self.saves = repo, state, []

    def lock(self):
        return nullcontext()

    def load(self, run):
        assert run == "synthetic-run"
        return deepcopy(self.state)

    def require_active(self, state):
        assert state["status"] == "active"

    def save(self, state, event):
        self.state = deepcopy(state)
        self.saves.append(event)


class MemoryRepo:
    def __init__(self, root):
        self.root, self.git_dir = root, root / ".git"
        self.base, self.branch = "a" * 40, "feature/synthetic"

    def git(self, *args, **kwargs):
        # No real Git command, repository, commit or workflow is created.
        if args[:2] == ("rev-parse", "--verify"):
            return self.base.encode()
        if args[:2] == ("symbolic-ref", "--quiet"):
            return self.branch.encode()
        raise AssertionError("Unexpected Git operation: " + repr(args))


class AmendmentResubmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="adt-amendment-unit-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = MemoryRepo(self.root / "synthetic-source")
        self.repo.root.mkdir()
        self.old_plan, self.new_plan = self.root / "r3.md", self.root / "r4.md"
        self.old_plan.write_text("Synthetic old amendment\n")
        self.new_plan.write_text("Synthetic revised amendment\n")
        self.old_report = self.root / "old-review.md"
        self.old_report.write_text("ADT-Plan-Token: old-token\n")
        self.current = {"head": self.repo.base, "index_sha256": "unchanged-index",
                        "entries": {"calc.py": "authorised-partial-work"}, "file_count": 1}
        self.current["sha256"] = self.snapshot_digest(self.current)
        initial = deepcopy(self.current)
        initial["entries"]["calc.py"] = "original-source"
        initial["sha256"] = self.snapshot_digest(initial)
        old_review = {"report": flow._file(self.old_report), "agent_id": "synthetic-old-reviewer"}
        state = {"run_id": "synthetic-run", "status": "active", "policies": {},
                 "checks": {"test": {"synthetic_old_receipt": True}},
                 "reviews": {"quality": {"synthetic_old_review": True}},
                 "engineering_flow": {"schema": flow.VERSION, "phase": "plan-review",
                     "base_ref": "synthetic-base", "base_sha": self.repo.base,
                     "branch": self.repo.branch, "initial_head": self.repo.base,
                     "initial_snapshot": initial, "plan": flow._file(self.old_plan),
                     "plan_snapshot": self.current["sha256"], "plan_reviews": {"design": old_review},
                     "plan_review_history": [], "plan_review_epoch": "old-token",
                     "assessment": None, "selection": None,
                     "amendments": [{"reason": "synthetic already-open implementation amendment"}],
                     "allow": ["calc.py"], "checks": ["test"],
                     "check_contracts": {"test": ["python3", "-B", "synthetic_check.py"]},
                     "approval_note": "synthetic prior approval", "approval_contracts_sha256": "old",
                     "cycle": 1, "max_revisions": 2, "history": [], "build": None,
                     "writer": "synthetic-prior-writer", "sealed": "synthetic-prior-seal",
                     "tool_receipts": {"test": {"synthetic": True}}}}
        self.store = MemoryStore(self.repo, state)
        self.args = SimpleNamespace(run="synthetic-run", reason="Revise open synthetic amendment",
                                    file=str(self.new_plan), assessment=None, check=None, allow=[])
        self.snapshot_patch = patch.object(flow, "snapshot", lambda repo: deepcopy(self.current))
        self.snapshot_patch.start()
        self.addCleanup(self.snapshot_patch.stop)

    @staticmethod
    def snapshot_digest(value):
        body = {k: value[k] for k in ("head", "index_sha256", "entries")}
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()

    def amend(self):
        return flow.plan_amend(self.store, self.args)

    def assert_rejected_without_save(self, operation):
        before = deepcopy(self.store.state)
        with self.assertRaises(flow.WorkflowError):
            operation()
        self.assertEqual(self.store.state, before)
        self.assertEqual(self.store.saves, [])

    def test_open_amendment_revision_preserves_work_and_invalidates_evidence(self):
        before = deepcopy(self.store.state)
        result, code = self.amend()
        after = self.store.state
        current = after["engineering_flow"]
        previous = before["engineering_flow"]
        self.assertEqual((result["phase"], result["outcome"], code), ("plan-review", "INCOMPLETE", 0))
        self.assertEqual(after["run_id"], before["run_id"])
        for key in ("initial_head", "initial_snapshot", "base_sha", "branch", "cycle", "allow", "checks", "check_contracts"):
            self.assertEqual(current[key], previous[key], key)
        self.assertEqual(current["plan_snapshot"], self.current["sha256"])
        self.assertEqual(current["plan"]["sha256"], flow._file(self.new_plan)["sha256"])
        self.assertNotEqual(current["plan_review_epoch"], "old-token")
        self.assertEqual(current["plan_review_history"], [previous["plan_reviews"]])
        self.assertEqual(current["amendments"][-1]["previous_phase"], "plan-review")
        self.assertEqual(current["history"][-1]["checks"], before["checks"])
        self.assertEqual(current["history"][-1]["reviews"], before["reviews"])
        for key in ("approval_note", "approval_contracts_sha256", "writer", "build", "sealed"):
            self.assertIsNone(current[key], key)
        for key in ("plan_reviews", "tool_receipts"):
            self.assertEqual(current[key], {}, key)
        self.assertEqual(after["checks"], {})
        self.assertEqual(after["reviews"], {})

    def test_old_and_external_reports_cannot_replace_fresh_native_approval(self):
        self.amend()
        review = SimpleNamespace(run="synthetic-run", role="design", agent_id="synthetic-new-design",
                                 snapshot=self.current["sha256"], report=str(self.old_report),
                                 verdict="pass", mode="independent")
        with self.assertRaisesRegex(flow.WorkflowError, "revision token"):
            flow.plan_review(self.store, review)
        external = self.root / "external.md"
        external.write_text("CR4739-R4-External-Review-Token: synthetic-external\n")
        review.report = str(external)
        with self.assertRaisesRegex(flow.WorkflowError, "revision token"):
            flow.plan_review(self.store, review)
        accept = SimpleNamespace(run="synthetic-run", approval_note="Synthetic operator decision")
        self.assertEqual(flow.plan_accept(self.store, accept)[1], 2)
        for role in ("design", "acceptance"):
            report = self.root / (role + ".md")
            report.write_text("ADT-Plan-Token: " + self.store.state["engineering_flow"]["plan_review_epoch"] + "\n" + role)
            review.role, review.agent_id, review.report = role, "synthetic-" + role, str(report)
            flow.plan_review(self.store, review)
        with self.assertRaises(flow.WorkflowError):
            flow.build_start(self.store, SimpleNamespace(run="synthetic-run", agent_id="synthetic-writer"))
        with self.assertRaises(flow.WorkflowError):
            flow.plan_accept(self.store, SimpleNamespace(run="synthetic-run", approval_note=""))
        self.assertEqual(flow.plan_accept(self.store, accept)[0]["phase"], "ready-to-build")

    def test_initial_plan_review_cannot_use_amend_to_bypass_source_guard(self):
        self.store.state["engineering_flow"]["amendments"] = []
        self.assert_rejected_without_save(self.amend)
        self.assert_rejected_without_save(lambda: flow.plan_submit(self.store, self.args))

    def test_head_index_and_source_drift_rejected(self):
        original = deepcopy(self.current)
        for field, value in (("head", "b" * 40), ("index_sha256", "changed-index"),
                             ("entries", {"calc.py": "unauthorised-later-edit"})):
            with self.subTest(field=field):
                self.current = deepcopy(original)
                self.current[field] = value
                self.current["sha256"] = self.snapshot_digest(self.current)
                self.assert_rejected_without_save(self.amend)

    def test_branch_and_base_drift_rejected(self):
        self.repo.branch = "different-branch"
        self.assert_rejected_without_save(self.amend)
        self.repo.branch = "feature/synthetic"
        self.repo.base = "c" * 40
        self.assert_rejected_without_save(self.amend)

    def test_scope_and_revision_limits_still_enforced(self):
        self.args.allow = ["src/**"]
        self.assert_rejected_without_save(self.amend)
        self.args.allow = []
        self.store.state["engineering_flow"]["cycle"] = 3
        self.assert_rejected_without_save(self.amend)

    def test_assurance_and_reviewer_downgrades_still_rejected(self):
        old = {"profile": "assured", "plan_roles": ["acceptance", "design", "security"],
               "code_roles": ["spec", "quality", "correctness", "security"]}
        self.store.state["engineering_flow"].update(selection=old, assessment={"fixture": True})
        for selected in ({**old, "profile": "standard"}, {**old, "plan_roles": ["acceptance", "design"]},
                         {**old, "code_roles": ["spec", "quality", "correctness"]}, None):
            with self.subTest(selection=selected), patch.object(flow, "_selection", return_value=(None, selected)):
                self.assert_rejected_without_save(self.amend)

    def test_identical_noop_rejected(self):
        self.args.file = str(self.old_plan)
        self.assert_rejected_without_save(self.amend)

    def test_binding_after_review_cannot_silently_weaken_checks(self):
        self.amend()
        report = self.root / "fresh.md"
        report.write_text("ADT-Plan-Token: " + self.store.state["engineering_flow"]["plan_review_epoch"] + "\n")
        flow.plan_review(self.store, SimpleNamespace(run="synthetic-run", role="design", agent_id="synthetic-design",
            snapshot=self.current["sha256"], report=str(report), verdict="pass", mode="independent"))
        with self.assertRaises(flow.WorkflowError):
            flow.bind_check(self.store, SimpleNamespace(run="synthetic-run", name="test", command=["python3", "weaker.py"]))

    def test_clean_initial_plan_resubmission_remains_supported(self):
        self.store.state["engineering_flow"]["amendments"] = []
        self.store.state["engineering_flow"]["initial_snapshot"] = deepcopy(self.current)
        self.assertEqual(flow.plan_submit(self.store, self.args)[0]["phase"], "plan-review")

    def test_assured_policy_keeps_four_fresh_review_and_acceptance_gates(self):
        from adt_policy import RISK_KEYS
        risks = {key: "absent" for key in RISK_KEYS}
        risks.update(runtime_upgrade="affected", security_sensitive="affected", external_contract="consequential")
        assessment = self.root / "synthetic-assessment.json"
        assessment.write_text(json.dumps({"schema": 2, "complexity": {
            "slices": 1, "waves": 1, "files": 2, "complex_steps": 1, "parallel_waves": 0},
            "risk_impact": risks, "evidence": {
                key: "calc.py:1 synthetic compatibility/security boundary" for key, value in risks.items() if value != "absent"}}))
        item, selected = flow._selection(str(assessment))
        self.assertEqual(selected["profile"], "assured")
        self.assertEqual(set(selected["plan_roles"]), {"acceptance", "design", "strategic", "security"})
        self.store.state["engineering_flow"].update(assessment=item, selection=selected)
        self.args.assessment = str(assessment)
        self.amend()
        self.assertEqual(self.store.state["engineering_flow"]["selection"], selected)
        self.assertEqual(self.store.state["policies"]["required_review_roles"], selected["code_roles"])
        accept = SimpleNamespace(run="synthetic-run", approval_note="Synthetic operator decision")
        for role in selected["plan_roles"]:
            self.assertEqual(flow.plan_accept(self.store, accept)[1], 2)
            report = self.root / ("assured-" + role + ".md")
            report.write_text("ADT-Plan-Token: " + self.store.state["engineering_flow"]["plan_review_epoch"] + "\n" + role)
            flow.plan_review(self.store, SimpleNamespace(run="synthetic-run", role=role,
                agent_id="synthetic-assured-" + role, snapshot=self.current["sha256"],
                report=str(report), verdict="pass", mode="independent"))
        self.assertEqual(self.store.state["engineering_flow"]["phase"], "plan-review")
        self.assertIsNone(self.store.state["engineering_flow"]["approval_note"])
        self.assertEqual(flow.plan_accept(self.store, accept)[0]["phase"], "ready-to-build")


if __name__ == "__main__":
    unittest.main(verbosity=2)
