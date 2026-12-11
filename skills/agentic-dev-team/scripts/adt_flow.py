#!/usr/bin/env python3
"""Evidence-bound adaptive plan -> build -> review coordinator for Codex (v0.8.3).

Stdlib only. Never spawns a model, installs dependencies, commits, publishes or
edits source. Agents and approval identities are caller-attested, not host-authenticated.
Use real Codex subagents where supported. Native hooks are not required.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import uuid
from types import SimpleNamespace

from adt_agents import catalogue_roles, name_for
from adt_policy import AssessmentError, RANK, classify, load_assessment
from adt_runtime import (
    Repo, Store, WorkflowError, brief_snapshot, check_reasons, create_run,
    execute_check, gate_reasons, now, record_review, snapshot, tool_identity,
    validate_id,
)

VERSION = 2
REVIEW_TOKEN_PREFIX = "ADT-Review-Token: "
PLAN_TOKEN_PREFIX = "ADT-Plan-Token: "
PLAN_ROLES = {
    "design": "dev-team:plan-review-design", "acceptance": "dev-team:plan-review-acceptance",
    "strategic": "dev-team:plan-review-strategic", "ux": "dev-team:plan-review-ux",
    "parallelization": "dev-team:plan-review-parallelization", "security": "dev-team:security-review",
}
CODE_ROLES = {
    "spec": "dev-team:spec-compliance-review", "quality": "dev-team:quality-gate-review",
    "correctness": "dev-team:correctness-review", "security": "dev-team:security-review",
}
LEGACY_PLAN = ("design", "acceptance")
LEGACY_CODE = ("spec", "quality")
WRITE_ROLE = "dev-team:software-engineer"
MAX_DOC = 1024 * 1024


def _file(path):
    """Read a bounded regular file and reject symlink, hard-link and concurrent edits."""
    path = Path(path).expanduser().absolute()
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > MAX_DOC:
        raise WorkflowError("Review/plan artefact must be one regular, non-hardlinked file of at most 1 MiB.")
    content = path.read_bytes()
    after = path.lstat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise WorkflowError("Artefact changed while being read.")
    return {"path": str(path), "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}


def _same_artifact(item):
    try:
        return _file(item["path"])["sha256"] == item["sha256"]
    except (OSError, WorkflowError, KeyError):
        return False


def _source_path(repo, path):
    """Return an affected worktree path, if this artefact is in Git's file scope."""
    file = Path(path).resolve()
    try:
        relative = file.relative_to(repo.root).as_posix()
    except ValueError:
        return None
    if file.is_relative_to(repo.git_dir):
        return None
    return relative


def _changes(before, after):
    old = before.get("entries", {})
    new = after.get("entries", {})
    return sorted(p for p in set(old) | set(new) if old.get(p) != new.get(p))


def _amend_scope(repo, previous, additions):
    """Validate explicitly granted *exact* worktree paths, never globs."""
    result = list(previous)
    for raw in additions or []:
        if (not raw or raw.startswith(('/', '-')) or '\\' in raw or
                any(part in ('', '.', '..', '.git', '.agentic-dev-team') for part in raw.split('/')) or
                any(c in raw for c in '*?[]{}') or '\x00' in raw):
            raise WorkflowError("Amendment --allow requires exact safe repository-relative paths (no patterns/traversal): " + repr(raw))
        location = repo.root / raw
        if location.is_symlink() or not location.parent.resolve().is_relative_to(repo.root):
            raise WorkflowError("Amendment scope path has a symlink or escapes the repository: " + repr(raw))
        if location.exists() and not location.is_file():
            raise WorkflowError("Amendment scope path must identify a file: " + repr(raw))
        if raw in result:
            raise WorkflowError("Amendment scope already permits this path: " + repr(raw))
        if any(fnmatch.fnmatchcase(raw, existing) for existing in previous):
            raise WorkflowError("Amendment path is already covered by an approved scope pattern: " + repr(raw))
        result.append(raw)
    return result


def _base(repo, ref):
    resolved = repo.git("rev-parse", "--verify", ref + "^{commit}", allow_failure=True).decode().strip()
    if len(resolved) != 40:
        raise WorkflowError("Explicit comparison base is missing or does not resolve to a commit.")
    return resolved


def _scope_errors(repo, flow):
    errors = []
    if _base(repo, flow["base_ref"]) != flow["base_sha"]:
        errors.append("Comparison base moved after workflow start.")
    branch = repo.git("symbolic-ref", "--quiet", "--short", "HEAD", allow_failure=True).decode().strip()
    if branch != flow["branch"]:
        errors.append("Checked-out branch differs from the workflow branch.")
    if flow["plan"] is not None and not _same_artifact(flow["plan"]):
        errors.append("Plan artefact was changed or removed; re-submit and re-review it.")
    return errors


def _open(store, args):
    state = store.load(args.run)
    store.require_active(state)
    flow = state.get("engineering_flow")
    if not flow or flow.get("schema") != VERSION:
        raise WorkflowError("Unknown engineering-flow schema cannot provide current evidence. Stop/finish old runs and start fresh; do not promote stale records.")
    return state, flow


def _phase(flow, *expected):
    if flow["phase"] not in expected:
        raise WorkflowError("Action requires phase " + "/".join(expected) + "; current: " + flow["phase"])


def _same_snapshot(repo, ref, context):
    current = snapshot(repo)
    if current["sha256"] != ref:
        raise WorkflowError(context + ": source HEAD/index/files changed; create fresh evidence.")
    return current


def _review_valid(record, snap):
    if record.get("mode") != "independent" or record.get("snapshot") != snap:
        return False
    return _same_artifact(record.get("report", {}))


def _roles(flow, stage):
    selected = flow.get("selection") or {}
    default = LEGACY_PLAN if stage == "plan" else LEGACY_CODE
    return tuple(selected.get("plan_roles" if stage == "plan" else "code_roles", default))


def _policy_reasons(flow):
    assessment = flow.get("assessment")
    if not assessment:
        return []  # Existing v0.7.2 and explicitly legacy flows remain compatible.
    if not _same_artifact(assessment):
        return ["Assessment was modified or removed; re-submit and re-review the plan."]
    try:
        current = classify(load_assessment(assessment["path"]))
    except (OSError, AssessmentError) as exc:
        return ["Assessment invalid or unavailable: " + str(exc)]
    if current != flow.get("selection"):
        return ["Adaptive policy/assessment no longer matches the reviewed selection."]
    return []


def _selection(path):
    if not path:
        return None, None
    item = _file(path)
    try:
        selected = classify(load_assessment(item["path"]))
    except AssessmentError as exc:
        raise WorkflowError("Invalid bounded discovery assessment: " + str(exc)) from exc
    return item, selected


def _contract_digest(flow):
    return hashlib.sha256(json.dumps(flow.get("check_contracts", {}), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _plan_reasons(flow):
    plan = flow.get("plan")
    if not plan:
        return ["Plan artefact missing."]
    reasons = _policy_reasons(flow)
    if not _same_artifact(plan):
        reasons.append("Plan artefact changed since submission.")
    contracts = flow.get("check_contracts", {})
    if set(contracts) != set(flow["checks"]):
        reasons.append("Required check commands not all bound before approval.")
    contract_sha = _contract_digest(flow)
    if flow.get("approval_contracts_sha256") is not None and flow["approval_contracts_sha256"] != contract_sha:
        reasons.append("Approved check contracts changed after plan acceptance.")
    reviews = flow.get("plan_reviews", {})
    identities = set()
    prior_reports = {r.get("report", {}).get("sha256") for previous in flow.get("plan_review_history", [])
                     for r in previous.values()}
    for role in _roles(flow, "plan"):
        record = reviews.get(role)
        if not record:
            reasons.append("Independent plan review missing: " + role)
            continue
        if record.get("contracts_sha256") != contract_sha:
            reasons.append("Plan review does not cover approved check contract: " + role)
        if flow.get("plan_review_epoch") is not None:
            if (record.get("plan_review_epoch") != flow["plan_review_epoch"]
                    or record.get("plan_sha256") != plan["sha256"]
                    or record.get("assessment_sha256") != (flow.get("assessment") or {}).get("sha256")):
                reasons.append("Plan review does not cover current plan/assessment revision: " + role)
            if record.get("report", {}).get("sha256") in prior_reports:
                reasons.append("Old plan review report reused after revision: " + role)
        if not _review_valid(record, flow["plan_snapshot"]):
            reasons.append("Plan review evidence stale or unverified: " + role)
        if record.get("verdict") != "pass":
            reasons.append("Plan review requested " + record.get("verdict", "unknown") + ": " + role)
        if record.get("agent_id") in identities:
            reasons.append("Plan reviewers share an agent identity.")
        identities.add(record.get("agent_id"))
    return reasons


def start(store, args):
    repo = store.repo
    head = repo.head()
    if head == "UNBORN" or (args.expected_head and args.expected_head != head):
        raise WorkflowError("Current HEAD does not match the requested starting commit.")
    branch = repo.git("symbolic-ref", "--quiet", "--short", "HEAD", allow_failure=True).decode().strip()
    if not branch or branch in {"main", "master"}:
        raise WorkflowError("Start on a named feature branch in a clean disposable worktree.")
    if repo.git("status", "--porcelain", "--untracked-files=normal").strip():
        raise WorkflowError("Start requires a clean worktree. Preserve unrelated changes in another checkout.")
    base_sha = _base(repo, args.base)
    if not args.check:
        raise WorkflowError("At least one mandatory executable check name is required.")
    if not (1 <= args.max_revisions <= 5):
        raise WorkflowError("Max revisions must be between 1 and 5.")
    created = create_run(store, SimpleNamespace(goal=args.goal, require_check=args.check,
                      require_review=list(LEGACY_CODE), gate_action=["publish"]))
    with store.lock():
        state = store.load(created["run_id"])
        state["engineering_flow"] = {
            "schema": VERSION, "phase": "planning", "goal": args.goal,
            "branch": branch, "base_ref": args.base, "base_sha": base_sha,
            "initial_head": head, "initial_snapshot": snapshot(repo), "plan": None,
            "plan_snapshot": None, "plan_reviews": {}, "approval_note": None,
            "assessment": None, "selection": None, "amendments": [],
            "plan_review_epoch": None, "plan_review_history": [],
            "checks": list(dict.fromkeys(args.check)), "check_contracts": {}, "approval_contracts_sha256": None, "tool_receipts": {},
            "allow": list(dict.fromkeys(args.allow or [])), "writer": None,
            "cycle": 0, "max_revisions": args.max_revisions, "history": [],
            "build": None, "sealed": None,
            "limitations": "Host agent IDs and plan approval are caller-attested. No model invocation, commits, hooks or publication occur in this coordinator."
        }
        store.save(state, "engineering flow started")
    return {"run_id": created["run_id"], "phase": "planning", "base_sha": base_sha,
            "head": head, "checks": args.check, "next": "Write a plan then run plan submit."}, 0


def plan_submit(store, args):
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "planning", "plan-review")
        initial = flow["initial_snapshot"]
        current = snapshot(store.repo)
        item = _file(args.file)
        allowed = _source_path(store.repo, item["path"])
        changes = _changes(initial, current)
        if changes and (allowed is None or any(c != allowed for c in changes)):
            raise WorkflowError("Planning modified source outside the submitted plan: " + repr(changes))
        assessment, selected = _selection(args.assessment)
        if flow["plan_reviews"]:
            flow["plan_review_history"].append(flow["plan_reviews"])
        flow.update(phase="plan-review", plan=item, plan_snapshot=current["sha256"],
                    plan_reviews={}, approval_note=None, assessment=assessment, selection=selected,
                    plan_review_epoch=uuid.uuid4().hex)
        state["policies"]["required_review_roles"] = list(_roles(flow, "code"))
        store.save(state, "plan submitted for independent challenge")
    return {"phase": "plan-review", "plan": item, "snapshot": current["sha256"], "changed_paths": changes,
            "selected_profile": selected, "next": "Dispatch only the policy-selected independent plan reviewers; then obtain actual human approval."}, 0


def plan_amend(store, args):
    """Explicitly reopen an in-progress plan without granting approval or reuse.

    The repository may already contain partial work. Scope and exact checks remain
    bounded; any new mandatory checks must be rebound and independently reviewed.
    """
    if not args.reason.strip():
        raise WorkflowError("State the substantive reason for amending an approved plan.")
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "building", "verifying", "reviewing", "revisions-required", "plan-review")
        if flow["phase"] == "plan-review":
            if not flow.get("amendments"):
                raise WorkflowError("Use plan submit for initial planning revisions.")
            _same_snapshot(store.repo, flow["plan_snapshot"], "Open amendment revision")
        if flow["cycle"] > flow["max_revisions"]:
            raise WorkflowError("Revision cap reached; start a newly approved scope instead.")
        if _base(store.repo, flow["base_ref"]) != flow["base_sha"]:
            raise WorkflowError("Comparison base changed; previous approvals cannot be amended in place.")
        branch = store.repo.git("symbolic-ref", "--quiet", "--short", "HEAD", allow_failure=True).decode().strip()
        if branch != flow["branch"]:
            raise WorkflowError("Worktree branch differs from the original reviewed branch.")
        plan = _file(args.file)
        assessment, selected = _selection(args.assessment)
        if flow.get("selection") and not selected:
            raise WorkflowError("A new bounded discovery assessment is required for adaptive-plan amendments.")
        old = flow.get("selection")
        if old and selected:
            if RANK[selected["profile"]] < RANK[old["profile"]]:
                raise WorkflowError("A plan amendment cannot silently downgrade the approved assurance profile.")
            if (not set(old["plan_roles"]).issubset(selected["plan_roles"])
                    or not set(old["code_roles"]).issubset(selected["code_roles"])):
                raise WorkflowError("An amendment cannot silently remove previously required independent reviewers.")
        required = list(dict.fromkeys(args.check)) if args.check else flow["checks"]
        amended_allow = _amend_scope(store.repo, flow["allow"], args.allow)
        if not required:
            raise WorkflowError("Amendment must retain at least one mandatory executable check.")
        for name in required:
            validate_id(name)
        current = snapshot(store.repo)
        changed = _changes(flow["initial_snapshot"], current)
        old_plan_path = _source_path(store.repo, flow["plan"]["path"])
        new_plan_path = _source_path(store.repo, plan["path"])
        unexpected = [x for x in changed if x not in {old_plan_path, new_plan_path}
                      and amended_allow and not any(fnmatch.fnmatchcase(x, a) for a in amended_allow)]
        if unexpected:
            raise WorkflowError("Amendment would accept unapproved source paths: " + repr(unexpected))
        if (plan["sha256"] == flow["plan"]["sha256"]
                and (assessment or {}) == (flow.get("assessment") or {})
                and required == flow["checks"] and amended_allow == flow["allow"]):
            raise WorkflowError("Amendment has no changed plan, assessment, checks or exact file scope.")
        flow["history"].append({"cycle": flow["cycle"], "build": flow["build"],
                               "reviews": state["reviews"], "checks": state["checks"],
                               "tool_receipts": flow["tool_receipts"],
                               "event": "plan-amendment", "recorded_at": now()})
        if flow["plan_reviews"]:
            flow["plan_review_history"].append(flow["plan_reviews"])
        flow["amendments"].append({"old_plan": flow["plan"], "old_assessment": flow.get("assessment"),
                                  "old_selection": flow.get("selection"),
                                  "previous_phase": flow["phase"], "source": brief_snapshot(current),
                                  "added_scope": amended_allow[len(flow["allow"]):],
                                  "reason": args.reason.strip(), "at": now()})
        flow.update(phase="plan-review", plan=plan, plan_snapshot=current["sha256"],
                    plan_reviews={}, approval_note=None, approval_contracts_sha256=None,
                    assessment=assessment, selection=selected, checks=required,
                    allow=amended_allow, plan_review_epoch=uuid.uuid4().hex,
                    check_contracts={key: val for key, val in flow["check_contracts"].items() if key in required},
                    build=None, writer=None, sealed=None, tool_receipts={})
        state["checks"] = {}
        state["reviews"] = {}
        state["policies"]["required_checks"] = list(required)
        state["policies"]["required_review_roles"] = list(_roles(flow, "code"))
        store.save(state, "prior plan and implementation evidence invalidated; fresh reviews and human approval required")
    return {"phase": "plan-review", "outcome": "INCOMPLETE", "plan": plan,
            "snapshot": current["sha256"], "selected_profile": selected,
            "next": "Rebind changed mandatory check commands, dispatch fresh plan reviewers, obtain fresh human approval; prior checks/reviews are unusable."}, 0


def _attestation(args, snap):
    agent = args.agent_id.strip()
    if not agent or len(agent) > 256:
        raise WorkflowError("Supply the observed native agent/thread ID; do not fabricate an identity.")
    if args.snapshot != snap:
        raise WorkflowError("Review was not bound to the current required snapshot.")
    item = _file(args.report)
    return {"agent_id": agent, "snapshot": snap, "verdict": args.verdict,
            "mode": args.mode, "report": item, "recorded_at": now(),
            "attestation": "Caller-provided native agent ID and role, not host-authenticated"}


def plan_review(store, args):
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "plan-review")
        if not _same_artifact(flow["plan"]):
            raise WorkflowError("Plan artefact changed; re-submit it and re-run independent review.")
        _same_snapshot(store.repo, flow["plan_snapshot"], "Plan review")
        if set(flow["check_contracts"]) != set(flow["checks"]):
            raise WorkflowError("Bind every mandatory check command before independent plan review.")
        if args.role not in _roles(flow, "plan"):
            raise WorkflowError("Plan reviewer role is not selected by the reviewed policy: " + args.role)
        if args.role in flow["plan_reviews"]:
            raise WorkflowError("Plan review for this role is already recorded; resubmit and re-review the plan before replacing its verdict.")
        record = _attestation(args, flow["plan_snapshot"])
        if flow.get("assessment") or flow.get("amendments"):
            try:
                if PLAN_TOKEN_PREFIX + flow["plan_review_epoch"] not in Path(record["report"]["path"]).read_text().splitlines():
                    raise WorkflowError("Plan review report must include the current plan revision token on its own line.")
            except (OSError, UnicodeError) as exc:
                raise WorkflowError("Plan-review report must be readable UTF-8 text.") from exc
        previous_hashes = {r.get("report", {}).get("sha256") for prior in flow.get("plan_review_history", [])
                           for r in prior.values()}
        if record["report"]["sha256"] in previous_hashes:
            raise WorkflowError("Cannot replay a previous plan review report after amendment or re-submission.")
        record["contracts_sha256"] = _contract_digest(flow)
        record["plan_sha256"] = flow["plan"]["sha256"]
        record["assessment_sha256"] = (flow.get("assessment") or {}).get("sha256")
        record["plan_review_epoch"] = flow["plan_review_epoch"]
        other = next((v for k, v in flow["plan_reviews"].items() if k != args.role), None)
        if other and other["agent_id"] == record["agent_id"]:
            raise WorkflowError("Distinct independent reviewers must use distinct native agent IDs.")
        flow["plan_reviews"][args.role] = record
        store.save(state, "plan " + args.role + " review: " + record["verdict"])
    return {"phase": "plan-review", "role": args.role, "verdict": record["verdict"], "evidence": record}, 0


def plan_accept(store, args):
    if not args.approval_note.strip():
        raise WorkflowError("An explicit operator-approved plan note is required; this is not authenticated human approval.")
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "plan-review")
        errors = _plan_reasons(flow) + _scope_errors(store.repo, flow)
        _same_snapshot(store.repo, flow["plan_snapshot"], "Plan acceptance")
        if errors:
            code = 1 if any(r.get("verdict") == "changes" for r in flow["plan_reviews"].values()) else 2
            return {"outcome": "FAIL" if code == 1 else "INCOMPLETE", "reasons": errors}, code
        flow.update(phase="ready-to-build", approval_note=args.approval_note.strip(), approved_at=now(),
                    approval_contracts_sha256=_contract_digest(flow))
        store.save(state, "reviewed plan accepted by operator")
    return {"phase": "ready-to-build", "outcome": "PASS", "note": "Operator attestation only, not evidence of external approval."}, 0


def build_start(store, args):
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "ready-to-build", "revisions-required")
        if flow["cycle"] > flow["max_revisions"]:
            raise WorkflowError("Revision limit reached. Stop and reassess the plan before further writes.")
        errors = _scope_errors(store.repo, flow) + _plan_reasons(flow)
        if errors:
            raise WorkflowError("Build cannot start: " + "; ".join(errors))
        current = snapshot(store.repo)
        if flow["phase"] == "ready-to-build" and current["sha256"] != flow["plan_snapshot"]:
            raise WorkflowError("Source changed since plan acceptance.")
        agent = args.agent_id.strip()
        if not agent or len(agent) > 256:
            raise WorkflowError("Supply the actual observed writer agent/thread ID.")
        if agent in {r.get("agent_id") for r in flow["plan_reviews"].values()}:
            raise WorkflowError("The implementation writer cannot be one of the independent plan challengers.")
        if flow["phase"] == "revisions-required":
            flow["history"].append({"cycle": flow["cycle"], "build": flow["build"], "reviews": state["reviews"],
                                   "checks": state["checks"], "tool_receipts": flow["tool_receipts"], "recorded_at": now()})
            state["reviews"] = {}
            state["checks"] = {}  # Old failed/passed attempts are history, never current verification.
        flow["cycle"] += 1
        flow.update(phase="building", writer=agent, build={"writer": agent, "started": brief_snapshot(current),
                    "started_at": now()}, sealed=None, tool_receipts={})
        store.save(state, "build cycle " + str(flow["cycle"]) + " claimed by writer")
    return {"phase": "building", "cycle": flow["cycle"], "writer": agent,
            "source_snapshot": current["sha256"], "next": "Writer edits scoped source, then build finish."}, 0


def build_repair(store, args):
    """Open a bounded writer revision after a failed check or review-stage defect.

    Never edits application files, alters an approved check or copies earlier PASS
    receipts. A new build cycle and full fresh verification are mandatory.
    """
    if not args.reason.strip():
        raise WorkflowError("Record the actual failed check or defect before repair.")
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "verifying", "reviewing")
        if args.agent_id != flow["writer"]:
            raise WorkflowError("Only the claiming build writer may request repair; other agents must not write.")
        if flow["cycle"] > flow["max_revisions"]:
            raise WorkflowError("Revision cap reached; stop for a new explicit decision.")
        if any(x.get("status") == "running" for x in state["checks"].values()):
            raise WorkflowError("Cannot begin a repair while a verification command is still running.")
        reasons = _scope_errors(store.repo, flow) + _plan_reasons(flow)
        if reasons:
            raise WorkflowError("Use an explicit plan amendment for stale scope or plan: " + "; ".join(reasons))
        current = snapshot(store.repo)
        flow.update(phase="revisions-required", sealed=None,
                    revision_reasons=["writer repair: " + args.reason.strip()])
        store.save(state, "writer requested fresh rework after failed verification or review")
    return {"outcome": "INCOMPLETE", "phase": "revisions-required", "cycle": flow["cycle"],
            "reason": args.reason.strip(), "snapshot": current["sha256"],
            "next": "Run build start for a new bounded cycle; repair and rerun all checks and reviews."}, 0


def budget_extend(store, args):
    """Record one explicit budget increase without approving work or altering evidence."""
    if not args.run:
        raise WorkflowError("Budget extension requires an explicit --run matching the active run.")
    reason, approval = args.reason.strip(), args.approval_note.strip()
    if not reason or not approval or len(reason) > 4096 or len(approval) > 4096:
        raise WorkflowError("Supply a substantive reason and explicit operator approval note, each at most 4096 characters.")
    if (len(args.expected_snapshot) != 64 or
            any(c not in "0123456789abcdef" for c in args.expected_snapshot)):
        raise WorkflowError("Expected snapshot must be an exact lowercase SHA-256 digest.")
    if (len(args.expected_base) != 40 or
            any(c not in "0123456789abcdef" for c in args.expected_base)):
        raise WorkflowError("Expected base must be an exact lowercase commit SHA.")
    with store.lock():
        if args.run != store.active_id():
            raise WorkflowError("Explicit --run does not match the active run.")
        state, flow = _open(store, args)
        _phase(flow, "verifying")
        previous = flow["max_revisions"]
        if previous != args.expected_max_revisions or flow["cycle"] != args.expected_cycle:
            raise WorkflowError("Budget or cycle changed since the explicit extension decision.")
        if not 1 <= previous <= 5 or flow["cycle"] != previous + 1:
            raise WorkflowError("Budget extension requires the exhausted final build cycle.")
        if args.max_revisions != previous + 1 or args.max_revisions > 5:
            raise WorkflowError("Budget extension must add exactly one revision without exceeding the existing maximum of 5.")
        if args.expected_base != flow["base_sha"] or args.expected_branch != flow["branch"]:
            raise WorkflowError("Expected base or branch does not match this run.")
        errors = _scope_errors(store.repo, flow) + _plan_reasons(flow)
        if errors:
            raise WorkflowError("Cannot extend a stale plan or scope: " + "; ".join(errors))
        build = flow.get("build") or {}
        frozen = build.get("snapshot") or {}
        if not build.get("finished_at") or not frozen.get("sha256"):
            raise WorkflowError("Budget extension requires a completed build and frozen source snapshot.")
        if args.expected_snapshot != frozen["sha256"]:
            raise WorkflowError("Expected source does not match the completed build snapshot.")
        current = _same_snapshot(store.repo, frozen["sha256"], "Budget extension")
        if any(check.get("status") == "running" for check in state["checks"].values()):
            raise WorkflowError("Cannot extend the budget while any recorded verification command is running.")
        extensions = flow.get("budget_extensions", [])
        if not isinstance(extensions, list) or len(extensions) >= 4:
            raise WorkflowError("Budget extension history is invalid or has reached its bounded maximum.")
        record = {"run_id": state["run_id"], "old_max_revisions": previous,
                  "new_max_revisions": args.max_revisions, "cycle": flow["cycle"],
                  "source": brief_snapshot(current), "base_sha": flow["base_sha"],
                  "branch": flow["branch"], "reason": reason, "approval_note": approval,
                  "approval_identity_authenticated": False, "recorded_at": now()}
        flow["max_revisions"] = args.max_revisions
        flow["budget_extensions"] = extensions + [record]
        store.save(state, "operator-attested budget extension from " + str(previous) + " to " + str(args.max_revisions))
    return {"run_id": state["run_id"], "outcome": "INCOMPLETE", "phase": flow["phase"],
            "cycle": flow["cycle"], "max_revisions": flow["max_revisions"],
            "budget_extension_count": len(flow["budget_extensions"]), "extension": record,
            "host_identity_authenticated": False,
            "note": "Budget approval is caller-attested; no amended plan, implementation or publication is approved by this transition.",
            "next": "Use plan amend for changed scope or check contracts, or build repair for an unchanged approved plan. Their existing review, approval and fresh-evidence requirements still apply."}, 0


def build_finish(store, args):
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "building")
        if args.agent_id != flow["writer"]:
            raise WorkflowError("Only the observed claiming writer may complete this build cycle.")
        if not args.summary.strip():
            raise WorkflowError("A substantive implementation summary is required.")
        current = snapshot(store.repo)
        if current["sha256"] == flow["build"]["started"]["sha256"]:
            raise WorkflowError("No source changes observed; cannot claim implementation completed.")
        errors = _scope_errors(store.repo, flow)
        if errors:
            raise WorkflowError("Cannot finish a build with stale plan/scope: " + "; ".join(errors))
        # Baseline for scope uses entries of the planned source, not just a SHA.
        prior = flow["initial_snapshot"]
        changed = _changes(prior, current)
        plan_rel = _source_path(store.repo, flow["plan"]["path"])
        changed = [x for x in changed if x != plan_rel]
        if not changed:
            raise WorkflowError("Only the plan artefact changed; no implementation changes found.")
        if flow["allow"]:
            outside = [p for p in changed if not any(fnmatch.fnmatchcase(p, a) for a in flow["allow"])]
            if outside:
                raise WorkflowError("Changed files are outside the reviewed implementation scope: " + repr(outside))
        flow["build"].update(finished_at=now(), review_token=uuid.uuid4().hex, summary=args.summary.strip(),
                             snapshot=brief_snapshot(current), changed_files=changed)
        flow["phase"] = "verifying"
        store.save(state, "build finished; fresh checks required")
    return {"phase": "verifying", "cycle": flow["cycle"], "snapshot": current["sha256"],
            "changed_files": changed, "required_checks": flow["checks"]}, 0


def _reject_publishing_check(argv):
    """Reject obvious mutating/publishing commands. Not a shell sandbox.

    A repository-defined script or interpreter can still have arbitrary side
    effects; the host must inspect commands and use a disposable environment.
    """
    tool = Path(argv[0]).name.lower()
    arguments = [x.lower() for x in argv[1:]]
    primary = arguments[0] if arguments else ""
    forbidden = {
        "gh": True, "aws": True, "kubectl": True, "helm": True,
        "git": primary in {"push", "commit", "reset", "clean", "checkout", "rebase", "merge", "tag"},
        "docker": primary in {"push", "build", "run", "exec"} or arguments[:2] in (["compose", "up"], ["compose", "down"]),
        "npm": primary in {"install", "ci", "publish"},
        "pnpm": primary in {"install", "publish"},
        "yarn": primary in {"add", "install", "publish"},
        "composer": primary in {"install", "update", "require", "remove"},
        "terraform": True, "pip": primary in {"install", "uninstall"},
    }
    if forbidden.get(tool, False):
        raise WorkflowError("Known publishing/mutating command is not an executable quality check: " + tool)


def bind_check(store, args):
    """Freeze the exact executable check command before plan reviewers sign off."""
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "plan-review")
        if flow["plan_reviews"]:
            raise WorkflowError("Check contracts must be bound before independent plan reviews.")
        if args.name not in flow["checks"]:
            raise WorkflowError("Only declared mandatory checks may have a command contract.")
        argv = list(args.command)
        if argv[:1] == ["--"]:
            argv = argv[1:]
        if not argv:
            raise WorkflowError("Supply the inspected check command after '--'.")
        _reject_publishing_check(argv)
        flow["check_contracts"][args.name] = argv
        store.save(state, "Bound mandatory check command before plan review: " + args.name)
    return {"name": args.name, "argv": argv, "contract_sha256": _contract_digest(flow),
            "note": "Command is approved only after both independent plan reviews and explicit plan acceptance."}, 0


def _code_review_reasons(flow, reviews, current_sha):
    reasons = []
    token = (flow.get("build") or {}).get("review_token")
    if not token:
        return ["Missing current build review token; cannot certify fresh reviews."]
    seen = set()
    previous_hashes = {r.get("report_sha256") for item in flow.get("history", [])
                       for r in item.get("reviews", {}).values()}
    for role in _roles(flow, "code"):
        r = reviews.get(role)
        if not r:
            reasons.append("Required post-build review missing: " + role)
            continue
        if r.get("mode") != "independent" or r.get("verdict") not in {"pass", "changes", "incomplete"}:
            reasons.append("Review is not an independent valid verdict: " + role)
        if r.get("agent_id") in seen or r.get("agent_id") == flow.get("writer"):
            reasons.append("Review agent IDs collide with writer or another reviewer.")
        seen.add(r.get("agent_id"))
        if r.get("snapshot") != current_sha or r.get("cycle") != flow["cycle"] or r.get("review_token") != token:
            reasons.append("Post-build review is stale for this revision: " + role)
        if r.get("report_sha256") in previous_hashes:
            reasons.append("Prior-revision report was reused: " + role)
        report = {"path": r.get("report"), "sha256": r.get("report_sha256")}
        if not _same_artifact(report):
            reasons.append("Post-build review report missing or changed: " + role)
            continue
        try:
            if REVIEW_TOKEN_PREFIX + token not in Path(r["report"]).read_text().splitlines():
                reasons.append("Post-build review is missing current revision token: " + role)
        except (OSError, UnicodeError):
            reasons.append("Post-build review report is unreadable: " + role)
    return reasons


def run_check(store, args):
    state, flow = _open(store, args)
    _phase(flow, "verifying")
    if args.name not in flow["checks"]:
        raise WorkflowError("Check is not in the approved mandatory list: " + args.name)
    argv = list(args.command)
    if argv[:1] == ["--"]:
        argv = argv[1:]
    if not argv:
        raise WorkflowError("Provide an inspected executable/argument array after '--'.")
    _reject_publishing_check(argv)
    if argv != flow["check_contracts"].get(args.name):
        raise WorkflowError("Check differs from pre-approved exact command for " + args.name + "; re-review the plan to change the contract.")
    before = tool_identity(store.repo, argv)
    record = execute_check(store, SimpleNamespace(run=args.run, name=args.name, timeout=args.timeout, command=argv))
    try:
        after = tool_identity(store.repo, argv)
        problem = None
    except (OSError, WorkflowError) as exc:
        after = None
        problem = str(exc)
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "verifying")
        flow["tool_receipts"][args.name] = {"attempt_id": record["attempt_id"],
                         "argv": argv, "before": before, "after": after,
                         "problem": problem, "recorded_at": now()}
        store.save(state, "flow check " + args.name + ": " + record["status"])
    return {"check": args.name, "status": record["status"], "exit_code": record["exit_code"],
            "snapshot": record["snapshot"], "receipt_valid": before == after and problem is None,
            "log": record["log"]}, 0 if record["status"] == "passed" and before == after and problem is None else 1


def _check_receipts(store, state, flow, current):
    problems = check_reasons(state, flow["checks"], current)
    for name in flow["checks"]:
        check = state["checks"].get(name)
        receipt = flow["tool_receipts"].get(name)
        if not check or check.get("status") != "passed":
            continue
        if not receipt or receipt.get("attempt_id") != check.get("attempt_id") or receipt.get("argv") != check.get("argv"):
            problems.append("Missing or substituted check receipt: " + name)
            continue
        if receipt.get("problem") or receipt["before"] != receipt["after"]:
            problems.append("Executable/script changed while running check: " + name)
            continue
        try:
            if tool_identity(store.repo, check["argv"]) != receipt["after"]:
                problems.append("Executable/script changed since verification: " + name)
        except (OSError, WorkflowError) as exc:
            problems.append("Check tool unavailable or stale: " + name + ": " + str(exc))
    return problems


def verification_seal(store, args):
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "verifying")
        current = _same_snapshot(store.repo, flow["build"]["snapshot"]["sha256"], "Verification")
        issues = _scope_errors(store.repo, flow) + _check_receipts(store, state, flow, current)
        if issues:
            failed = any(state["checks"].get(n, {}).get("status") in {"failed", "timed_out", "changed_snapshot"} for n in flow["checks"])
            return {"outcome": "FAIL" if failed else "INCOMPLETE", "phase": "verifying", "reasons": issues}, 1 if failed else 2
        flow["sealed"] = {"snapshot": current["sha256"], "at": now(),
                          "check_attempts": {n: state["checks"][n]["attempt_id"] for n in flow["checks"]}}
        flow["phase"] = "reviewing"
        store.save(state, "fresh executed checks sealed for review")
    return {"outcome": "PASS", "phase": "reviewing", "snapshot": current["sha256"],
            "next": "Dispatch independent spec-compliance and quality reviewers."}, 0


def code_review(store, args):
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "reviewing")
        sealed = flow["sealed"]["snapshot"]
        _same_snapshot(store.repo, sealed, "Post-build review")
        if args.role not in _roles(flow, "code"):
            raise WorkflowError("Post-build reviewer role is not selected by the reviewed policy: " + args.role)
        if args.role in state["reviews"]:
            raise WorkflowError("Build review role already recorded; request a revision before replacing a verdict.")
        if args.agent_id == flow["writer"]:
            raise WorkflowError("The build writer cannot certify an independent review.")
        other = next((v for k, v in state["reviews"].items() if k != args.role), None)
        if other and other.get("agent_id") == args.agent_id:
            raise WorkflowError("Independent post-build reviewers must have distinct agent IDs.")
        if args.snapshot != sealed:
            raise WorkflowError("Reviewer snapshot does not equal the fresh post-build seal.")
        if not args.agent_id.strip() or len(args.agent_id) > 256:
            raise WorkflowError("An actual observed agent/thread ID is required.")
        item = _file(args.report)
        token = flow["build"].get("review_token")
        if not token:
            raise WorkflowError("No final build revision token exists for review.")
        try:
            if REVIEW_TOKEN_PREFIX + token not in Path(item["path"]).read_text().splitlines():
                raise WorkflowError("Review report must contain the current build revision token on its own line.")
        except (OSError, UnicodeError) as exc:
            raise WorkflowError("Review report is not readable text.") from exc
        seen_hashes = {v.get("report_sha256") for item_history in flow.get("history", [])
                       for v in item_history.get("reviews", {}).values()}
        if item["sha256"] in seen_hashes:
            raise WorkflowError("Cannot reuse an old revision's report with a new snapshot.")
        record = {"role": args.role, "agent_id": args.agent_id, "mode": args.mode,
                  "verdict": args.verdict, "snapshot": sealed, "report": item["path"],
                  "report_sha256": item["sha256"], "cycle": flow["cycle"], "review_token": token, "recorded_at": now(),
                  "attestation": "Caller-supplied native agent identity and verdict, not host-authenticated"}
        state["reviews"][args.role] = record
        store.save(state, "post-build " + args.role + " review: " + args.verdict)
    return {"phase": "reviewing", "role": args.role, "verdict": record["verdict"],
            "snapshot": sealed, "independent_identity": "caller-attested, not host-authenticated"}, 0


def review_decide(store, args):
    with store.lock():
        state, flow = _open(store, args)
        _phase(flow, "reviewing")
        current = snapshot(store.repo)
        issues = _scope_errors(store.repo, flow) + _plan_reasons(flow)
        if current["sha256"] != flow["sealed"]["snapshot"]:
            issues.append("Source changed since verification/review seal; re-run build and checks.")
        issues += _check_receipts(store, state, flow, current)
        issues += _code_review_reasons(flow, state["reviews"], current["sha256"])
        recorded = list(state["reviews"].values())
        requested = [r for r in recorded if r.get("role") in _roles(flow, "code") and r.get("verdict") == "changes"]
        # A genuine current changes verdict may request a new cycle immediately.
        # Other reviewer roles need not complete a doomed pass; NONE are credited later.
        # Validate the requesting report in isolation, and require current checks/plan.
        review_errors = _code_review_reasons(flow, {r["role"]: r for r in requested}, current["sha256"])
        valid_requested = bool(requested) and all(e.startswith("Required post-build review missing") for e in review_errors)
        non_review_issues = _scope_errors(store.repo, flow) + _plan_reasons(flow) + _check_receipts(store, state, flow, current)
        if requested and valid_requested and not non_review_issues and current["sha256"] == flow["sealed"]["snapshot"]:
            reviews = recorded
            flow["phase"] = "revisions-required"
            flow["revision_reasons"] = [r["role"] for r in reviews if r["verdict"] == "changes"]
            store.save(state, "changes requested; next implementation cycle required")
            return {"outcome": "FAIL", "phase": "revisions-required", "reasons": flow["revision_reasons"],
                    "next": "Start another single-writer build cycle after reviewing the findings."}, 1
        if issues:
            return {"outcome": "FAIL" if any(r.get("verdict") == "changes" for r in recorded) else "INCOMPLETE",
                    "phase": "reviewing", "reasons": issues}, 1 if any(r.get("verdict") == "changes" for r in recorded) else 2
        reasons = gate_reasons(state, store.repo, "publish", current)
        if reasons:
            return {"outcome": "INCOMPLETE", "phase": "reviewing", "reasons": reasons}, 2
        state["status"] = "complete"
        flow["phase"] = "accepted"
        flow["accepted_at"] = now()
        flow["accepted_snapshot"] = brief_snapshot(current)
        store.save(state, "engineering workflow verified and accepted; no publication")
    return {"outcome": "PASS", "phase": "accepted", "snapshot": brief_snapshot(current),
            "published": False, "note": "Local executed checks and caller-attested independent reviews. No commit, PR or deployment. Host IDs not authenticated."}, 0


def _packet(store, flow, stage):
    roles = {r["id"]: r for r in catalogue_roles()}
    if stage == "plan":
        _phase(flow, "plan-review")
        selected = {role: PLAN_ROLES[role] for role in _roles(flow, "plan")}
        snap = flow["plan_snapshot"]
        wave = 0
    elif stage == "build":
        _phase(flow, "ready-to-build", "building", "revisions-required")
        selected = {"writer": WRITE_ROLE}
        snap = snapshot(store.repo)["sha256"]
        wave = 1
    elif stage == "review":
        _phase(flow, "reviewing")
        selected = {role: CODE_ROLES[role] for role in _roles(flow, "code")}
        snap = flow["sealed"]["snapshot"]
        wave = 2 + flow["cycle"]
    else:
        raise WorkflowError("Unknown dispatch phase.")
    out = []
    for role, role_id in selected.items():
        item = roles[role_id]
        out.append({"role": role, "role_id": role_id, "agent_name": name_for(item),
                    "role_source": item["path"], "wave": wave,
                    "read_only": stage != "build", "owner_agent_id": None,
                    "review_token": flow["build"].get("review_token") if stage == "review" else None,
                    "plan_review_token": flow.get("plan_review_epoch") if stage == "plan" else None,
                    "scope_snapshot": snap, "plan_sha256": flow["plan"]["sha256"] if flow["plan"] else None,
                    "prompt": ("Work ONLY in " + str(store.repo.root) + " at the indicated snapshot. "
                      "In YOUR agent session, report actual pwd, git root, HEAD and host-provided agent/thread ID. "
                      "If you cannot prove the executing checkout and snapshot, stop and report INCOMPLETE. "
                      "Use the installed specialist instructions for " + role_id + ". "
                      + ("Review plan at " + flow["plan"]["path"] + " against goal/acceptance/risks and the source-cited complexity assessment. No changes to code. "
                         + ("Include exact line " + PLAN_TOKEN_PREFIX + flow["plan_review_epoch"] + " in the report. "
                            if flow.get("assessment") or flow.get("amendments") else "") if stage == "plan" else
                         "Implement the accepted plan with one writer, stay within file ownership, and do not publish. " if stage == "build" else
                         "Review the finished code and fresh check evidence against the accepted plan. Do not fix code. Include exact line " + REVIEW_TOKEN_PREFIX + flow["build"]["review_token"] + " in the report. ")
                      + "Report concrete evidence, verdict and outstanding verification. Role identity is caller-attested; no fake agents.")})
    return {"status": "prepared_not_dispatched", "stage": stage, "repo": str(store.repo.root),
            "base_sha": flow["base_sha"], "source_snapshot": snap, "cycle": flow["cycle"],
            "agents": out, "next": "Use actual host subagents. Spawn parallel read-only reviewers only within the same wave. The coordinator does not spawn models."}


def _efficiency_observations(state, flow):
    """Report bounded observed durations without inventing model/token attribution."""
    def duration(a, b):
        try:
            return max(0.0, (dt.datetime.fromisoformat(b) - dt.datetime.fromisoformat(a)).total_seconds())
        except (TypeError, ValueError):
            return None

    retained = list(state["checks"].values())
    for prior in flow.get("history", []):
        retained.extend(prior.get("checks", {}).values())
    spent = [duration(c.get("started_at"), c.get("finished_at")) for c in retained]
    spent = [v for v in spent if v is not None]
    wall = duration(state.get("created_at"), now())
    return {
        "wall_seconds_including_human_idle": round(wall, 1) if wall is not None else None,
        "retained_check_attempts": len(retained),
        "retained_check_subprocess_seconds": round(sum(spent), 1),
        "current_plan_reviews": len(flow.get("plan_reviews", {})),
        "current_build_reviews": len(state.get("reviews", {})),
        "amendments": len(flow.get("amendments", [])),
        "observed_events": len(state.get("events", [])),
        "limits": "Check attempts overwritten within a cycle and events evicted from the bounded ledger are not counted. No model/agent tokens or unattended-agent time are measured; wall time includes human pauses.",
    }


def describe(store, args):
    state = store.load(args.run)
    flow = state.get("engineering_flow")
    if not flow:
        raise WorkflowError("No engineering flow found in this worktree.")
    current = snapshot(store.repo)
    issues = _scope_errors(store.repo, flow)
    if flow["plan"] and not _same_artifact(flow["plan"]):
        issues.append("Plan artefact changed.")
    if flow["phase"] in {"reviewing", "accepted"}:
        if not flow["sealed"] or current["sha256"] != flow["sealed"]["snapshot"]:
            issues.append("Final source snapshot differs from accepted review scope.")
        issues += _check_receipts(store, state, flow, current)
        issues += _plan_reasons(flow)
        issues += _code_review_reasons(flow, state["reviews"], current["sha256"])
        for role in _roles(flow, "code"):
            r = state["reviews"].get(role)
            if r and (r.get("mode") != "independent" or r.get("verdict") != "pass"):
                issues.append("Post-build review is not a passing independent verdict: " + role)
    changes = any(r.get("verdict") == "changes" for r in flow["plan_reviews"].values()) or any(r.get("verdict") == "changes" for r in state["reviews"].values())
    outcome = "FAIL" if changes or flow["phase"] == "revisions-required" else "INCOMPLETE"
    if flow["phase"] == "accepted" and not issues and state["status"] == "complete":
        outcome = "PASS"
    return {"run_id": state["run_id"], "phase": flow["phase"], "outcome": outcome,
            "selected_profile": flow.get("selection"), "assessment": flow.get("assessment"),
            "plan_review_token": flow.get("plan_review_epoch") if flow["phase"] == "plan-review" else None,
            "required_plan_roles": list(_roles(flow, "plan")), "required_code_roles": list(_roles(flow, "code")),
            "amendment_count": len(flow.get("amendments", [])),
            "budget_extension_count": len(flow.get("budget_extensions", [])),
            "efficiency_observations": _efficiency_observations(state, flow),
            "cycle": flow["cycle"], "max_revisions": flow["max_revisions"],
            "repo": str(store.repo.root), "base_sha": flow["base_sha"],
            "current_snapshot": brief_snapshot(current), "required_checks": flow["checks"],
            "check_status": {n: state["checks"].get(n, {}).get("status", "missing") for n in flow["checks"]},
            "check_contracts": flow.get("check_contracts", {}),
            "review_token": (flow.get("build") or {}).get("review_token") if flow["phase"] in {"reviewing", "accepted"} else None,
            "plan_reviews": {k: v["verdict"] for k, v in flow["plan_reviews"].items()},
            "code_reviews": {k: v["verdict"] for k, v in state["reviews"].items()},
            "writer": flow["writer"], "issues": issues, "published": False,
            "host_identity_authenticated": False, "host_hooks_required": False}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", default=".")
    p.add_argument("--run", help="Specific ledger run; defaults to active run.")
    sub = p.add_subparsers(dest="group", required=True)
    run = sub.add_parser("start", help="Create one pinned plan/build/review flow in a clean feature worktree.")
    run.add_argument("--goal", required=True)
    run.add_argument("--base", required=True, help="Explicit known comparison base SHA or ref.")
    run.add_argument("--expected-head", help="Optional exact starting HEAD SHA.")
    run.add_argument("--check", action="append", required=True, help="Name of a mandatory check, repeated as needed.")
    run.add_argument("--allow", action="append", help="Allowed implementation file glob; repeated. Optional.")
    run.add_argument("--max-revisions", type=int, default=2)
    sub.add_parser("status")
    dispatch = sub.add_parser("dispatch", help="Prepare role-specific, scope-bound host dispatch packets; no models spawned.")
    dispatch.add_argument("--stage", choices=("plan", "build", "review"), required=True)
    plan = sub.add_parser("plan").add_subparsers(dest="action", required=True)
    submit = plan.add_parser("submit")
    submit.add_argument("--file", required=True)
    submit.add_argument("--assessment", help="Bounded evidence-backed discovery JSON; enables adaptive reviewer selection.")
    amend = plan.add_parser("amend", help="Invalidate old approval and review/verification receipts for a reviewed plan change.")
    amend.add_argument("--file", required=True)
    amend.add_argument("--assessment", help="Fresh discovery JSON required when adaptive policy was already active.")
    amend.add_argument("--reason", required=True)
    amend.add_argument("--check", action="append", help="Replace the full mandatory check-name list for the amended plan.")
    amend.add_argument("--allow", action="append", help="Explicitly add one safe exact repository-relative source file per occurrence; fresh review and human approval required.")
    pr = plan.add_parser("review")
    pr.add_argument("--role", choices=tuple(PLAN_ROLES), required=True)
    pa = plan.add_parser("accept")
    pa.add_argument("--approval-note", required=True)
    build = sub.add_parser("build").add_subparsers(dest="action", required=True)
    bs = build.add_parser("start")
    bs.add_argument("--agent-id", required=True)
    bf = build.add_parser("finish")
    bf.add_argument("--agent-id", required=True)
    bf.add_argument("--summary", required=True)
    repair = build.add_parser("repair", help="Request bounded rework after failed verification or review.")
    repair.add_argument("--agent-id", required=True)
    repair.add_argument("--reason", required=True)
    budget = sub.add_parser("budget").add_subparsers(dest="action", required=True)
    extend = budget.add_parser("extend", help="Record an explicit one-revision budget extension for the exhausted active run; no work is approved or executed.",
                               description="Requires the global --run option naming the active run. Budget approval is caller-attested; no work is approved or executed.")
    extend.add_argument("--expected-max-revisions", type=int, required=True)
    extend.add_argument("--expected-cycle", type=int, required=True)
    extend.add_argument("--expected-snapshot", required=True)
    extend.add_argument("--expected-base", required=True)
    extend.add_argument("--expected-branch", required=True)
    extend.add_argument("--max-revisions", type=int, required=True)
    extend.add_argument("--reason", required=True)
    extend.add_argument("--approval-note", required=True)
    check = sub.add_parser("check").add_subparsers(dest="action", required=True)
    bind = check.add_parser("bind", help="Bind a mandatory check to its exact inspected command before plan reviews.")
    bind.add_argument("name")
    bind.add_argument("command", nargs=argparse.REMAINDER)
    runcheck = check.add_parser("run")
    runcheck.add_argument("name")
    runcheck.add_argument("--timeout", type=int, default=300)
    runcheck.add_argument("command", nargs="*")
    verify = sub.add_parser("verify").add_subparsers(dest="action", required=True)
    verify.add_parser("seal")
    reviews = sub.add_parser("review").add_subparsers(dest="action", required=True)
    cr = reviews.add_parser("record")
    cr.add_argument("--role", choices=tuple(CODE_ROLES), required=True)
    reviews.add_parser("decide")
    for obj in (pr, cr):
        obj.add_argument("--agent-id", required=True)
        obj.add_argument("--snapshot", required=True)
        obj.add_argument("--report", required=True)
        obj.add_argument("--verdict", choices=("pass", "changes", "incomplete"), required=True)
        obj.add_argument("--mode", choices=("independent", "single"), required=True)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        repo = Repo(args.repo)
        store = Store(repo)
        if args.group == "start": value, code = start(store, args)
        elif args.group == "status": value, code = describe(store, args), 0
        elif args.group == "dispatch":
            _, flow = _open(store, args)
            value, code = _packet(store, flow, args.stage), 0
        elif args.group == "plan":
            if args.action == "submit": value, code = plan_submit(store, args)
            elif args.action == "amend": value, code = plan_amend(store, args)
            elif args.action == "review": value, code = plan_review(store, args)
            else: value, code = plan_accept(store, args)
        elif args.group == "build":
            if args.action == "start": value, code = build_start(store, args)
            elif args.action == "repair": value, code = build_repair(store, args)
            else: value, code = build_finish(store, args)
        elif args.group == "budget": value, code = budget_extend(store, args)
        elif args.group == "check": value, code = bind_check(store, args) if args.action == "bind" else run_check(store, args)
        elif args.group == "verify": value, code = verification_seal(store, args)
        elif args.group == "review":
            if args.action == "record": value, code = code_review(store, args)
            else: value, code = review_decide(store, args)
        else: raise WorkflowError("Unsupported command.")
        print(json.dumps(value, indent=2, sort_keys=True))
        return code
    except (WorkflowError, OSError, ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
