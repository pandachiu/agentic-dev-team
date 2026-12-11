#!/usr/bin/env python3
"""Bounded, advisory Codex lifecycle observations for active Agentic Dev Team runs.

The local event handler never grants approvals, authenticates host agents, or
asserts that a declared hook has been installed or trusted by Codex.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

from adt_runtime import Repo, Store, WorkflowError, gate_reasons, now, snapshot

MAX_INPUT = 2 * 1024 * 1024
MAX_AUDIT = 2 * 1024 * 1024
MAX_ROW = 1200
MAX_STATUS_PAGE = 500
EVENTS = frozenset({"PostToolUse", "PostCompact", "Stop", "SubagentStop", "SubagentStart", "SessionEnd", "PreCompact"})
SAFE_ID = re.compile(r"[^A-Za-z0-9_./:-]")
PLUGIN_ROOT = Path(__file__).resolve().parents[3]


def bounded_id(value, max_size=120):
    return SAFE_ID.sub("_", value[:max_size]) if isinstance(value, str) else ""


def _safe_fd(path: Path, flags: int, mode: int = 0o600) -> int:
    """Refuse links, foreign-owned files and unexpected file types."""
    if path.is_symlink():
        raise WorkflowError("Unsafe lifecycle file: symbolic link: " + path.name)
    fd = os.open(path, flags | getattr(os, "O_NOFOLLOW", 0), mode)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
        os.close(fd)
        raise WorkflowError("Unsafe lifecycle file type/owner/link count: " + path.name)
    os.fchmod(fd, 0o600)
    return fd


def _safe_bytes(path: Path) -> bytes:
    fd = _safe_fd(path, os.O_RDONLY)
    try:
        info = os.fstat(fd)
        if info.st_size > MAX_AUDIT + MAX_ROW:
            raise WorkflowError("Lifecycle audit segment exceeds safety limit: " + path.name)
        return os.read(fd, info.st_size + 1)
    finally:
        os.close(fd)


def _atomic_meta(target: Path, data: dict) -> None:
    """Atomic metadata update with private permissions; never follow existing links."""
    if target.exists() or target.is_symlink():
        _safe_bytes(target)
    fd, tmp = tempfile.mkstemp(prefix=".adt-life-meta-", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(data, out, sort_keys=True, separators=(",", ":"))
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _segments(base: Path) -> list[Path]:
    return [base / "lifecycle.1.jsonl", base / "lifecycle.jsonl"]


def _rows(path: Path) -> list[dict]:
    if not path.exists() and not path.is_symlink():
        return []
    content = _safe_bytes(path)
    try:
        rows = [json.loads(line) for line in content.splitlines()]
    except (ValueError, UnicodeDecodeError) as exc:
        raise WorkflowError("Lifecycle audit has invalid JSON records: " + path.name) from exc
    if not all(isinstance(row, dict) for row in rows):
        raise WorkflowError("Lifecycle audit contains a non-object record.")
    return rows


def _metadata(base: Path) -> dict:
    path = base / "lifecycle.meta.json"
    if path.exists() or path.is_symlink():
        try:
            data = json.loads(_safe_bytes(path))
            if data.get("schema") != "adt.lifecycle-retention.v2":
                raise WorkflowError("Unknown lifecycle retention metadata schema.")
            for key in ("total_events", "discarded_events", "rotations"):
                if not isinstance(data.get(key), int) or data[key] < 0:
                    raise WorkflowError("Invalid lifecycle retention counter: " + key)
            return data
        except (ValueError, TypeError) as exc:
            raise WorkflowError("Invalid lifecycle metadata.") from exc
    existing = sum(len(_rows(path)) for path in _segments(base))
    return {"schema": "adt.lifecycle-retention.v2", "total_events": existing,
            "discarded_events": 0, "rotations": 0,
            "legacy_history_unknown": bool(existing)}


def append_audit(store, row):
    """Bounded two-segment log with explicit retention counters, including rollovers.

    An observational hook must never silently discard an event. The caller
    emits a visible advisory if persistence fails. Rows never contain prompts.
    """
    store.ensure()
    base = store.base
    data = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    if len(data) > MAX_ROW or len(data) > MAX_AUDIT:
        return {"stored": False, "reason": "lifecycle record exceeds bounded audit capacity"}
    lock_fd = _safe_fd(base / "lifecycle.lock", os.O_RDWR | os.O_CREAT)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        meta = _metadata(base)
        current = base / "lifecycle.jsonl"
        archive = base / "lifecycle.1.jsonl"
        current_fd = _safe_fd(current, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
        try:
            size = os.fstat(current_fd).st_size
        finally:
            os.close(current_fd)
        rotated = False
        if size + len(data) > MAX_AUDIT:
            previous = _rows(archive)
            if previous:
                meta["discarded_events"] += len(previous)
            if archive.is_symlink():
                raise WorkflowError("Unsafe lifecycle archived audit path.")
            if archive.exists():
                _safe_bytes(archive)
            # Preserve the recent full segment, evicting only the older one.
            os.replace(current, archive)
            meta["rotations"] += 1
            rotated = True
        fd = _safe_fd(current, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
        try:
            if os.write(fd, data) != len(data):
                raise OSError("Partial lifecycle audit write")
            os.fsync(fd)
        finally:
            os.close(fd)
        meta["total_events"] += 1
        _atomic_meta(base / "lifecycle.meta.json", meta)
        return {"stored": True, "rotated": rotated, "retention": meta}
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def context_message(state, current, prefix):
    tasks = state.get("tasks", {})
    pending = sorted(name for name, task in tasks.items() if task.get("status") != "complete")
    checks = state.get("policies", {}).get("required_checks", [])
    reviews = state.get("policies", {}).get("required_review_roles", [])
    changed = current and current["sha256"] != state["baseline"]["sha256"]
    return (f"ADT {prefix}: active run {state['run_id']}; required checks {', '.join(checks) or 'none'}; "
            f"required reviewers {', '.join(reviews) or 'none'}; "
            f"pending tasks {', '.join(pending[:8]) or 'none'}; "
            f"source changed since run start: {bool(changed)}. "
            "Existing check/review receipts must be validated against the current snapshot before claiming readiness.")[:1450]


def active(store):
    if not (store.base / "active.json").is_file():
        return None
    state = store.load()
    return state if state.get("status") == "active" else None


def evaluate(payload):
    """Accept hook-shaped payloads without treating them as authenticated host events."""
    event = payload.get("hook_event_name")
    if event not in EVENTS:
        return {}
    try:
        repo = Repo(payload.get("cwd") or str(Path.cwd()))
        store = Store(repo)
        state = active(store)
        if state is None:
            return {}
        row = {"schema": "adt.lifecycle.v1", "at": now(), "event": event,
               "run_id": state["run_id"], "session_id": bounded_id(payload.get("session_id")),
               "turn_id": bounded_id(payload.get("turn_id"))}
        output = {}
        if event == "PostToolUse":
            tool = payload.get("tool_name")
            row["tool"] = bounded_id(tool)
            row["tool_use_id"] = bounded_id(payload.get("tool_use_id"))
            if tool in {"Bash", "apply_patch"} and (state["checks"] or state["reviews"]):
                current = snapshot(repo)
                old = {c.get("snapshot") for c in state["checks"].values() if c.get("status") == "passed"}
                old |= {r.get("snapshot") for r in state["reviews"].values()}
                row["stale_evidence"] = bool(old and any(current["sha256"] != previous for previous in old))
                if row["stale_evidence"]:
                    output = {"hookSpecificOutput": {"hookEventName": "PostToolUse",
                              "additionalContext": "ADT: source/index/HEAD changed since recorded verification. Existing receipts may be stale; rerun checks and independent reviews on the final snapshot. This hook has not executed or approved checks."}}
        elif event in {"SubagentStart", "SubagentStop"}:
            row["agent_id"] = bounded_id(payload.get("agent_id"), 200)
            row["agent_type"] = bounded_id(payload.get("agent_type"), 120)
            if event == "SubagentStop":
                output = {"systemMessage": "ADT observed a subagent stop. Inspect its actual report and ID; record a review separately with the current snapshot. Observation alone does not satisfy independent review."}
        elif event in {"PostCompact", "PreCompact"}:
            output = {"systemMessage": context_message(state, snapshot(repo), "context restoration" if event == "PostCompact" else "pre-compaction checkpoint")}
        elif event == "Stop":
            reasons = gate_reasons(state, repo, "publish")
            row["gate_unmet_count"] = len(reasons)
            if reasons:
                summary = "; ".join(reasons[:3])
                output = {"systemMessage": ("ADT workflow has unmet evidence: " + summary + ". Do not claim readiness without a fresh explicit gate check. This hook is advisory and has not resumed the turn.")[:1600]}
        elif event == "SessionEnd":
            row["note"] = "session-ended-not-run-completed"
        try:
            audit = append_audit(store, row)
            if not audit["stored"]:
                warning = "ADT lifecycle event not recorded: " + audit["reason"] + ". Gate checks remain authoritative."
                output["systemMessage"] = (output.get("systemMessage", "") + " " + warning).strip()[:1700]
        except (OSError, ValueError, TypeError, WorkflowError) as exc:
            warning = "ADT lifecycle event not recorded: " + str(exc)[:200] + ". Gate checks remain authoritative."
            output["systemMessage"] = (output.get("systemMessage", "") + " " + warning).strip()[:1700]
        return output
    except (OSError, ValueError, TypeError, KeyError, WorkflowError) as exc:
        return {"systemMessage": "ADT lifecycle diagnostic unavailable: " + str(exc)[:220]}


def _events(base: Path) -> list[dict]:
    events = []
    for file in _segments(base):
        events.extend(_rows(file))
    return events


def status(repo_path, limit=100, offset=0):
    if not 1 <= limit <= MAX_STATUS_PAGE or offset < 0:
        raise WorkflowError("Status page requires --limit 1..500 and --offset >= 0.")
    repo = Repo(repo_path)
    store = Store(repo)
    state = active(store)
    if not state:
        return {"status": "no_active_run", "hooks_trusted": "not_determined",
                "host_activation": "unverified"}
    reasons = gate_reasons(state, repo, "publish")
    all_records = _events(store.base)
    entries = [e for e in all_records if e.get("run_id") == state["run_id"]]
    meta = _metadata(store.base)
    retained_count = len(entries)
    page = entries[offset:offset + limit]
    history_dropped = meta["discarded_events"] > 0 or meta["legacy_history_unknown"]
    return {"status": "active", "run_id": state["run_id"], "head": repo.head(),
            "gate": "PASS" if not reasons else "UNMET", "gate_reasons": reasons[:20],
            "required_checks": state["policies"]["required_checks"],
            "required_reviews": state["policies"]["required_review_roles"],
            "recorded_review_roles": sorted(state["reviews"]),
            "observed_subagent_ids": sorted({e.get("agent_id") for e in entries if e.get("event") == "SubagentStop" and e.get("agent_id")}),
            "observed_agent_starts": sorted({e.get("agent_id") for e in entries if e.get("event") == "SubagentStart" and e.get("agent_id")}),
            "events_observed": retained_count, "total_retained_events_all_runs": len(all_records),
            "page": {"offset": offset, "limit": limit, "returned": len(page),
                     "next_offset": (offset + len(page)) if offset + len(page) < retained_count else None,
                     "events": page},
            "recent_events": entries[-8:],
            "audit_retention": {"total_events_all_runs": meta["total_events"],
                                "discarded_events_all_runs": meta["discarded_events"],
                                "rotations": meta["rotations"],
                                "legacy_history_unknown": meta["legacy_history_unknown"],
                                "agent_ids_scope": "all retained events, not just the most recent page",
                                "full_history_known": not history_dropped},
            "hooks_trusted": "not_determined", "host_activation": "unverified; hook-shaped events may be synthetic",
            "note": "Events are not authenticated; no event establishes a passing check or independent reviewer."}


def doctor(repo_path):
    """Inspect declared hook wiring and local observations without asserting host trust."""
    manifest_path = PLUGIN_ROOT / "hooks" / "hooks.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise WorkflowError("Root plugin hook manifest is unavailable or unsafe.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    declarations = {}
    for event, groups in manifest.get("hooks", {}).items():
        commands = [hook.get("command", "") for group in groups for hook in group.get("hooks", [])]
        declarations[event] = {"declared": bool(commands), "commands_use_no_bytecode": bool(commands) and all("python3 -B " in cmd for cmd in commands),
                               "commands": len(commands)}
    repo = Repo(repo_path)
    store = Store(repo)
    events = _events(store.base)
    counts = {}
    for event in events:
        name = event.get("event")
        counts[name] = counts.get(name, 0) + 1
    return {"version": "0.6.1", "manifest_path": str(manifest_path),
            "declared_events": declarations,
            "observed_hook_shaped_payloads": counts,
            "registered_in_plugin_manifest": True,
            "local_commands_bytecode_safe": all(row["commands_use_no_bytecode"] for row in declarations.values()),
            "host_loaded": "unverified", "host_trusted": "unverified",
            "native_invocation_authenticated": False,
            "activation": "host_unverified_even_if_hook_shaped_payloads_exist" if counts else "no_host_events_observed",
            "next": "Inspect Codex /hooks and trust in the actual desktop/CLI session, then trigger a real tool in an active run and compare counts. Synthetic JSON calls are not host evidence. No global configuration is changed."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    cmd = parser.add_subparsers(dest="action", required=True)
    cmd.add_parser("hook", help="Read one hook-shaped event from stdin; not host-authenticated.")
    view = cmd.add_parser("status", help="Read paginated retained audit, including agent-ID history and retention warnings.")
    view.add_argument("--limit", type=int, default=100)
    view.add_argument("--offset", type=int, default=0)
    cmd.add_parser("doctor", help="Inspect plugin hook declarations and observed events without assuming host trust.")
    args = parser.parse_args(argv)
    if args.action in ("status", "doctor"):
        try:
            result = status(args.repo, args.limit, args.offset) if args.action == "status" else doctor(args.repo)
        except (WorkflowError, OSError, ValueError, TypeError) as exc:
            print(json.dumps({"status": "incomplete", "reason": str(exc)}))
            return 2
    else:
        data = sys.stdin.read(MAX_INPUT + 1)
        if len(data) > MAX_INPUT:
            print(json.dumps({"systemMessage": "ADT lifecycle payload too large; diagnostic skipped."}))
            return 0
        try:
            payload = json.loads(data)
            if not isinstance(payload, dict):
                raise ValueError("Hook event must be a JSON object.")
        except ValueError:
            print(json.dumps({"systemMessage": "ADT lifecycle payload invalid; diagnostic skipped."}))
            return 0
        if not payload.get("cwd"):
            payload["cwd"] = str(Path(args.repo).resolve())
        result = evaluate(payload)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
