import copy
import unittest

from adt_policy import AssessmentError, COMPLEXITY_KEYS, RISK_KEYS, classify


def assessment(**signals):
    risk = {k: False for k in RISK_KEYS}
    risk.update(signals)
    return {"schema": 1,
            "complexity": {k: v for k, v in zip(COMPLEXITY_KEYS, (1, 1, 2, 0, 0))},
            "risks": risk,
            "evidence": {k: "source:repo/path#L5" for k, v in risk.items() if v}}


class PolicyTests(unittest.TestCase):
    def test_fast_small_bounded(self):
        actual = classify(assessment())
        self.assertEqual(actual["profile"], "fast")
        self.assertEqual(actual["plan_roles"], ["acceptance"])
        self.assertEqual(actual["code_roles"], ["quality"])

    def test_standard_multi_slice_no_parallel_review(self):
        a = assessment()
        a["complexity"].update(slices=3, waves=3, files=14)
        actual = classify(a)
        self.assertEqual(actual["profile"], "standard")
        self.assertNotIn("parallelization", actual["plan_roles"])

    def test_small_runtime_only_is_standard_not_assured(self):
        actual = classify(assessment(runtime_upgrade=True))
        self.assertEqual(actual["profile"], "standard")
        self.assertEqual(actual["plan_roles"], ["acceptance", "design"])
        self.assertEqual(actual["code_roles"], ["spec", "quality"])

    def test_major_dependency_change_is_assured(self):
        actual = classify(assessment(runtime_upgrade=True, major_dependency_changes=True))
        self.assertEqual(actual["profile"], "assured")
        self.assertIn("correctness", actual["code_roles"])

    def test_storage_real_profile(self):
        a = assessment(runtime_upgrade=True, persistent_state=True, hard_rollback=True)
        a["complexity"].update(slices=6, waves=6, files=111, complex_steps=5)
        actual = classify(a)
        self.assertEqual(actual["profile"], "assured")
        self.assertEqual(actual["plan_roles"], ["acceptance", "design", "strategic"])
        self.assertEqual(actual["code_roles"], ["spec", "quality", "correctness"])

    def test_small_auth_change_gets_security_but_no_ux(self):
        actual = classify(assessment(authentication=True))
        self.assertEqual(actual["profile"], "assured")
        self.assertIn("security", actual["plan_roles"])
        self.assertIn("security", actual["code_roles"])
        self.assertNotIn("ux", actual["plan_roles"])

    def test_parallel_and_ui_select_targeted_roles(self):
        a = assessment(public_ui=True)
        a["complexity"].update(waves=2, parallel_waves=1, files=4)
        actual = classify(a)
        self.assertEqual(actual["profile"], "standard")
        self.assertIn("parallelization", actual["plan_roles"])
        self.assertIn("ux", actual["plan_roles"])

    def test_unknown_material_risk_escalates(self):
        self.assertEqual(classify(assessment(unknown_material=True))["profile"], "assured")

    def test_schema2_present_auth_and_cache_do_not_trigger_assured(self):
        a = assessment(runtime_upgrade=True)
        a = {"schema": 2, "complexity": a["complexity"],
             "risk_impact": {key: "absent" for key in RISK_KEYS}, "evidence": {}}
        a["risk_impact"].update(authentication="present", persistent_state="present", runtime_upgrade="affected")
        a["evidence"].update(authentication="existing SsoTokenGuard, not changed", persistent_state="existing Redis cache, not changed", runtime_upgrade="docker/Dockerfile PHP bump")
        result = classify(a)
        self.assertEqual(result["profile"], "standard")
        self.assertEqual(result["policy_version"], 2)
        self.assertEqual(result["present_risks"], ["authentication", "persistent_state"])
        self.assertNotIn("security", result["plan_roles"])

    def test_schema2_affected_security_and_unknown_escalate(self):
        a = assessment()
        a = {"schema": 2, "complexity": a["complexity"],
             "risk_impact": {key: "absent" for key in RISK_KEYS}, "evidence": {}}
        a["risk_impact"].update(authentication="consequential", persistent_state="unknown")
        a["evidence"].update(authentication="Changed auth client wiring source path", persistent_state="Unverified session serialization compatibility")
        r = classify(a)
        self.assertEqual(r["profile"], "assured")
        self.assertIn("security", r["code_roles"])
        self.assertIn("unknown_material", r["active_risks"])
        self.assertEqual(r["uncertain_risks"], ["persistent_state"])
        self.assertEqual(r, classify(copy.deepcopy(a)))

    def test_schema2_missing_evidence_and_incomplete_exposure_rejected(self):
        a = assessment()
        a = {"schema": 2, "complexity": a["complexity"],
             "risk_impact": {key: "absent" for key in RISK_KEYS}, "evidence": {}}
        a["risk_impact"]["payment"] = "present"
        with self.assertRaises(AssessmentError): classify(a)
        a["evidence"]["payment"] = "source:purchases/Payments.php"
        self.assertEqual(classify(a)["profile"], "fast")
        a["risk_impact"].pop("payment")
        with self.assertRaises(AssessmentError): classify(a)


    def test_no_evidence_is_rejected(self):
        a = assessment(runtime_upgrade=True)
        a["evidence"] = {}
        with self.assertRaises(AssessmentError):
            classify(a)

    def test_invalid_shape_flags_and_downgraded_type_rejected(self):
        a = assessment()
        a["risks"]["payment"] = "false"
        with self.assertRaises(AssessmentError):
            classify(a)
        a = assessment()
        a["complexity"]["files"] = False
        with self.assertRaises(AssessmentError):
            classify(a)

    def test_deterministic(self):
        a = assessment(runtime_upgrade=True)
        self.assertEqual(classify(a), classify(copy.deepcopy(a)))
        a["evidence"]["runtime_upgrade"] += "#changed"
        self.assertNotEqual(classify(a)["assessment_digest"], classify(assessment(runtime_upgrade=True))["assessment_digest"])


if __name__ == "__main__":
    unittest.main()
