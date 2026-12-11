#!/usr/bin/env python3
"""Versioned deterministic evidence-based workflow selection.

Discovery facts are supplied by an agent/operator with source citations. This
policy is deterministic over those facts, not an independent repository audit.
No prompts, external calls, persistence or workflow approval are performed here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat

ASSESSMENT_SCHEMA = 1
COMPLEXITY_KEYS = ("slices", "waves", "files", "complex_steps", "parallel_waves")
RISK_KEYS = (
    "authentication", "security_sensitive", "payment", "data_migration",
    "persistent_state", "runtime_upgrade", "major_dependency_changes",
    "native_processing", "external_contract", "cross_service",
    "hard_rollback", "public_ui", "unknown_material",
)
CRITICAL = set(RISK_KEYS) - {"public_ui", "runtime_upgrade"}
SECURITY = {"authentication", "security_sensitive", "payment"}
RANK = {"fast": 0, "standard": 1, "assured": 2}
MAX_FILE_BYTES = 65536


class AssessmentError(ValueError):
    pass


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_assessment(path):
    file = Path(path).expanduser().absolute()
    before = file.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > MAX_FILE_BYTES:
        raise AssessmentError("Assessment must be a regular non-hardlinked JSON file, at most 64 KiB.")
    raw = file.read_bytes()
    after = file.lstat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise AssessmentError("Assessment changed during read.")
    try:
        assessment = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise AssessmentError("Assessment must be valid UTF-8 JSON.") from exc
    return assessment


def classify(data):
    # Schema 2 differentiates a capability's existence from an affected
    # compatibility boundary. Preserve schema-1 behaviour for active v0.8.0
    # runs so an upgrade does not invalidate a previously reviewed policy.
    if isinstance(data, dict) and data.get("schema") == 2:
        if set(data) != {"schema", "complexity", "risk_impact", "evidence"}:
            raise AssessmentError("Schema 2 requires exactly schema, complexity, risk_impact, evidence.")
        impact = data["risk_impact"]
        evidence = data["evidence"]
        allowed = {"absent", "present", "affected", "consequential", "unknown"}
        if not isinstance(impact, dict) or set(impact) != set(RISK_KEYS):
            raise AssessmentError("Schema 2 requires impact classification for every risk signal.")
        if any(type(v) is not str or v not in allowed for v in impact.values()):
            raise AssessmentError("Risk impact must be absent, present, affected, consequential or unknown.")
        if not isinstance(evidence, dict) or set(evidence) - set(RISK_KEYS):
            raise AssessmentError("Risk impact evidence contains unknown signals.")
        for key in RISK_KEYS:
            if impact[key] != "absent":
                if (not isinstance(evidence.get(key), str) or not evidence[key].strip()
                        or len(evidence[key]) > 1024):
                    raise AssessmentError("Non-absent risk impact requires bounded source evidence: " + key)
        # Unknown material effect escalates regardless of which subsystem is
        # uncertain; a mere present subsystem cannot escalate by itself.
        active = {key: impact[key] in {"affected", "consequential", "unknown"}
                  for key in RISK_KEYS}
        uncertain = sorted(key for key in RISK_KEYS if impact[key] == "unknown")
        if uncertain:
            active["unknown_material"] = True
        v1_evidence = {key: evidence.get(key, "") for key, flag in active.items() if flag}
        if uncertain and not v1_evidence.get("unknown_material"):
            v1_evidence["unknown_material"] = "Unresolved impact at " + ", ".join(uncertain)
        normalized = {"schema": 1, "complexity": data["complexity"],
                      "risks": active, "evidence": v1_evidence}
        selected = classify(normalized)
        selected.update(policy_version=2, assessment_digest=_digest(data),
                        risk_impact=dict(impact),
                        present_risks=sorted(k for k in RISK_KEYS if impact[k] == "present"),
                        uncertain_risks=uncertain,
                        evidence_status="impact is source-cited and self-attested; require independent challenge")
        return selected
    if not isinstance(data, dict) or set(data) != {"schema", "complexity", "risks", "evidence"}:
        raise AssessmentError("Expected exactly schema, complexity, risks and evidence fields.")
    if type(data["schema"]) is not int or data["schema"] != ASSESSMENT_SCHEMA:
        raise AssessmentError("Unsupported assessment schema.")
    complexity, risks, evidence = data["complexity"], data["risks"], data["evidence"]
    if not isinstance(complexity, dict) or set(complexity) != set(COMPLEXITY_KEYS):
        raise AssessmentError("Complexity must include exactly: " + ", ".join(COMPLEXITY_KEYS))
    for key, value in complexity.items():
        if type(value) is not int or not 0 <= value <= 100000:
            raise AssessmentError("Complexity field must be a bounded non-negative integer: " + key)
    if complexity["parallel_waves"] > complexity["waves"]:
        raise AssessmentError("parallel_waves cannot exceed waves.")
    if not isinstance(risks, dict) or set(risks) != set(RISK_KEYS):
        raise AssessmentError("Risks must include exactly all versioned risk flags.")
    if not isinstance(evidence, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in evidence.items()):
        raise AssessmentError("Evidence must map signal names to nonempty source references.")
    if set(evidence) - set(RISK_KEYS):
        raise AssessmentError("Evidence contains unrecognised risk signals.")
    active = sorted(k for k, v in risks.items() if v is True)
    if any(type(v) is not bool for v in risks.values()):
        raise AssessmentError("Every risk signal must explicitly be true or false.")
    for key in active:
        if not evidence.get(key, "").strip() or len(evidence[key]) > 1024:
            raise AssessmentError("True risk signal requires bounded concrete evidence: " + key)
    # A missing/unknown material fact must never be treated as 'fast'.
    high = any(risks[k] for k in CRITICAL)
    large = complexity["slices"] >= 4 or complexity["waves"] >= 3 or complexity["complex_steps"] > 0
    simple = (complexity["slices"] <= 1 and complexity["waves"] <= 1
              and complexity["files"] <= 2 and complexity["complex_steps"] == 0
              and complexity["parallel_waves"] == 0 and not risks["public_ui"]
              and not risks["runtime_upgrade"])
    if high:
        profile = "assured"
        reason = "material risk requires independent correctness review"
    elif simple:
        profile = "fast"
        reason = "small bounded change without a declared material risk"
    else:
        profile = "standard"
        reason = "multi-file, multi-slice, complex or user-facing work"

    plan = ["acceptance"]
    code = ["quality"]
    if profile != "fast":
        plan.append("design")
        code.insert(0, "spec")
    if profile == "assured":
        code.append("correctness")
        if large or any(risks[x] for x in ("runtime_upgrade", "major_dependency_changes", "native_processing", "data_migration", "cross_service", "hard_rollback", "external_contract", "payment")):
            plan.append("strategic")
    if risks["public_ui"]:
        plan.append("ux")
    if complexity["parallel_waves"]:
        plan.append("parallelization")
    if any(risks[x] for x in SECURITY):
        plan.append("security")
        code.append("security")

    return {
        "policy_version": 1, "assessment_digest": _digest(data),
        "profile": profile, "risk_level": "high" if high else ("medium" if not simple else "low"),
        "planning_complexity": "large" if large else ("small" if simple else "moderate"),
        "reason": reason, "active_risks": active,
        "plan_roles": plan, "code_roles": code,
        "plan_review_count": len(plan), "code_review_count": len(code),
        "evidence_status": "self-attested, requires human/reviewer challenge",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment", help="Read-only structured discovery JSON")
    args = parser.parse_args()
    try:
        result = classify(load_assessment(args.assessment))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (OSError, AssessmentError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
