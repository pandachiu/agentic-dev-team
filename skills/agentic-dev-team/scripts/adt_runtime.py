#!/usr/bin/env python3
"""Small local workflow ledger and executed-check gate. Python 3.10+, stdlib only.

This is cooperative workflow bookkeeping, not a security boundary. Review and
task claims are attestations; passing checks can only be created by execution.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid

SCHEMA = 1
MAX_SNAPSHOT_BYTES = 1024 * 1024 * 1024
MAX_LOG_BYTES = 1024 * 1024
MAX_TOOL_BYTES = 256 * 1024 * 1024
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")


class WorkflowError(Exception):
    pass


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def validate_id(value):
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise WorkflowError("Identifiers must be 1–80 letters, digits, dots, underscores or hyphens and start with a letter or digit.")
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


class Repo:
    def __init__(self, path):
        self.env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
        self.root = Path(path).resolve()
        self.root = Path(self.git("rev-parse", "--show-toplevel").decode().strip()).resolve()
        self.git_dir = Path(self.git("rev-parse", "--absolute-git-dir").decode().strip()).resolve()

    def git(self, *args, allow_failure=False):
        result = subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(self.root), *args], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode and not allow_failure:
            raise WorkflowError("Git operation failed: " + result.stderr.decode(errors="replace").strip())
        return result.stdout if not result.returncode else b""

    def head(self):
        return self.git("rev-parse", "--verify", "HEAD", allow_failure=True).decode().strip() or "UNBORN"


def _file_entry(root, name):
    path = root / name
    if not path.parent.resolve().is_relative_to(root):
        raise WorkflowError(f"Snapshot path traverses outside the repository: {name!r}")
    try:
        before = path.lstat()
    except FileNotFoundError:
        return {"kind": "missing"}, 0, None
    if stat.S_ISLNK(before.st_mode):
        return {"kind": "symlink", "target": os.readlink(path)}, 0, (before.st_ino, before.st_size, before.st_mtime_ns)
    if not stat.S_ISREG(before.st_mode):
        raise WorkflowError(f"Cannot snapshot non-regular file: {name!r}")
    if before.st_size > MAX_SNAPSHOT_BYTES:
        raise WorkflowError(f"Snapshot file exceeds the 1 GiB safety limit: {name!r}")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    after = path.lstat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise WorkflowError(f"File changed while taking snapshot: {name!r}; retry.")
    return {"kind": "file", "sha256": h.hexdigest(), "executable": bool(after.st_mode & 0o111)}, after.st_size, (after.st_ino, after.st_size, after.st_mtime_ns)


def snapshot(repo):
    """Fingerprint HEAD, index, all tracked raw bytes and non-ignored untracked files.

    Reading raw bytes avoids invoking external clean/textconv filters.
    Submodules are refused because their nested content is not traversed.
    """
    head = repo.head()
    index = repo.git("ls-files", "--stage", "-z")
    untracked = repo.git("ls-files", "--others", "--exclude-standard", "-z")
    entries, tracked, receipts, total = {}, {}, {}, 0
    for record in index.split(b"\0"):
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, sha, stage = metadata.decode().split()
        name = os.fsdecode(raw_name)
        if stage != "0":
            raise WorkflowError("Resolve index conflicts before recording verification.")
        tracked[name] = {"mode": mode, "object": sha}
    for name in sorted(set(tracked) | {os.fsdecode(p) for p in untracked.split(b"\0") if p}):
        if tracked.get(name, {}).get("mode") == "160000":
            raise WorkflowError(f"Submodule needs separate nested verification; this gate cannot certify its content: {name!r}")
        else:
            entries[name], size, receipts[name] = _file_entry(repo.root, name)
            total += size
            if total > MAX_SNAPSHOT_BYTES:
                raise WorkflowError("Snapshot exceeds 1 GiB of raw files; reduce the working scope before gating.")
    if repo.head() != head or repo.git("ls-files", "--stage", "-z") != index or repo.git("ls-files", "--others", "--exclude-standard", "-z") != untracked:
        raise WorkflowError("Git state changed while taking snapshot; retry.")
    for name, receipt in receipts.items():
        try:
            current = (repo.root / name).lstat()
            current_receipt = (current.st_ino, current.st_size, current.st_mtime_ns)
        except FileNotFoundError:
            current_receipt = None
        if current_receipt != receipt:
            raise WorkflowError(f"File changed during snapshot: {name!r}; retry.")
    body = {"head": head, "index_sha256": hashlib.sha256(index).hexdigest(), "entries": entries}
    return {"sha256": digest(body), "head": head, "file_count": len(entries), "entries": entries}


def brief_snapshot(value):
    return {k: v for k, v in value.items() if k != "entries"}


def _tool_file_identity(path):
    """Fingerprint an executable or directly invoked script, including ignored paths."""
    path = path.resolve()
    if not path.is_file():
        raise WorkflowError(f"Check executable/script {str(path)!r} has disappeared.")
    before = path.stat()
    if before.st_size > MAX_TOOL_BYTES:
        raise WorkflowError(f"Check executable/script {str(path)!r} exceeds the fingerprint limit.")
    fingerprint = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            fingerprint.update(block)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise WorkflowError(f"Check executable/script {str(path)!r} changed during fingerprinting.")
    return {"path": str(path), "sha256": fingerprint.hexdigest()}


def tool_identity(repo, argv):
    """Bind a check to the observed launcher and directly invoked scripts.

    This does not certify the complete dependency tree or runtime environment.
    Do not treat it as a software supply-chain attestation.
    """
    executable = Path(argv[0])
    if executable.is_absolute():
        binary = executable
    elif "/" in argv[0]:
        binary = repo.root / executable
    else:
        located = shutil.which(argv[0])
        if not located:
            raise WorkflowError(f"Check launcher {argv[0]!r} is no longer available.")
        binary = Path(located)
    candidates = [binary]
    name = executable.name.lower()
    if name in {"composer", "composer.phar"}:
        php = shutil.which("php")
        if php:
            candidates.append(Path(php))
    elif name in {"npm", "pnpm", "yarn", "bun"}:
        node = shutil.which("node")
        if node:
            candidates.append(Path(node))
    if name in {"php", "php.exe", "python", "python3", "node", "bash", "sh"} or name.startswith("python3."):
        for arg in argv[1:]:
            if arg.startswith("-") or ("/" not in arg and not arg.endswith((".php", ".py", ".js", ".sh"))):
                continue
            file = Path(arg)
            file = file if file.is_absolute() else repo.root / file
            if file.is_file():
                candidates.append(file)
    identities = []
    for candidate in candidates:
        item = _tool_file_identity(candidate)
        if item not in identities:
            identities.append(item)
    return {"argv": argv, "files": identities}


def preflight_check_problem(repo, state, spec):
    """Return the reason an apparently passing check cannot be trusted."""
    observed = state["checks"].get(spec["name"])
    if not observed or observed.get("status") != "passed":
        return None
    if observed.get("argv") != spec.get("argv"):
        return "Recorded command differs from the required discovered command."
    evidence = state.get("preflight", {}).get("tool_receipts", {}).get(spec["name"])
    if not evidence or evidence.get("attempt_id") != observed.get("attempt_id"):
        return "Successful command has no matching coordinator tool receipt."
    if evidence.get("error") or evidence.get("before") != evidence.get("after"):
        return "Check executable or direct script changed while the command was running."
    try:
        current = tool_identity(repo, spec["argv"])
    except (WorkflowError, OSError) as exc:
        return str(exc)
    if current != evidence.get("after"):
        return "Check executable or direct script changed since verification."
    return None


class Store:
    def __init__(self, repo):
        self.repo = repo
        self.base = repo.git_dir / "agentic-dev-team"

    def ensure(self):
        if self.base.is_symlink():
            raise WorkflowError("Workflow state directory must not be a symlink.")
        self.base.mkdir(mode=0o700, exist_ok=True)
        (self.base / "runs").mkdir(mode=0o700, exist_ok=True)

    @contextlib.contextmanager
    def lock(self):
        self.ensure()
        path = self.base / "write.lock"
        # Short-lived ledger writes may overlap when independent checks complete.
        # Wait a bounded interval, but never guess whether a lock is stale or
        # unlink a lock owned by another process.
        deadline = time.monotonic() + 2.0
        while True:
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                break
            except FileExistsError as exc:
                if time.monotonic() >= deadline:
                    raise WorkflowError(f"Workflow state is locked: {path}. The 2-second contention wait expired; verify its owner before manually handling an orphaned lock.") from exc
                time.sleep(0.05)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump({"pid": os.getpid(), "created_at": now()}, stream)
            yield
        finally:
            path.unlink(missing_ok=True)

    def atomic(self, path, value):
        if path.is_symlink():
            raise WorkflowError("Refusing to replace symlinked workflow state.")
        fd, name = tempfile.mkstemp(prefix=".state-", dir=path.parent)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(value, stream, indent=2, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    def active_id(self):
        path = self.base / "active.json"
        if not path.exists():
            return None
        return validate_id(json.loads(path.read_text())["run_id"])

    def load(self, run_id=None):
        run_id = run_id or self.active_id()
        if not run_id:
            raise WorkflowError("No workflow run exists for this worktree. Use 'run create'.")
        path = self.base / "runs" / (validate_id(run_id) + ".json")
        if not path.exists() or path.is_symlink():
            raise WorkflowError(f"Workflow run not found or unsafe: {run_id}")
        value = json.loads(path.read_text())
        if value.get("schema_version") != SCHEMA or value.get("repo") != str(self.repo.root) or value.get("git_dir") != str(self.repo.git_dir):
            raise WorkflowError("Workflow schema or repository identity does not match this worktree.")
        return value

    def save(self, value, event):
        value["updated_at"] = now()
        value["events"].append({"at": value["updated_at"], "event": event})
        value["events"] = value["events"][-200:]
        self.atomic(self.base / "runs" / (value["run_id"] + ".json"), value)

    def require_active(self, value):
        if value["status"] != "active" or self.active_id() != value["run_id"]:
            raise WorkflowError("This run is not active. Resume it explicitly before continuing.")


def _path_matches(name, patterns):
    return any(fnmatch.fnmatchcase(name, p) or (p.endswith("/**") and name == p[:-3]) for p in patterns)


def policy_violations(state, current):
    freeze = state["policies"].get("freeze")
    if not freeze:
        return []
    baseline = freeze["baseline_entries"]
    changed = [p for p in set(baseline) | set(current["entries"]) if baseline.get(p) != current["entries"].get(p)]
    outside = sorted(p for p in changed if not _path_matches(p, freeze["patterns"]))
    return ["Changes outside active freeze scope: " + repr(outside)] if outside else []


def check_reasons(state, required, current):
    reasons = []
    for name in required:
        check = state["checks"].get(name)
        if not check:
            reasons.append(f"Required check {name!r} has not run.")
        elif check["status"] != "passed" or check.get("exit_code") != 0:
            reasons.append(f"Required check {name!r} is {check['status']}.")
        elif check["snapshot"] != current["sha256"]:
            reasons.append(f"Required check {name!r} is stale for the current HEAD/index/files.")
        elif not Path(check["log"]).is_file() or hashlib.sha256(Path(check["log"]).read_bytes()).hexdigest() != check["log_sha256"]:
            reasons.append(f"Required check {name!r} log is missing or changed.")
    return reasons


def gate_reasons(state, repo, action, current=None):
    current = current or snapshot(repo)
    reasons = []
    preflight = state.get("preflight")
    if preflight:
        bound = preflight.get("scope", {})
        if current["head"] != bound.get("head_sha"):
            reasons.append("PR preflight candidate HEAD has changed; rerun verification and independent reviews.")
        ref = preflight.get("base_ref")
        if ref:
            resolved = repo.git("rev-parse", "--verify", ref + "^{commit}", allow_failure=True).decode().strip()
            if resolved != bound.get("base_sha"):
                reasons.append("PR preflight base ref has moved or is unavailable; previous evidence is stale.")
        branch = repo.git("symbolic-ref", "--quiet", "--short", "HEAD", allow_failure=True).decode().strip() or None
        if branch != bound.get("branch"):
            reasons.append("PR preflight candidate branch changed; previous evidence is stale.")
    if state["status"] != "active":
        reasons.append("Workflow is not active.")
    required = state["policies"]["required_checks"]
    if not required:
        reasons.append("At least one executed check must be configured.")
    reasons += check_reasons(state, required, current)
    if preflight:
        if preflight.get("receipt_version") != 2:
            reasons.append("PR preflight has legacy tool receipts; start a fresh preflight.")
        else:
            specs = {c["name"]: c for c in preflight.get("discovery", {}).get("checks", [])}
            for name in required:
                spec = specs.get(name)
                if not spec or not spec.get("required"):
                    reasons.append(f"Required PR check {name!r} is not present in the discovered policy.")
                    continue
                problem = preflight_check_problem(repo, state, spec)
                if problem:
                    reasons.append(f"Required PR check {name!r}: {problem}")
    reasons += policy_violations(state, current)
    pending = [name for name, task in state["tasks"].items() if task["status"] != "complete"]
    if pending:
        reasons.append("Incomplete tasks: " + ", ".join(sorted(pending)))
    reviewer_ids = set()
    for role in state["policies"]["required_review_roles"]:
        review = state["reviews"].get(role)
        if not review:
            reasons.append(f"Required review {role!r} is missing.")
            continue
        if review["verdict"] != "pass":
            reasons.append(f"Review {role!r} verdict is {review['verdict']}.")
        if review["snapshot"] != current["sha256"]:
            reasons.append(f"Review {role!r} is stale.")
        report = Path(review["report"])
        if not report.is_file() or hashlib.sha256(report.read_bytes()).hexdigest() != review["report_sha256"]:
            reasons.append(f"Review {role!r} report is missing or changed.")
        if review["mode"] != "independent":
            reasons.append(f"Required review {role!r} is not attested as independent.")
        if review["agent_id"] in reviewer_ids:
            reasons.append("Required independent review roles reuse an agent ID.")
        reviewer_ids.add(review["agent_id"])
    return reasons


def create_run(store, args):
    with store.lock():
        if store.active_id() and store.load()["status"] == "active":
            raise WorkflowError("An active run already exists. Continue it or stop it explicitly.")
        current = snapshot(store.repo)
        value = {"schema_version": SCHEMA, "run_id": uuid.uuid4().hex, "repo": str(store.repo.root), "git_dir": str(store.repo.git_dir), "goal": args.goal,
                 "created_at": now(), "status": "active", "baseline": current, "tasks": {}, "checks": {}, "reviews": {}, "events": [],
                 "policies": {"required_checks": list(dict.fromkeys(args.require_check or ["test"])), "required_review_roles": list(dict.fromkeys(args.require_review or [])), "gate_actions": list(dict.fromkeys(args.gate_action or ["commit", "publish"])), "careful": False, "freeze": None}}
        for name in value["policies"]["required_checks"] + value["policies"]["required_review_roles"]:
            validate_id(name)
        store.save(value, "run created")
        store.atomic(store.base / "active.json", {"run_id": value["run_id"]})
    return {"run_id": value["run_id"], "status": value["status"], "snapshot": brief_snapshot(current), "policies": value["policies"]}


def mutate_task(store, args):
    with store.lock():
        state = store.load(args.run)
        store.require_active(state)
        ident = validate_id(args.task_id)
        tasks = state["tasks"]
        if args.action == "add":
            if ident in tasks:
                raise WorkflowError("Task ID already exists.")
            deps = list(dict.fromkeys(args.depends_on or []))
            if any(d not in tasks or d == ident for d in deps):
                raise WorkflowError("Dependencies must be existing, different tasks; add prerequisite tasks first.")
            required = args.require_check or list(state["policies"]["required_checks"])
            for name in required:
                validate_id(name)
            task = {"title": args.title, "depends_on": deps, "required_checks": required, "status": "pending", "agent_id": None}
            tasks[ident] = task
        else:
            if not args.agent_id.strip() or len(args.agent_id) > 256:
                raise WorkflowError("A non-empty actual agent ID of at most 256 characters is required.")
            if ident not in tasks:
                raise WorkflowError("Unknown task ID.")
            task = tasks[ident]
            if args.action == "claim":
                if task["status"] in {"claimed", "complete"}:
                    raise WorkflowError("Task is already claimed or complete.")
                if any(tasks[d]["status"] != "complete" for d in task["depends_on"]):
                    raise WorkflowError("Task dependencies are incomplete.")
                task.update(status="claimed", agent_id=args.agent_id, claimed_at=now())
            else:
                if task["status"] != "claimed" or task["agent_id"] != args.agent_id:
                    raise WorkflowError("Only the actual claiming agent may complete or block this task.")
                if args.action == "block":
                    task.update(status="blocked", reason=args.reason)
                else:
                    current = snapshot(store.repo)
                    reasons = check_reasons(state, task["required_checks"], current) + policy_violations(state, current)
                    if not task["required_checks"]:
                        reasons.append("Task completion requires at least one executed check.")
                    if reasons:
                        raise WorkflowError("Cannot complete task: " + " ".join(reasons))
                    task.update(status="complete", summary=args.summary, completed_at=now(), snapshot=current["sha256"], attestation="agent-reported completion, backed by recorded command checks")
        store.save(state, f"task {ident}: {args.action}")
        return {"run_id": state["run_id"], "task_id": ident, "task": task}


def _terminate(process):
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass


def execute_check(store, args):
    argv = list(args.command)
    if argv and argv[0] == "--":
        argv.pop(0)
    if not argv:
        raise WorkflowError("Supply a check command after '--'. Commands execute as argument arrays, without an implicit shell.")
    if not 1 <= args.timeout <= 3600:
        raise WorkflowError("Check timeout must be between 1 and 3600 seconds.")
    name = validate_id(args.name)
    with store.lock():
        state = store.load(args.run)
        store.require_active(state)
        if state["checks"].get(name, {}).get("status") == "running":
            raise WorkflowError("A check with this name is already running.")
        before = snapshot(store.repo)
        attempt = uuid.uuid4().hex
        logs = store.base / "logs"
        logs.mkdir(mode=0o700, exist_ok=True)
        logfile = logs / (attempt + ".log")
        record = {"attempt_id": attempt, "name": name, "argv": argv, "runner_pid": os.getpid(), "started_at": now(), "status": "running", "snapshot": before["sha256"], "timeout_seconds": args.timeout, "log": str(logfile)}
        state["checks"][name] = record
        store.save(state, f"check {name}: started")
        run_id = state["run_id"]
    written = [0]
    truncated = [False]
    timeout = False
    interrupted = False
    failure = None
    exit_code = None
    process = None
    thread = None
    # Check output can contain credentials from a dependency manager or test
    # process. Do not leave its raw output world/group-readable under a
    # permissive umask. Redaction is not reliable for arbitrary tool output.
    log_fd = os.open(logfile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(log_fd, "wb") as log:
        try:
            process = subprocess.Popen(argv, cwd=store.repo.root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=(os.name == "posix"))
            def drain():
                try:
                    while True:
                        data = process.stdout.read(65536)
                        if not data:
                            break
                        remaining = MAX_LOG_BYTES - written[0]
                        if remaining > 0:
                            chunk = data[:remaining]
                            log.write(chunk)
                            written[0] += len(chunk)
                        if len(data) > max(0, remaining):
                            truncated[0] = True
                except (OSError, ValueError):
                    pass
            thread = threading.Thread(target=drain, daemon=True)
            thread.start()
            try:
                exit_code = process.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:
                timeout = True
                _terminate(process)
                exit_code = process.wait(timeout=5)
            except KeyboardInterrupt:
                interrupted = True
                _terminate(process)
                exit_code = process.wait(timeout=5)
            thread.join(timeout=2)
            if thread.is_alive():
                _terminate(process)
                thread.join(timeout=2)
                failure = "A child process retained the output pipe after command exit."
        except OSError as exc:
            failure = str(exc)
            log.write(failure.encode())
        finally:
            if process and process.stdout and not (thread and thread.is_alive()):
                process.stdout.close()
    try:
        after = snapshot(store.repo)
        changed = before["sha256"] != after["sha256"]
    except WorkflowError as exc:
        after, changed, failure = None, True, str(exc)
    with store.lock():
        state = store.load(run_id)
        if state["checks"].get(name, {}).get("attempt_id") != attempt:
            raise WorkflowError("Check record changed while its process ran; result was not accepted.")
        if interrupted or state["status"] != "active" or store.active_id() != run_id:
            result_status = "interrupted"
        elif timeout:
            result_status = "timed_out"
        elif changed:
            result_status = "changed_snapshot"
        elif failure or exit_code != 0:
            result_status = "failed"
        else:
            result_status = "passed"
        record.update(status=result_status, finished_at=now(), exit_code=exit_code, snapshot_after=after["sha256"] if after else None, log_sha256=hashlib.sha256(logfile.read_bytes()).hexdigest(), log_truncated=truncated[0], error=failure)
        state["checks"][name] = record
        store.save(state, f"check {name}: {result_status}")
    return record


def record_review(store, args):
    with store.lock():
        state = store.load(args.run)
        store.require_active(state)
        if not args.agent_id.strip() or len(args.agent_id) > 256:
            raise WorkflowError("A non-empty actual agent ID of at most 256 characters is required.")
        current = snapshot(store.repo)
        if args.snapshot != current["sha256"]:
            raise WorkflowError("Review snapshot is stale; re-review the affected material.")
        path = Path(args.report).resolve()
        if not path.is_file() or path.stat().st_size > MAX_LOG_BYTES:
            raise WorkflowError("Review report must be an existing file of at most 1 MiB.")
        role = validate_id(args.role)
        review = {"role": role, "agent_id": args.agent_id, "mode": args.mode, "verdict": args.verdict, "snapshot": args.snapshot, "report": str(path), "report_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "recorded_at": now(), "attestation": "caller-supplied role, agent identity and verdict; not host-authenticated"}
        state["reviews"][role] = review
        store.save(state, f"review {role}: {args.verdict}")
        return review


def change_policy(store, args):
    with store.lock():
        state = store.load(args.run)
        store.require_active(state)
        policy = state["policies"]
        if args.action == "careful":
            policy["careful"] = args.value == "on"
        if args.action in {"freeze", "guard"}:
            patterns = args.patterns
            if any(not p or Path(p).is_absolute() or p.startswith(("/", "\\")) or ".." in Path(p).parts for p in patterns):
                raise WorkflowError("Freeze patterns must be non-empty repository-relative paths without '..'.")
            policy["freeze"] = {"patterns": patterns, "baseline_entries": snapshot(store.repo)["entries"], "enabled_at": now()}
        if args.action == "guard":
            policy["careful"] = True
        if args.action in {"unfreeze", "unguard"}:
            policy["freeze"] = None
        if args.action == "unguard":
            policy["careful"] = False
        store.save(state, "policy " + args.action)
        return {"careful": policy["careful"], "freeze_patterns": policy["freeze"]["patterns"] if policy["freeze"] else []}


def status(store, args):
    if not args.run and not store.active_id():
        return {"status": "no_run", "repo": str(store.repo.root)}
    state = store.load(args.run)
    value = {k: v for k, v in state.items() if k not in {"baseline", "events", "policies"}}
    value["baseline"] = brief_snapshot(state["baseline"])
    value["policies"] = {**state["policies"], "freeze": None}
    freeze = state["policies"].get("freeze")
    if freeze:
        value["policies"]["freeze"] = {k: v for k, v in freeze.items() if k != "baseline_entries"}
    value["event_count"] = len(state["events"])
    value["state_directory"] = str(store.base)
    return value


def run_action(store, args):
    if args.action == "create":
        return create_run(store, args)
    if args.action == "status":
        return status(store, args)
    with store.lock():
        state = store.load(args.run)
        if args.action == "resume":
            other = store.active_id()
            if other and other != state["run_id"] and store.load(other)["status"] == "active":
                raise WorkflowError("Another run is active; stop it before resuming this run.")
            if state["status"] == "complete":
                raise WorkflowError("Completed runs are immutable; create a new run.")
            for task in state["tasks"].values():
                if task["status"] == "interrupted":
                    task.update(status="pending", agent_id=None)
            for check in state["checks"].values():
                if check["status"] == "running":
                    try:
                        os.kill(check["runner_pid"], 0)
                    except ProcessLookupError:
                        check.update(status="interrupted", error="Recorded check runner is no longer running.")
                    except PermissionError:
                        pass
            state["status"] = "active"
            state["resumed_snapshot"] = brief_snapshot(snapshot(store.repo))
            store.atomic(store.base / "active.json", {"run_id": state["run_id"]})
        elif args.action == "stop":
            store.require_active(state)
            state.update(status="stopped", stopped_reason=args.reason)
            for task in state["tasks"].values():
                if task["status"] == "claimed":
                    task["status"] = "interrupted"
        elif args.action == "finish":
            store.require_active(state)
            reasons = gate_reasons(state, store.repo, "publish")
            if reasons:
                raise WorkflowError("Cannot finish: " + " ".join(reasons))
            state["status"] = "complete"
        store.save(state, "run " + args.action)
    return {"run_id": state["run_id"], "status": state["status"]}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", default=".", help="Any directory in the target Git worktree.")
    p.add_argument("--run", help="Explicit run ID; defaults to the active worktree run.")
    commands = p.add_subparsers(dest="group", required=True)
    commands.add_parser("snapshot", help="Print current HEAD/index/raw-file digest without changing Git.")
    run = commands.add_parser("run").add_subparsers(dest="action", required=True)
    create = run.add_parser("create")
    create.add_argument("--goal", required=True)
    create.add_argument("--require-check", action="append", help="Repeated check names; default: test.")
    create.add_argument("--require-review", action="append", help="Repeated roles requiring distinct independent-agent attestations.")
    create.add_argument("--gate-action", action="append", choices=["commit", "publish"], help="Hook-gated actions; default: both.")
    for action in ["status", "resume", "finish"]:
        run.add_parser(action)
    run.add_parser("stop").add_argument("--reason", required=True)
    tasks = commands.add_parser("task").add_subparsers(dest="action", required=True)
    add = tasks.add_parser("add")
    add.add_argument("task_id")
    add.add_argument("--title", required=True)
    add.add_argument("--depends-on", action="append")
    add.add_argument("--require-check", action="append")
    for action in ["claim", "complete", "block"]:
        item = tasks.add_parser(action)
        item.add_argument("task_id")
        item.add_argument("--agent-id", required=True, help="Actual native agent/thread ID; not a role name.")
        if action == "complete":
            item.add_argument("--summary", required=True)
        if action == "block":
            item.add_argument("--reason", required=True)
    checks = commands.add_parser("check").add_subparsers(dest="action", required=True)
    check = checks.add_parser("run")
    check.add_argument("name")
    check.add_argument("--timeout", type=int, default=300)
    check.add_argument("command", nargs="*", help="Executable and arguments after '--'.")
    reviews = commands.add_parser("review").add_subparsers(dest="action", required=True)
    review = reviews.add_parser("record")
    for name in ["role", "agent-id", "report", "snapshot"]:
        review.add_argument("--" + name, required=True)
    review.add_argument("--verdict", choices=["pass", "changes", "incomplete"], required=True)
    review.add_argument("--mode", choices=["independent", "single"], default="single")
    gate = commands.add_parser("gate").add_subparsers(dest="action", required=True).add_parser("check")
    gate.add_argument("--action", dest="gate_action", choices=["commit", "publish"], required=True)
    policies = commands.add_parser("policy").add_subparsers(dest="action", required=True)
    policies.add_parser("careful").add_argument("value", choices=["on", "off"])
    for action in ["freeze", "guard"]:
        policies.add_parser(action).add_argument("patterns", nargs="+")
    for action in ["unfreeze", "unguard"]:
        policies.add_parser(action)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        repo = Repo(args.repo)
        store = Store(repo)
        code = 0
        if args.group == "snapshot":
            value = brief_snapshot(snapshot(repo))
        elif args.group == "run":
            value = run_action(store, args)
        elif args.group == "task":
            value = mutate_task(store, args)
        elif args.group == "check":
            value = execute_check(store, args)
            code = 0 if value["status"] == "passed" else 1
        elif args.group == "review":
            value = record_review(store, args)
        elif args.group == "policy":
            value = change_policy(store, args)
        elif args.group == "gate":
            state = store.load(args.run)
            store.require_active(state)
            current = snapshot(repo)
            reasons = gate_reasons(state, repo, args.gate_action, current)
            value = {"action": args.gate_action, "allowed": not reasons, "reasons": reasons, "snapshot": brief_snapshot(current), "note": "Workflow evidence only; does not grant user authorisation."}
            code = 1 if reasons else 0
        print(json.dumps(value, indent=2, sort_keys=True))
        return code
    except (WorkflowError, OSError, ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
