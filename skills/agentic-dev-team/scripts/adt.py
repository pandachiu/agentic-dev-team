#!/usr/bin/env python3
"""Discover and run the reusable Agentic Dev Team pack without hidden host assumptions."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

PACK = Path(__file__).resolve().parents[1]
VERSION = "0.8.3"
NAMESPACES = ("dev-team", "security-assessment", "marketplace-dev")


def read_catalogue() -> dict:
    return json.loads((PACK / "assets/catalogue.json").read_text())


def locate(selector: str, role: bool = False) -> dict:
    items = read_catalogue()["roles" if role else "workflows"]
    exact = [x for x in items if x["id"] == selector]
    if not exact and ":" not in selector:
        exact = [x for x in items if x["id"] == "dev-team:" + selector]
    if not exact:
        exact = [x for x in items if x["name"] == selector]
    if len(exact) != 1:
        raise ValueError(f"Unknown or ambiguous {'role' if role else 'workflow'}: {selector}. Use a namespaced catalogue id.")
    return exact[0]


def safe_child(base: Path, value: str) -> Path:
    path = (base / value).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError("The selected resource escapes its permitted root.")
    return path


def print_json(value) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


def list_items(args) -> None:
    items = read_catalogue()["roles" if args.roles else "workflows"]
    if args.namespace:
        items = [x for x in items if x["namespace"] == args.namespace]
    if args.query:
        query = args.query.casefold()
        items = [x for x in items if query in (x["id"] + " " + x.get("description", "")).casefold()]
    if args.json:
        print_json(items)
    else:
        for item in items:
            print(f'{item["id"]}\t{item.get("description", "").strip()}')


def show(args) -> None:
    item = locate(args.selector, args.role)
    path = safe_child(PACK, item["path"])
    if args.json:
        print_json({**item, "absolute_path": str(path), "content": path.read_text()})
    else:
        print(path.read_text())


def helper(args) -> int:
    root = PACK / "assets/plugins" / args.namespace
    script = safe_child(root, args.script)
    if not script.is_file():
        raise ValueError(f"Helper does not exist: {args.namespace}/{args.script}")
    repo = Path(args.repo or os.getcwd()).expanduser().resolve()
    if not repo.is_dir():
        raise ValueError("Repository directory does not exist.")
    suffix = script.suffix
    interpreter = {".py": sys.executable, ".sh": shutil.which("bash"), ".js": shutil.which("node"), ".mjs": shutil.which("node")}.get(suffix)
    if not interpreter:
        raise ValueError("This helper needs an unavailable interpreter or an unsupported file type.")
    tail = args.args
    if tail and tail[0] == "--":
        tail = tail[1:]
    environment = {
        **os.environ,
        "ADT_PACK_ROOT": str(PACK),
        "ADT_COMPONENT_ROOT": str(root),
        "ADT_PROJECT_ROOT": str(repo),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PATH": str(PACK / "scripts") + os.pathsep + os.environ.get("PATH", ""),
    }
    return subprocess.run([interpreter, str(script), *tail], cwd=repo, env=environment, check=False).returncode


def doctor(args) -> None:
    tools = [
        "git", "codex", "gh", "jq", "node", "npm", "pnpm", "yarn", "php", "composer",
        "python3", "pytest", "dotnet", "java", "mvn", "semgrep", "gitleaks", "trivy",
        "hadolint", "actionlint", "grype", "docker", "pandoc", "mutmut", "playwright",
    ]
    repo = Path(args.repo or os.getcwd()).expanduser().resolve()
    cat = read_catalogue()
    broken = [x["path"] for x in cat["workflows"] + cat["roles"] if not safe_child(PACK, x["path"]).is_file()]
    print_json({
        "pack_version": VERSION, "python": sys.version.split()[0], "repository": str(repo),
        "workflows": len(cat["workflows"]), "roles": len(cat["roles"]),
        "missing_resources": broken, "tools": {name: shutil.which(name) for name in tools},
        "hooks": {
            "installation": "not_inspected",
            "trust": "not_inspected",
            "note": "Bundled command hooks require supported local desktop/CLI installation and host trust. Saved skills do not install hooks.",
        },
        "checks": "Read-only availability inspection; no workflow checks or model calls were executed.",
    })


def yaml_frontmatter(text: str) -> dict:
    if not text.startswith("---\n"):
        raise ValueError("Missing YAML frontmatter.")
    head = text.split("\n---", 1)[0][4:]
    # Required fields are emitted on one line by this package. Multiline metadata
    # in a third-party skill is flagged for manual validation, never guessed.
    values = {}
    for key in ("name", "description"):
        match = re.search(r"^" + key + r":\s*(.+)$", head, re.MULTILINE)
        if not match or match.group(1).strip() in {"|", ">"}:
            raise ValueError(f"Missing or multiline {key}; use a YAML-aware validator for this file.")
        values[key] = match.group(1).strip().strip("'\"")
    return values


def audit(args) -> int:
    root = Path(args.path).expanduser().resolve()
    issues = []
    examined = []
    candidates = [root] if root.is_file() else sorted(root.rglob("SKILL.md"))
    manifests = [root] if root.name == "plugin.json" else [p for p in root.rglob("plugin.json") if "node_modules" not in p.parts]
    for path in candidates:
        if path.name != "SKILL.md":
            continue
        examined.append(str(path))
        try:
            meta = yaml_frontmatter(path.read_text())
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", meta["name"]):
                issues.append({"path": str(path), "message": "Skill name must use lowercase kebab-case."})
        except (OSError, ValueError) as exc:
            issues.append({"path": str(path), "message": str(exc)})
    for path in manifests:
        if path.name != "plugin.json":
            continue
        examined.append(str(path))
        try:
            manifest = json.loads(path.read_text())
            if not isinstance(manifest, dict) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(manifest.get("name", ""))):
                raise ValueError("Plugin manifest requires a lowercase kebab-case name.")
            if "version" in manifest and not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?", str(manifest["version"])):
                raise ValueError("Plugin version is not a semantic version.")
            ext = manifest.get("extensions", {}).get("com.openai", {})
            for key in ("hooks", "onboardingSkill", "apps"):
                if key in ext and not safe_child(path.parent, ext[key]).exists():
                    issues.append({"path": str(path), "message": f"Missing {key} resource: {ext[key]}"})
        except (OSError, ValueError, TypeError) as exc:
            issues.append({"path": str(path), "message": str(exc)})
    agents = [root] if root.suffix == ".toml" else [p for p in root.rglob("*.toml") if p.parent.name == "agents"]
    for path in agents:
        examined.append(str(path))
        try:
            try:
                import tomllib
            except ImportError:
                issues.append({"path": str(path), "message": "Agent TOML parsing needs Python 3.11+ or manual validation."})
                continue
            agent = tomllib.loads(path.read_text())
            for key in ("name", "description", "developer_instructions"):
                if not isinstance(agent.get(key), str) or not agent[key].strip():
                    raise ValueError(f"Agent TOML requires non-empty {key}.")
        except (OSError, ValueError) as exc:
            issues.append({"path": str(path), "message": str(exc)})
    if not examined:
        issues.append({"path": str(root), "message": "No plugin manifest, skill or agent TOML found."})
    print_json({"status": "issues" if issues else "passed", "examined": examined, "issues": issues,
                "coverage": "Structural checks only; not runtime, security or public-directory certification."})
    return 1 if issues else 0


def validate_name(name: str) -> None:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError("Use a lowercase kebab-case name.")


def scaffold(args) -> None:
    validate_name(args.name)
    destination = Path(args.destination).expanduser().resolve()
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Destination is not empty; choose a new directory to preserve existing files.")
    destination.mkdir(parents=True, exist_ok=True)
    if args.command == "scaffold-marketplace":
        path = destination / ".agents/plugins/marketplace.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"name": args.name, "plugins": []}, indent=2) + "\n")
    else:
        path = destination / "plugin.json"
        path.write_text(json.dumps({
            "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
            "name": args.name, "version": "0.1.0", "description": "Reusable workflow package",
        }, indent=2) + "\n")
        (destination / "skills").mkdir()
    print_json({"created": str(destination), "manifest": str(path)})


def export_agents(args) -> int:
    """Backward-compatible export alias using v0.5's safe managed registrar."""
    from adt_agents import main as agent_main
    return agent_main(["register", "--destination", args.destination, "--preset", "all", "--apply"])


def fetch_fixtures(args) -> int:
    source = read_catalogue()["source"]
    commit = source["commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("The source lock is not an exact Git commit.")
    destination = Path(args.destination).expanduser().resolve()
    if destination.exists():
        raise ValueError("Choose a new destination; an existing checkout will not be changed.")
    destination.mkdir(parents=True)
    repository = source["repository"]
    if not repository.startswith("https://github.com/"):
        raise ValueError("Review the source lock before fetching from a different host.")
    commands = [
        ["git", "init", "-q", str(destination)],
        ["git", "-C", str(destination), "remote", "add", "origin", repository],
        ["git", "-C", str(destination), "fetch", "--depth", "1", "origin", commit],
        ["git", "-C", str(destination), "checkout", "--detach", "FETCH_HEAD"],
    ]
    for command in commands:
        result = subprocess.run(command, check=False)
        if result.returncode:
            print_json({"status": "incomplete", "destination": str(destination), "failed_command": command})
            return result.returncode
    actual = subprocess.check_output(["git", "-C", str(destination), "rev-parse", "HEAD"], text=True).strip()
    if actual != commit:
        raise ValueError("Downloaded checkout does not match the locked source.")
    print_json({"status": "downloaded", "destination": str(destination), "commit": actual,
                "note": "Source and fixtures only. No source scripts, dependencies or model evaluations were executed."})
    return 0


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="List all retained workflows or specialist roles")
    listing.add_argument("--namespace", choices=NAMESPACES)
    listing.add_argument("--roles", action="store_true")
    listing.add_argument("--query")
    listing.add_argument("--json", action="store_true")
    listing.set_defaults(function=list_items)
    showing = sub.add_parser("show", help="Print an exact Codex workflow or role resource")
    showing.add_argument("selector")
    showing.add_argument("--role", action="store_true")
    showing.add_argument("--json", action="store_true")
    showing.set_defaults(function=show)
    run = sub.add_parser("run-helper", help="Run one bundled component helper with correct paths")
    run.add_argument("--repo")
    run.add_argument("namespace", choices=NAMESPACES)
    run.add_argument("script")
    run.add_argument("args", nargs=argparse.REMAINDER)
    run.set_defaults(function=helper)
    check = sub.add_parser("doctor", help="Inspect local capabilities without changing configuration")
    check.add_argument("--repo")
    check.add_argument("--json", action="store_true")
    check.set_defaults(function=doctor)
    version = sub.add_parser("version")
    version.set_defaults(function=lambda _: print_json({"version": VERSION, "upstream": read_catalogue()["source"]}))
    validation = sub.add_parser("audit", help="Check basic Codex plugin, skill and agent structure")
    validation.add_argument("path")
    validation.set_defaults(function=audit)
    for command in ("scaffold-plugin", "scaffold-marketplace"):
        item = sub.add_parser(command)
        item.add_argument("name")
        item.add_argument("destination")
        item.set_defaults(function=scaffold)
    export = sub.add_parser("export-agents", help="Legacy all-role export; use adt_agents.py for preview, safe managed upgrades and named presets")
    export.add_argument("destination")
    export.set_defaults(function=export_agents)
    fixtures = sub.add_parser("fetch-fixtures", help="Fetch the exact locked upstream source/corpus into a new directory")
    fixtures.add_argument("destination")
    fixtures.set_defaults(function=fetch_fixtures)
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        result = args.function(args)
        return result if isinstance(result, int) else 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print_json({"status": "blocked", "error": str(exc)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
