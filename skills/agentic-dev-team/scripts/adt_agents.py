#!/usr/bin/env python3
"""Opt-in native Codex role registration and evidence-oriented delegation plans.

This module never spawns a model. Real host agent IDs/results are recorded using
adt_runtime.py, and host support/trust is never inferred from files on disk.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from adt import PACK, read_catalogue, safe_child

VERSION = "0.7.0"
NATIVE_NAME = re.compile(r"^adt-(?:dev-team|security-assessment|marketplace-dev)-[a-z0-9-]+$")
PRESETS = {
    "review": ("dev-team:correctness-review", "dev-team:test-review", "dev-team:security-review"),
    "pre-pr": ("dev-team:correctness-review", "dev-team:platform-engineer"),
    "plan": ("dev-team:plan-review-strategic", "dev-team:plan-review-design", "dev-team:plan-review-acceptance"),
    "build": ("dev-team:software-engineer", "dev-team:spec-compliance-review", "dev-team:quality-reviewer"),
    "security": ("security-assessment:authorization-logic-review", "security-assessment:deep-code-reasoning", "security-assessment:recon-driven-scan"),
    "ship": ("dev-team:correctness-review", "dev-team:platform-engineer"),
}


def catalogue_roles() -> list[dict]:
    roles = read_catalogue()["roles"]
    if len({item["id"] for item in roles}) != len(roles):
        raise ValueError("Role IDs are not unique in catalogue.")
    return roles


def name_for(role: dict) -> str:
    name = "adt-" + role["id"].replace(":", "-")
    if not NATIVE_NAME.fullmatch(name):
        raise ValueError("Invalid native agent name: " + name)
    return name


def choose_roles(selectors: list[str] | None, preset: str | None) -> list[dict]:
    roles = catalogue_roles()
    index = {x["id"]: x for x in roles}
    selected = list(PRESETS.get(preset, ())) if preset and preset != "all" else []
    if preset == "all":
        selected = list(index)
    for given in selectors or []:
        matched = [r["id"] for r in roles if r["id"] == given]
        if not matched and ":" not in given:
            matched = [r["id"] for r in roles if r["id"] == "dev-team:" + given]
        if len(matched) != 1:
            raise ValueError("Role not found or ambiguous: " + given)
        selected.extend(matched)
    if not selected:
        raise ValueError("Select --preset review|pre-pr|plan|build|security|ship|all and/or --role NAME.")
    return [index[role_id] for role_id in dict.fromkeys(selected)]


def _role_content(role: dict) -> str:
    path = safe_child(PACK, role["path"])
    if not path.is_file():
        raise ValueError("Role text missing: " + role["id"])
    return path.read_text(encoding="utf-8")


def _render(role: dict) -> str:
    native = name_for(role)
    role_text = _role_content(role)
    instructions = (
        "Agentic Dev Team Codex native role: " + role["id"] + ". Pack release: " + VERSION + ".\n"
        "This file defines an agent persona; the parent Codex session controls permissions, tools, model and sandbox. "
        "Follow current user instructions, project AGENTS.md, and host permissions. "
        "Do not run Claude-specific tools or assume their event/approval model. "
        "The installed ADT pack is at " + str(PACK) + ". "
        "Resolve ADT_COMPONENT_ROOT to the installed pack's assets/plugins/<namespace> if available; "
        "if a referenced file/tool is unavailable, say so instead of inventing its results. "
        "For reviews, inspect and report only: do not edit, commit, push or publish. "
        "Provide exact scope, evidence, risks, verdict and your actual agent identity from the host. "
        "Do not claim to have been spawned independently without actual host evidence.\n\n"
        "SOURCE ROLE INSTRUCTIONS (interpret through the Codex execution contract):\n"
        + role_text
    )
    # JSON escaped strings conform to TOML basic-string escaping, including quotes and newlines.
    body = "\n".join([
        "name = " + json.dumps(native),
        "description = " + json.dumps((role.get("description") or role["id"]).strip().replace("\n", " ")[:600], ensure_ascii=False),
        "developer_instructions = " + json.dumps(instructions, ensure_ascii=False),
        "",
    ])
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return "# ADT managed native agent; source: " + role["id"] + "\n# adt-body-sha256: " + digest + "\n" + body


def _managed_body_hash(content: str) -> str | None:
    lines = content.split("\n", 2)
    if len(lines) < 3 or not lines[0].startswith("# ADT managed native agent; source: "):
        return None
    if not lines[1].startswith("# adt-body-sha256: "):
        return None
    expected = lines[1][len("# adt-body-sha256: "):].strip()
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        return None
    if hashlib.sha256(lines[2].encode("utf-8")).hexdigest() != expected:
        return None
    return expected


def _destination(args) -> Path:
    if args.destination:
        return Path(args.destination).expanduser().absolute()
    if args.scope == "personal":
        return (Path.home() / ".codex/agents").absolute()
    if not args.repo:
        raise ValueError("Project-scoped installation requires --repo (or explicit --destination).")
    directory = Path(args.repo).expanduser().resolve()
    if not directory.is_dir():
        raise ValueError("Project repository does not exist.")
    result = subprocess.run(["git", "-C", str(directory), "rev-parse", "--show-toplevel"], text=True, capture_output=True, check=False)
    if result.returncode or Path(result.stdout.strip()).resolve() != directory:
        raise ValueError("Project registration requires the Git worktree root.")
    return directory / ".codex/agents"


def _read_target(path: Path) -> str | None:
    if path.is_symlink():
        raise ValueError("Refusing to touch symlinked agent file: " + str(path))
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError("Agent path is not a regular file: " + str(path))
    return path.read_text(encoding="utf-8")


def _check_directory(directory: Path) -> None:
    # Reject symlinked ancestors in the configured installation path.
    cur = directory
    while not cur.exists():
        cur = cur.parent
    if cur.is_symlink() or not cur.is_dir():
        raise ValueError("Agent directory or ancestor is a symlink/non-directory.")
    for ancestor in [directory, *directory.parents]:
        if ancestor.exists() and ancestor.is_symlink():
            raise ValueError("Symlinked agent directory path is not supported: " + str(ancestor))


def register(args) -> int:
    dest = _destination(args)
    _check_directory(dest)
    chosen = choose_roles(args.role, args.preset)
    actions: list[tuple[Path, str, str]] = []
    for role in chosen:
        filename = name_for(role) + ".toml"
        path = dest / filename
        candidate = _render(role)
        original = _read_target(path)
        if original is None:
            status = "install"
        elif original == candidate:
            status = "current"
        elif args.upgrade_managed and _managed_body_hash(original) is not None:
            # Must be generated for the exact same source role, not another managed file.
            if not original.splitlines()[0].endswith("source: " + role["id"]):
                raise ValueError("Managed agent belongs to a different source role: " + str(path))
            status = "upgrade"
        elif _managed_body_hash(original) is not None:
            raise ValueError("Outdated intact ADT role needs explicit --upgrade-managed; no files written: " + str(path))
        else:
            raise ValueError("Existing role differs or has user edits; no files written: " + str(path))
        actions.append((path, status, candidate))
    if args.apply:
        dest.mkdir(parents=True, exist_ok=True)
        for path, status, candidate in actions:
            if status == "current":
                continue
            # Write each changed TOML atomically. Collision preflight above is all-or-nothing.
            fd, temp = tempfile.mkstemp(prefix=".adt-role-", suffix=".tmp", dir=dest)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as out:
                    out.write(candidate)
                os.chmod(temp, 0o600)
                os.replace(temp, path)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
    _output({"status": "applied" if args.apply else "preview", "directory": str(dest), "count": len(actions),
             "agents": [{"role": role["id"], "agent_name": name_for(role), "action": result[1]}
                        for role, result in zip(chosen, actions)],
             "host_registration": "unverified; restart local Codex/desktop if files were installed and inspect actual agent threads"})
    return 0


def verify(args) -> int:
    dest = _destination(args)
    chosen = choose_roles(args.role, args.preset)
    results = []
    for role in chosen:
        path = dest / (name_for(role) + ".toml")
        expected = _render(role)
        try:
            current = _read_target(path)
            if current is None:
                status = "missing"
            elif current == expected:
                status = "current"
            elif _managed_body_hash(current):
                status = "outdated_managed"
            else:
                status = "modified_or_unmanaged"
            if current is not None and status != "current":
                # Exact managed output is already validated at build/test time;
                # Python 3.10 lacks stdlib tomllib, so don't require it here.
                try:
                    import tomllib
                except ImportError:
                    pass
                else:
                    try:
                        data = tomllib.loads(current)
                        if any(not data.get(key) for key in ("name", "description", "developer_instructions")):
                            status = "invalid_toml"
                    except (tomllib.TOMLDecodeError, ValueError):
                        status = "invalid_toml"
        except (OSError, ValueError):
            status = "invalid_path"
        results.append({"role": role["id"], "agent_name": name_for(role), "status": status})
    good = all(x["status"] == "current" for x in results)
    _output({"status": "files_current" if good else "incomplete", "directory": str(dest), "roles": results,
             "managed_upgrade_available": any(x["status"] == "outdated_managed" for x in results),
             "managed_upgrade_command": "register --scope personal --preset pre-pr --upgrade-managed --apply (preview first without --apply; adjust scope/preset)",
             "host_registration": "not tested; valid TOML on disk does not prove Codex loaded or dispatched the custom agents"})
    return 0 if good else 2


def _git(repo: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], text=True, capture_output=True, check=False,
                       env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_PAGER": "cat"})
    if p.returncode:
        raise ValueError("Unable to inspect Git scope: " + p.stderr.strip()[:300])
    return p.stdout.strip()


def _worktree_identity(repo: Path) -> dict:
    root = Path(_git(repo, "rev-parse", "--show-toplevel")).resolve()
    if root != repo.resolve():
        raise ValueError("The selected --repo must be a Git worktree root.")
    linked = (root / ".git").is_file()
    return {"git_root": str(root), "linked_worktree": linked,
            "isolation": "linked_worktree" if linked else "primary_or_bare_checkout",
            "host_agent_workdir": "unverified_until_measured_inside_each_agent"}


def check_worktree(args) -> int:
    """Caller-attested workdir check; run inside each real subagent and retain output."""
    expected = Path(args.repo).expanduser().resolve()
    observed = Path(args.cwd).expanduser().resolve()
    if not expected.is_dir() or not observed.is_dir():
        raise ValueError("Expected or observed working directory is not available.")
    reasons = []
    try:
        observed_root = Path(_git(observed, "rev-parse", "--show-toplevel")).resolve()
        observed_sha = _git(observed, "rev-parse", "HEAD")
    except ValueError as exc:
        reasons.append(str(exc))
        observed_root, observed_sha = None, None
    if observed_root != expected:
        reasons.append("Subagent is operating in a different Git root from the dispatch packet.")
    if args.head and observed_sha != _git(expected, "rev-parse", "--verify", args.head + "^{commit}"):
        reasons.append("Observed HEAD differs from the intended reviewed commit.")
    identity = _worktree_identity(expected)
    if args.require_linked_worktree and not identity["linked_worktree"]:
        reasons.append("Selected repository is not a linked isolated Git worktree.")
    result = {"status": "PASS" if not reasons else "INCOMPLETE", "expected_repo": str(expected),
              "observed_cwd": str(observed), "observed_git_root": str(observed_root) if observed_root else None,
              "observed_head": observed_sha, "worktree": identity, "reasons": reasons,
              "proof": "caller-attested local process output; does not authenticate the host agent or sandbox"}
    _output(result)
    return 0 if not reasons else 2


def plan(args) -> int:
    roles = choose_roles(args.role, args.workflow)
    repo = Path(args.repo).expanduser().resolve()
    if not repo.is_dir():
        raise ValueError("Repository does not exist.")
    head = _git(repo, "rev-parse", "HEAD")
    if args.head and _git(repo, "rev-parse", "--verify", args.head + "^{commit}") != head:
        raise ValueError("Current HEAD does not equal the pinned head; no dispatch packet produced.")
    base = _git(repo, "rev-parse", "--verify", args.base + "^{commit}") if args.base else None
    dirty = bool(_git(repo, "status", "--porcelain", "--untracked-files=normal"))
    if args.workflow in {"pre-pr", "ship"} and (not base or dirty):
        raise ValueError("PR review dispatch requires --base and a clean worktree.")
    worktree = _worktree_identity(repo)
    if args.require_linked_worktree and not worktree["linked_worktree"]:
        raise ValueError("Isolated dispatch required: selected repository is not a linked Git worktree.")
    # Build implementation is a separate writer wave. Every added role remains
    # a read-only second-wave reviewer regardless of catalogue order/length.
    # Other presets are read-only and may run in parallel within host limits.
    packets = []
    for i, role in enumerate(roles):
        is_writer = args.workflow == "build" and role["id"] == "dev-team:software-engineer"
        agent_wave = 0 if args.workflow != "build" or is_writer else 1
        role_name = name_for(role)
        lens = "delivery" if args.workflow in {"pre-pr", "ship"} and i == 1 else ("correctness" if args.workflow in {"pre-pr", "ship"} and i == 0 else role["name"])
        task_id = "adt-" + args.workflow + "-" + role["id"].replace(":", "-")
        dependencies = ["adt-build-dev-team-software-engineer"] if args.workflow == "build" and not is_writer else []
        text = (
            "Work as the real native Codex subagent '" + role_name + "' for the role " + role["id"] + ".\n"
            "Goal: " + args.goal.strip() + "\n"
            "Repository: " + str(repo) + "\n"
            "Pinned HEAD: " + head + "\n"
            + ("Pinned comparison base: " + base + "\n" if base else "No base supplied; establish scope before claiming complete coverage.\n")
            + ("You may implement only the agreed work and disjoint-owned files; do not commit or publish.\n" if is_writer
               else "This assignment is read-only; do not modify, stage, commit, push, merge or publish.\n")
            + ("Primary review lens: " + lens + ".\n")
            + ("This is a post-implementation review: wait for the implementation to finish, regenerate the dispatch plan against the NEW HEAD and current source snapshot, and then review.\n" if dependencies else "")
            + ("Before doing any review or implementation, run `pwd`, `git rev-parse --show-toplevel` and `git rev-parse HEAD` inside your OWN agent execution context. "
               "Run `adt_agents.py check-worktree --repo " + str(repo) + " --cwd <observed-pwd> --head " + head + (" --require-linked-worktree" if worktree["linked_worktree"] else "") + "` and report its result. "
               "If the observed worktree root or HEAD differs, STOP: do not review a different checkout and do not claim isolation. "
               "A tool invocation's requested cwd alone is not proof of the executing agent's actual cwd. ")
            + "Return concrete file/line evidence, verdict (pass/changes/incomplete) and unverified areas. "
              "Give the coordinator your actual host-provided agent/thread ID; if unavailable state that fact. "
              "Do not self-certify independent review if the host did not spawn a separate agent."
        )
        registered = "not_checked"
        if args.agents_dir:
            agents_dir = Path(args.agents_dir).expanduser().absolute()
            try:
                installed = _read_target(agents_dir / (role_name + ".toml"))
                registered = "files_current" if installed == _render(role) else ("missing" if installed is None else "outdated_or_modified")
            except (ValueError, OSError):
                registered = "invalid_path"
        packets.append({"wave": agent_wave, "role_id": role["id"], "agent_name": role_name,
                        "agent_profile": registered, "task_id": task_id,
                        "depends_on": dependencies, "owner_agent_id": None,
                        "needs_post_write_rebind": bool(dependencies),
                        "role_sha256": hashlib.sha256(_role_content(role).encode()).hexdigest(),
                        "read_only": not is_writer, "review_lens": lens, "prompt": text,
                        "identity": "requires actual host-observed agent/thread ID"})
    _output({"status": "prepared_not_dispatched", "workflow": args.workflow, "repo": str(repo),
             "head": head, "base": base, "dirty_worktree": dirty, "pack_version": VERSION,
             "worktree": worktree, "agent_execution_directory_verified": False,
             "agents": packets, "parallelism": "only same-wave read-only agents may run concurrently; the build writer is isolated in an earlier wave; regenerate reviewer packets after writes",
             "next": "Ask Codex to spawn the named agents with these prompts, wait for actual results, and record reports with adt_runtime.py. No model calls were made by this command."})
    return 0


def _output(x) -> None:
    print(json.dumps(x, indent=2, ensure_ascii=False))


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="operation", required=True)
    for action in ("register", "verify"):
        cmd = sub.add_parser(action)
        cmd.add_argument("--scope", choices=("project", "personal"), default="project")
        cmd.add_argument("--repo")
        cmd.add_argument("--destination", help="Explicit agent directory; useful for preview/tests.")
        cmd.add_argument("--role", action="append")
        cmd.add_argument("--preset", choices=(*PRESETS, "all"))
        if action == "register":
            cmd.add_argument("--apply", action="store_true", help="Explicitly write the selected custom-agent files.")
            cmd.add_argument("--upgrade-managed", action="store_true", help="Replace only intact, previously generated matching ADT files.")
            cmd.set_defaults(func=register)
        else:
            cmd.set_defaults(func=verify)
    cmd = sub.add_parser("plan", help="Prepare native subagent tasks without spawning models.")
    cmd.add_argument("--repo", required=True)
    cmd.add_argument("--workflow", choices=(*PRESETS,), required=True)
    cmd.add_argument("--role", action="append")
    cmd.add_argument("--base")
    cmd.add_argument("--head")
    cmd.add_argument("--goal", required=True)
    cmd.add_argument("--agents-dir", help="Optional directory in which to inspect installed custom agents; does not check host trust.")
    cmd.add_argument("--require-linked-worktree", action="store_true", help="Refuse a dispatch packet for the primary checkout.")
    cmd.set_defaults(func=plan)
    cwd = sub.add_parser("check-worktree", help="Verify an agent-observed working directory and pinned HEAD against the dispatch packet.")
    cwd.add_argument("--repo", required=True)
    cwd.add_argument("--cwd", required=True, help="Actual cwd observed inside the native subagent, not a requested tool cwd.")
    cwd.add_argument("--head", help="Pinned HEAD from the dispatch plan.")
    cwd.add_argument("--require-linked-worktree", action="store_true")
    cwd.set_defaults(func=check_worktree)
    return p


def main(argv: list[str] | None = None) -> int:
    try:
        args = parser().parse_args(argv)
        return args.func(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        _output({"status": "blocked", "error": str(exc)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
