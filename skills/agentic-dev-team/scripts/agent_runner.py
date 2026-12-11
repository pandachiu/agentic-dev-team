#!/usr/bin/env python3
"""Run a real Codex process and retain observed results without changing its configuration."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

PACK = Path(__file__).resolve().parents[1]
LEGACY_MODELS = {"opus", "sonnet", "haiku", "inherit"}


def utc() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def catalogue() -> dict:
    return json.loads((PACK / "assets/catalogue.json").read_text())


def role_text(name: str) -> tuple[str, str]:
    roles = catalogue()["roles"]
    candidates = [r for r in roles if r["id"] == name]
    if not candidates and ":" not in name:
        candidates = [r for r in roles if r["id"] == "dev-team:" + name]
    if not candidates:
        candidates = [r for r in roles if r["name"] == name]
    if len(candidates) != 1:
        raise ValueError(f"Role is missing or ambiguous: {name}; use a namespaced catalogue id.")
    role = candidates[0]
    path = (PACK / role["path"]).resolve()
    if not path.is_relative_to(PACK):
        raise ValueError("Role resource escapes the installed pack.")
    return role["id"], path.read_text()


def event_summary(events: list[dict], output: str, code: int, elapsed: float) -> dict:
    thread = None
    messages = []
    usage = {}
    turns = 0
    errors = []
    for event in events:
        kind = event.get("type")
        if kind == "thread.started":
            thread = event.get("thread_id")
        if kind == "turn.completed":
            turns += 1
            for key, value in (event.get("usage") or {}).items():
                if isinstance(value, int) and not isinstance(value, bool):
                    usage[key] = usage.get(key, 0) + value
        if kind == "item.completed":
            item = event.get("item") or {}
            if item.get("type") == "agent_message":
                messages.append(item.get("text", ""))
        if kind in {"turn.failed", "error"}:
            errors.append(event.get("error") or event.get("message") or event)
    result = output.strip() or (messages[-1] if messages else "")
    failed = code != 0 or bool(errors) or not result or turns == 0
    return {
        "schema_version": 1,
        "provider": "codex",
        "session_id": thread,
        "is_error": failed,
        "status": "failed" if failed else "completed",
        "result": result,
        "usage": usage or None,
        "total_cost_usd": None,
        "cost_status": "not_reported_by_provider",
        "num_turns": turns,
        "duration_ms": round(elapsed * 1000),
        "exit_code": code,
        "errors": errors,
    }


def run_directory(repo: Path, explicit: str | None) -> Path:
    if explicit:
        root = Path(explicit).expanduser().resolve()
    else:
        probe = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "--absolute-git-dir"],
            capture_output=True, text=True, check=False,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        )
        if probe.returncode:
            raise ValueError("Outside a Git repository, supply --log-dir explicitly.")
        root = Path(probe.stdout.strip()) / "agentic-dev-team/headless"
    if root.is_relative_to(PACK):
        raise ValueError("Mutable run output must be outside the installed pack.")
    directory = root / uuid.uuid4().hex
    directory.mkdir(parents=True, exist_ok=False)
    return directory


def build_command(args: argparse.Namespace, final_path: Path) -> list[str]:
    binary = args.codex_bin or shutil.which("codex")
    if not binary:
        raise ValueError("Codex CLI is unavailable. Use native in-session agents or install Codex separately.")
    cmd = [binary, "exec"]
    if args.resume:
        cmd += ["resume", args.resume]
    cmd += ["--json", "--output-last-message", str(final_path)]
    if args.model:
        if args.model.lower() in LEGACY_MODELS or args.model.lower().startswith("claude-"):
            raise ValueError("Choose a supported Codex model id, or omit --model to use your configured default.")
        cmd += ["--model", args.model]
    if args.sandbox:
        if args.resume:
            raise ValueError("Resume uses the saved session permissions; do not override its sandbox.")
        cmd += ["--sandbox", args.sandbox]
    if args.output_schema:
        schema = Path(args.output_schema).expanduser().resolve()
        json.loads(schema.read_text())
        cmd += ["--output-schema", str(schema)]
    cmd += ["-"]
    return cmd


def execute(args: argparse.Namespace) -> dict:
    repo = Path(args.repo or os.getcwd()).expanduser().resolve()
    if not repo.is_dir():
        raise ValueError("The requested repository directory does not exist.")
    if args.timeout <= 0 or args.max_output_bytes < 1024:
        raise ValueError("--timeout must be positive and --max-output-bytes at least 1024.")
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text()
    elif args.prompt is not None:
        prompt = args.prompt
    elif args.positional_prompt:
        prompt = " ".join(args.positional_prompt)
    else:
        if sys.stdin.isatty():
            raise ValueError("Provide --prompt, --prompt-file or a prompt on stdin.")
        prompt = sys.stdin.read()
    if not prompt.strip():
        raise ValueError("The prompt is empty.")
    selected_role = None
    if args.agent:
        selected_role, role = role_text(args.agent)
        prompt = "Apply this specialist role under the current task and host permissions:\n\n" + role + "\n\nTask:\n" + prompt
    contract = (
        "Use Codex native tools and respect the current user's permissions, repository guidance and sandbox. "
        "Absence of a terminal is not approval. Do not copy credentials, alter sandbox settings, "
        "or publish/merge changes unless the task authorises those actions. "
        "Report failed or unavailable checks honestly. "
        f"The Agentic Dev Team pack is at {PACK}; its workflow catalogue is assets/catalogue.json. "
        "When the task names an upstream workflow or /command, resolve it through that catalogue and read its "
        "Codex workflow reference and references/codex-runtime.md before following it. "
        "Do not call a literal Claude tool API.\n\n"
    )
    prompt = contract + prompt
    directory = run_directory(repo, args.log_dir)
    final_path = directory / "final.txt"
    command = build_command(args, final_path)
    started = time.monotonic()
    environment = dict(os.environ)
    environment["ADT_PACK_ROOT"] = str(PACK)
    environment["ADT_PROJECT_ROOT"] = str(repo)
    environment["PATH"] = str(PACK / "scripts") + os.pathsep + environment.get("PATH", "")
    # Preserve HOME, CODEX_HOME, auth, user config, rules and hook trust as supplied.
    events_path, stderr_path = directory / "events.jsonl", directory / "stderr.txt"
    timeout_error = None
    with events_path.open("w") as out_file, stderr_path.open("w") as error_file:
        proc = subprocess.Popen(
            command, cwd=repo, env=environment, stdin=subprocess.PIPE,
            stdout=out_file, stderr=error_file, text=True,
            start_new_session=(os.name == "posix"),
        )
        first = True
        try:
            while True:
                try:
                    proc.communicate(prompt if first else None, timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    first = False
                    if time.monotonic() - started >= args.timeout:
                        timeout_error = f"Codex exceeded the {args.timeout:g}s execution deadline."
                        break
                    if events_path.stat().st_size + stderr_path.stat().st_size > args.max_output_bytes:
                        timeout_error = "Codex exceeded the configured output bound."
                        break
        except KeyboardInterrupt:
            timeout_error = "Headless execution was interrupted."
        finally:
            if timeout_error and proc.poll() is None:
                if os.name == "posix":
                    os.killpg(proc.pid, signal.SIGTERM)
                else:
                    proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    if os.name == "posix":
                        os.killpg(proc.pid, signal.SIGKILL)
                    else:
                        proc.kill()
                    proc.wait()
    if events_path.stat().st_size + stderr_path.stat().st_size > args.max_output_bytes:
        timeout_error = "Codex exceeded the configured output bound."
    with events_path.open() as file:
        stdout = file.read(args.max_output_bytes)
    with stderr_path.open() as file:
        stderr = file.read(args.max_output_bytes)
    events = []
    unparsed = []
    for line in stdout.splitlines():
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                events.append(item)
            else:
                unparsed.append(line)
        except json.JSONDecodeError:
            unparsed.append(line)
    thread = args.resume
    with (directory / "records.jsonl").open("w") as file:
        for event in events:
            if event.get("type") == "thread.started":
                thread = event.get("thread_id")
            record = {
                "type": "adt.record.v1", "session_id": thread, "agent_id": thread,
                "role": selected_role, "event": event.get("type"), "timestamp": utc(),
                "cwd": str(repo), "data": event, "provenance": "codex-cli",
            }
            if args.model:
                record["model"] = args.model
            file.write(json.dumps(record) + "\n")
    output = ""
    if final_path.exists():
        with final_path.open() as file:
            output = file.read(args.max_output_bytes)
        if final_path.stat().st_size > args.max_output_bytes:
            timeout_error = "Codex exceeded the configured final-response bound."
    result = event_summary(events, output, proc.returncode, time.monotonic() - started)
    if not result["session_id"] and args.resume:
        result["session_id"] = args.resume
    result.update({
        "role": selected_role, "cwd": str(repo), "log_directory": str(directory),
        "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "unparsed_event_lines": len(unparsed),
    })
    if timeout_error:
        result.update(is_error=True, status="interrupted")
        result["errors"].append(timeout_error)
    if unparsed:
        result["warnings"] = ["Some CLI output was not structured JSON; inspect the preserved event log."]
    if args.output_schema and not result["is_error"]:
        try:
            parsed = json.loads(result["result"])
            result["structured_output"] = parsed
        except json.JSONDecodeError:
            result.update(is_error=True, status="failed")
            result["errors"].append("The requested structured result is not valid JSON.")
    (directory / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    if args.output_format == "stream-json":
        print(stdout, end="" if stdout.endswith("\n") else "\n")
    elif args.output_format == "json":
        print(json.dumps(result))
    else:
        if result["result"]:
            print(result["result"])
        if result["is_error"]:
            print(json.dumps({"status": result["status"], "errors": result["errors"], "logs": str(directory)}), file=sys.stderr)
    return result


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo")
    inputs = p.add_mutually_exclusive_group()
    inputs.add_argument("-p", "--prompt", "--print", nargs="?", const=None)
    inputs.add_argument("--prompt-file")
    p.add_argument("positional_prompt", nargs="*")
    p.add_argument("--agent")
    p.add_argument("--model")
    p.add_argument("--resume")
    p.add_argument("--timeout", type=float, default=600)
    p.add_argument("--max-output-bytes", type=int, default=20_000_000)
    p.add_argument("--sandbox", choices=["read-only", "workspace-write"])
    p.add_argument("--output-format", choices=["text", "json", "stream-json"], default="text")
    p.add_argument("--output-schema")
    p.add_argument("--log-dir")
    p.add_argument("--codex-bin", help=argparse.SUPPRESS)
    p.add_argument("--version", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    argsv = list(sys.argv[1:] if argv is None else argv)
    if argsv and argsv[0] == "run":
        argsv.pop(0)
    args = parser().parse_args(argsv)
    if args.version:
        binary = args.codex_bin or shutil.which("codex")
        if not binary:
            print("Codex CLI unavailable", file=sys.stderr)
            return 2
        return subprocess.run([binary, "--version"], check=False).returncode
    try:
        result = execute(args)
        return 1 if result["is_error"] else 0
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"is_error": True, "status": "blocked", "error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
