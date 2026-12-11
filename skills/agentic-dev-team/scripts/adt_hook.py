#!/usr/bin/env python3
"""Native Codex hook adapter for active ADT workflow runs.

Matches canonical Bash/apply_patch payloads. This is a cooperative guardrail,
not a shell parser, sandbox, permission grant, or universal security boundary.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import sys

from adt_runtime import Repo, Store, WorkflowError, _path_matches, gate_reasons


def retained_guards(payload, repo):
    from adt_hook_bridge import evaluate as evaluate_retained
    result = evaluate_retained(payload, repo)
    if not result["allowed"]:
        return denial("Retained ADT guard: " + result["reason"])
    notes = result.get("notes", [])
    if notes:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "\n".join(notes)[:8000]}}
    return {}


def denial(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}


def patch_paths(patch):
    return re.findall(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)\r?$", patch, flags=re.MULTILINE)


def shell_segments(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|\n><")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    segment = []
    for token in lexer:
        if token and all(c in ";&|\n" for c in token):
            if segment:
                yield segment
                segment = []
        else:
            segment.append(token)
    if segment:
        yield segment


def invocation(tokens):
    tokens = list(tokens)
    while tokens and (tokens[0] in {"command", "exec", "env"} or re.match(r"^[A-Za-z_][A-Za-z_0-9]*=", tokens[0])):
        tokens.pop(0)
    if not tokens:
        return "", []
    return Path(tokens[0]).name, tokens[1:]


def git_args(args):
    args = list(args)
    while args and args[0].startswith("-"):
        if args[0] in {"-C", "-c", "--git-dir", "--work-tree"}:
            args = args[2:]
        else:
            args = args[1:]
    return args


def publication_action(tokens):
    tool, args = invocation(tokens)
    if tool == "git":
        args = git_args(args)
        if args and args[0] == "commit":
            return "commit"
        if args and args[0] == "push":
            return "publish"
    if tool == "gh" and len(args) >= 2 and tuple(args[:2]) in {("pr", "create"), ("pr", "merge"), ("release", "create")}:
        return "publish"
    if tool in {"npm", "pnpm", "cargo"} and args and args[0] == "publish":
        return "publish"
    if tool == "twine" and args and args[0] == "upload":
        return "publish"
    if tool == "yarn" and (args[:1] == ["publish"] or args[:2] == ["npm", "publish"]):
        return "publish"
    return None


def destructive_reason(tokens):
    tool, args = invocation(tokens)
    if tool == "rm" and any(a == "--recursive" or re.fullmatch(r"-[A-Za-z]*[rR][A-Za-z]*", a) for a in args):
        return "recursive file removal"
    if tool == "git":
        args = git_args(args)
        if args[:1] == ["push"] and any(a.startswith("--force") or a == "-f" for a in args[1:]):
            return "forced Git push"
        if args[:1] == ["reset"] and "--hard" in args:
            return "hard Git reset"
        if args[:1] == ["clean"] and any(a == "--force" or re.fullmatch(r"-[A-Za-z]*f[A-Za-z]*", a) for a in args[1:]):
            return "forced Git clean"
        if args[:1] == ["branch"] and "-D" in args:
            return "forced branch deletion"
    if tool in {"killall", "pkill"} or (tool == "kill" and "-9" in args):
        return "process termination"
    if tool == "chmod" and any(a in {"777", "0777"} for a in args):
        return "world-writable permissions"
    if re.search(r"\b(?:drop\s+(?:table|database)|truncate(?:\s+table)?)\b", " ".join(tokens), re.IGNORECASE):
        return "destructive database statement"
    return None


def shell_write_paths(tokens):
    """Recognised direct writes only; nested scripts/interpreters are not parsed."""
    tool, args = invocation(tokens)
    paths = []
    for index, token in enumerate(tokens[:-1]):
        if token in {">", ">>", ">|"} and tokens[index + 1] not in {"&", "1", "2"}:
            paths.append(tokens[index + 1])
    positional = [a for a in args if not a.startswith("-")]
    if tool in {"rm", "mv", "touch", "mkdir", "rmdir", "tee"}:
        paths.extend(positional)
    elif tool in {"cp", "install"} and positional:
        target = None
        for index, token in enumerate(args):
            if token in {"-t", "--target-directory"} and index + 1 < len(args):
                target = args[index + 1]
            elif token.startswith("--target-directory="):
                target = token.split("=", 1)[1]
        paths.append(target or positional[-1])
    elif tool == "sed" and any(a == "--in-place" or a.startswith("-i") for a in args) and positional:
        paths.extend(positional[1:] if len(positional) > 1 else positional)
    return paths


def out_of_scope(paths, cwd, repo, patterns):
    violations = []
    for value in paths:
        path = Path(value)
        if not path.is_absolute():
            path = Path(cwd) / path
        lexical = Path(os.path.abspath(path))
        resolved = path.resolve()
        if not lexical.is_relative_to(repo.root) or not resolved.is_relative_to(repo.root):
            violations.append(value)
            continue
        if not _path_matches(lexical.relative_to(repo.root).as_posix(), patterns) or not _path_matches(resolved.relative_to(repo.root).as_posix(), patterns):
            violations.append(value)
    return violations


def evaluate(payload):
    cwd = payload.get("cwd") or str(Path.cwd())
    try:
        repo = Repo(cwd)
    except (OSError, WorkflowError):
        return {}
    store = Store(repo)
    if not (store.base / "active.json").exists():
        return {}
    event = payload.get("hook_event_name", "PreToolUse")
    try:
        state = store.load()
        if state["status"] != "active":
            return {}
        if event == "SessionStart":
            tasks = {k: v["status"] for k, v in state["tasks"].items()}
            context = {"run_id": state["run_id"], "goal": state["goal"], "tasks": tasks, "state_directory": str(store.base)}
            return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "Active ADT workflow: " + json.dumps(context) + ". Read its current state before continuing; do not assume old checks are current."}}
        if event != "PreToolUse":
            return {}
        tool = payload.get("tool_name")
        tool_input = payload.get("tool_input")
        if tool not in {"Bash", "apply_patch"}:
            return {}
        if not isinstance(tool_input, dict) or not isinstance(tool_input.get("command"), str):
            return denial("Active ADT run received malformed canonical tool input; expected tool_input.command.")
        command = tool_input["command"]
        freeze = state["policies"].get("freeze")
        if tool == "apply_patch":
            if freeze:
                paths = patch_paths(command)
                if not paths:
                    return denial("Cannot identify every patch path while freeze is active.")
                violations = out_of_scope(paths, cwd, repo, freeze["patterns"])
                if violations:
                    return denial("Active freeze blocks patch paths: " + repr(violations))
            return retained_guards(payload, repo)
        segments = list(shell_segments(command))
        for segment in segments:
            if state["policies"]["careful"]:
                reason = destructive_reason(segment)
                if reason:
                    return denial("Careful mode blocks " + reason + ". Preserve the mode unless the user explicitly requests a change.")
            if freeze:
                violations = out_of_scope(shell_write_paths(segment), cwd, repo, freeze["patterns"])
                if violations:
                    return denial("Active freeze blocks recognised shell write paths: " + repr(violations))
            # Direct gh PR creation can skip target/base-head verification.
            # Within an active ADT run, require the fail-closed coordinator.
            tool_name, tool_args = invocation(segment)
            if tool_name == "gh" and tool_args[:2] == ["pr", "create"]:
                return denial("ADT PR creation must use adt_pr.py create after PASS; direct gh pr create bypasses remote-head and target verification.")
            action = publication_action(segment)
            if action and action in state["policies"]["gate_actions"]:
                reasons = gate_reasons(state, repo, action)
                if reasons:
                    return denial("ADT " + action + " gate: " + " ".join(reasons))
        return retained_guards(payload, repo)
    except (WorkflowError, OSError, ValueError, KeyError, TypeError) as exc:
        if event == "PreToolUse":
            return denial("Active ADT gate could not validate state: " + str(exc))
        return {"systemMessage": "ADT state could not be loaded: " + str(exc)}


def main():
    # Optional event-label argument permits a single script in several hooks.
    try:
        raw = sys.stdin.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError("Hook payload exceeds 2 MiB.")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("Hook payload must be an object.")
    except (ValueError, TypeError) as exc:
        payload = {"cwd": str(Path.cwd()), "tool_name": "Bash", "tool_input": {}, "hook_event_name": "PreToolUse"}
        result = evaluate(payload)
        if not result:
            print("{}")
            return 0
        result = denial("Invalid ADT hook payload: " + str(exc))
    else:
        result = evaluate(payload)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
