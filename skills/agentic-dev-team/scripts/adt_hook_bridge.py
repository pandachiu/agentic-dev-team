#!/usr/bin/env python3
"""Run the selected retained guards against native Codex tool input.

Patch decoding is deliberately exact and conservative: UTF-8/LF native patches,
exact context, no fuzzy replacement. This adapter never applies the patch.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

PACK = Path(__file__).resolve().parent.parent
COMPONENT = PACK / "assets/plugins/dev-team"
HOOKS = COMPONENT / "hooks"
FILE_GUARDS = (
    "pre_tool_guard", "contract_version_guard", "refactor_test_freeze_guard",
    "boundary_events_write_guard", "feature_record_guard",
)
SHELL_GUARDS = (
    "destructive_guard", "refactor_test_bash_guard", "internal_double_gate",
    "pre_commit_knowledge_index", "verify_guard", "bash_retry_guard",
    "stryker_xunit_shim_guard", "mutation_testing_smoke_gate",
    "scan_bash_command_for_banned_scripts", "boundary_events_write_guard",
)
MARKER = "verify_guard_edit_marker"
ALL_GUARDS = tuple(dict.fromkeys(FILE_GUARDS + SHELL_GUARDS + (MARKER,)))
MAX_PATCH_BYTES = 2 * 1024 * 1024
MAX_FILES = 100


class BridgeError(Exception):
    pass


def target_path(value, cwd, repo):
    if not value or "\x00" in value:
        raise BridgeError("Patch path is empty or invalid.")
    path = Path(value)
    if not path.is_absolute():
        path = Path(cwd) / path
    lexical = Path(os.path.abspath(path))
    if not lexical.is_relative_to(repo) or not path.resolve().is_relative_to(repo):
        raise BridgeError(f"Patch path is outside the active repository: {value!r}")
    return lexical


def read_source(path):
    if path.is_symlink():
        raise BridgeError(f"Exact guard content cannot be derived for a symlink edit: {path}")
    if not path.is_file() or path.stat().st_size > MAX_PATCH_BYTES:
        raise BridgeError(f"Patch source is missing, non-regular or exceeds 2 MiB: {path}")
    text = path.read_bytes().decode("utf-8")
    if "\r" in text or (text and not text.endswith("\n")):
        raise BridgeError(f"Exact retained-guard decoding requires LF text with a final newline: {path}")
    return text


def find_sequence(lines, sequence, start, eof):
    if not sequence:
        if eof or not lines:
            return len(lines)
        raise BridgeError("A context-free insertion cannot be reconstructed exactly; include unchanged context.")
    candidates = [len(lines) - len(sequence)] if eof else range(start, len(lines) - len(sequence) + 1)
    for index in candidates:
        if index >= start and lines[index:index + len(sequence)] == sequence:
            return index
    raise BridgeError("Patch context does not exactly match current source; fuzzy content is not passed to guards.")


def update_text(before, body):
    source = before[:-1].split("\n") if before else []
    cursor = 0
    position = 0
    had_hunk = False
    while position < len(body):
        line = body[position]
        anchor = ""
        if line.startswith("@@"):
            if line != "@@" and not line.startswith("@@ "):
                raise BridgeError("Unsupported hunk header.")
            anchor = line[3:] if line.startswith("@@ ") else ""
            if re.match(r"[-+]\d", anchor):
                raise BridgeError("Use native apply_patch context headers, not unified-diff line-number headers.")
            position += 1
        elif had_hunk:
            raise BridgeError("Expected a native hunk header.")
        if anchor:
            try:
                cursor = source.index(anchor, cursor) + 1
            except ValueError as exc:
                raise BridgeError("Hunk anchor is absent from current source.") from exc
        old, new, eof = [], [], False
        while position < len(body) and not body[position].startswith("@@"):
            line = body[position]
            position += 1
            if line == "*** End of File":
                eof = True
                if position != len(body):
                    raise BridgeError("End-of-file marker must be last in the file update.")
                break
            if not line or line[0] not in " +-":
                raise BridgeError("Unsupported or unprefixed patch line; every context line needs its leading space.")
            if line[0] in " -":
                old.append(line[1:])
            if line[0] in " +":
                new.append(line[1:])
        if not old and not new:
            raise BridgeError("Empty patch hunk.")
        if anchor and not old:
            index = cursor
        else:
            index = find_sequence(source, old, cursor, eof)
        source[index:index + len(old)] = new
        cursor = index + len(new)
        had_hunk = True
    if not had_hunk:
        raise BridgeError("Update contains no hunks.")
    if not source:
        raise BridgeError("Use Delete File for an emptying update; exact empty-file newline semantics are not assumed.")
    return "\n".join(source) + "\n"


def proposed_writes(patch, cwd, repo):
    if len(patch.encode("utf-8")) > MAX_PATCH_BYTES or "\r" in patch:
        raise BridgeError("Native guard patch decoding accepts at most 2 MiB of LF patch text.")
    lines = patch.split("\n")
    if lines[-1] == "":
        lines.pop()
    if len(lines) < 2 or lines[0] != "*** Begin Patch" or lines[-1] != "*** End Patch":
        raise BridgeError("Expected a complete native apply_patch envelope.")
    writes, used = [], set()
    index = 1
    while index < len(lines) - 1:
        header = re.fullmatch(r"\*\*\* (Add File|Update File|Delete File): (.+)", lines[index])
        if not header:
            raise BridgeError("Unrecognised file header in native patch.")
        operation, raw_path = header.groups()
        path = target_path(raw_path, cwd, repo)
        if str(path) in used:
            raise BridgeError("Repeated or conflicting paths in one patch are not reconstructed speculatively.")
        used.add(str(path))
        index += 1
        destination = None
        if operation == "Update File" and lines[index].startswith("*** Move to: "):
            destination = target_path(lines[index][13:], cwd, repo)
            if destination != path:
                if str(destination) in used or destination.exists():
                    raise BridgeError("Move destination is repeated or already exists.")
                used.add(str(destination))
        if destination is not None:
            index += 1
        body = []
        while index < len(lines) - 1 and not re.match(r"\*\*\* (?:Add File|Update File|Delete File): ", lines[index]):
            body.append(lines[index])
            index += 1
        if operation == "Add File":
            if any(not line.startswith("+") for line in body):
                raise BridgeError("Added file contains a line without the '+' prefix.")
            content = "\n".join(line[1:] for line in body) + ("\n" if body else "")
        elif operation == "Delete File":
            if body:
                raise BridgeError("Delete File must not contain hunk content.")
            if not path.is_file():
                raise BridgeError("Delete source is missing or non-regular.")
            content = ""
        else:
            content = update_text(read_source(path), body)
        if destination is not None and destination != path:
            writes.append({"path": str(path), "content": "", "operation": "delete-for-move"})
            writes.append({"path": str(destination), "content": content, "operation": "move"})
        else:
            writes.append({"path": str(path), "content": content, "operation": operation})
        if len(writes) > MAX_FILES:
            raise BridgeError("Split patches larger than 100 proposed file writes before guarded execution.")
    if not writes:
        raise BridgeError("Patch contains no file writes.")
    return writes


def worker(request):
    # Retained modules import sibling guards as well as their shared lib package.
    sys.path.insert(0, str(HOOKS))
    payload = request["payload"]
    repo = Path(request["repo"]).resolve()
    cwd = payload.get("cwd") or str(repo)
    tool = payload.get("tool_name")
    selected = request.get("guard")
    if selected and selected not in ALL_GUARDS:
        raise BridgeError("Unknown retained guard.")
    command = payload.get("tool_input", {}).get("command")
    if not isinstance(command, str):
        raise BridgeError("Canonical tool_input.command string is required.")
    if tool == "apply_patch":
        writes = proposed_writes(command, cwd, repo)
        jobs = []
        for write in writes:
            adapted = {**payload, "tool_name": "Write", "tool_input": {"file_path": write["path"], "path": write["path"], "content": write["content"], "adt_operation": write["operation"]}}
            for name in FILE_GUARDS:
                if not selected or selected == name:
                    jobs.append((name, adapted))
        # Mark an attempted edit only after the entire patch passed its guards.
        if not selected or selected == MARKER:
            jobs.append((MARKER, {**payload, "tool_name": "Write"}))
    elif tool == "Bash":
        writes = []
        jobs = [(name, payload) for name in SHELL_GUARDS if not selected or selected == name]
    else:
        return {"allowed": True, "guards_checked": [], "notes": ["No retained guard route for this tool."]}
    if selected and not jobs:
        raise BridgeError("Selected guard has no route for the supplied tool.")
    modules, checked, notes = {}, [], []
    for name, adapted in jobs:
        path = HOOKS / (name + ".py")
        if not path.is_file():
            raise BridgeError(f"Required retained guard is absent: {path}")
        output, errors = io.BytesIO(), io.BytesIO()
        out = io.TextIOWrapper(output, encoding="utf-8", write_through=True)
        err = io.TextIOWrapper(errors, encoding="utf-8", write_through=True)
        source = io.TextIOWrapper(io.BytesIO(json.dumps(adapted).encode()), encoding="utf-8")
        previous = sys.stdin
        sys.stdin = source
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                if name not in modules:
                    spec = importlib.util.spec_from_file_location("adt_guard_" + name, path)
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[spec.name] = module
                    spec.loader.exec_module(module)
                    modules[name] = module
                module = modules[name]
                # Call the entry function, avoiding blanket __main__ exception-to-pass wrappers.
                status = module.main()
        finally:
            sys.stdin = previous
            source.close()
        status = 0 if status is None else status
        message = (output.getvalue() + b"\n" + errors.getvalue()).decode(errors="replace").strip()
        checked.append(name)
        if status != 0:
            return {"allowed": False, "guard": name, "reason": (message or f"Guard exited {status}.")[:8000], "guards_checked": checked}
        if message:
            # Known helper errors must not disappear inside a legacy fail-open notice.
            if re.search(r"(?:check skipped: (?!DEV_TEAM_FEATURE_RECORD_GUARD=off)|Traceback|ImportError|ModuleNotFoundError|failed to (?:read|load|run)|internal error|fail.open)", message, re.IGNORECASE):
                return {"allowed": False, "guard": name, "reason": "Guard could not establish its precondition: " + message[:7000], "guards_checked": checked}
            notes.append(name + ": " + message[:1000])
    return {"allowed": True, "guards_checked": checked, "files_checked": len(writes), "notes": notes}


def evaluate(payload, repo, guard=None, timeout=25):
    git_dir = Path(repo.git_dir)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", ADT_PACK_ROOT=str(PACK), ADT_COMPONENT_ROOT=str(COMPONENT), ADT_PROJECT_ROOT=str(repo.root), ADT_METRICS_DIR=str(git_dir / "agentic-dev-team/metrics"), ADT_HOOK_STRICT="1", PATH=str(PACK / "scripts") + os.pathsep + os.environ.get("PATH", ""))
    request = {"payload": payload, "repo": str(repo.root), "guard": guard}
    process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--worker"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=repo.root, env=env, start_new_session=(os.name == "posix"))
    try:
        stdout, stderr = process.communicate(json.dumps(request).encode(), timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
        process.communicate(timeout=5)
        return {"allowed": False, "reason": "Retained guard evaluation timed out; no guard pass is claimed."}
    if process.returncode:
        return {"allowed": False, "reason": "Retained guard failed: " + stderr.decode(errors="replace")[-6000:]}
    try:
        result = json.loads(stdout)
        if not isinstance(result, dict) or not isinstance(result.get("allowed"), bool):
            raise ValueError("Missing allowed decision")
        return result
    except (ValueError, TypeError):
        return {"allowed": False, "reason": "Retained guard returned invalid diagnostic output."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--guard", choices=ALL_GUARDS, help="Diagnose one retained guard against native JSON stdin; does not apply a tool action.")
    args = p.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_PATCH_BYTES + 65537)
        if len(raw) > MAX_PATCH_BYTES + 65536:
            raise BridgeError("Hook input exceeds its bounded size.")
        value = json.loads(raw)
        if args.worker:
            result = worker(value)
        else:
            from adt_runtime import Repo, Store
            repo = Repo(value.get("cwd") or ".")
            store = Store(repo)
            if not args.guard and (not store.active_id() or store.load()["status"] != "active"):
                result = {"allowed": True, "mode": "inactive", "guards_checked": []}
            else:
                result = evaluate(value, repo, args.guard)
        print(json.dumps(result))
        return 0 if args.worker or result["allowed"] else 2
    except Exception as exc:
        print(json.dumps({"allowed": False, "reason": f"Retained guard evaluation failed: {type(exc).__name__}: {exc}"}))
        return 0 if args.worker else 2


if __name__ == "__main__":
    raise SystemExit(main())
