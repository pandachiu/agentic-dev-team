#!/usr/bin/env python3
"""Read-only Git review scope and content fingerprint; stdout contains metadata only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from datetime import datetime, timezone


class ScopeError(Exception):
    """A scope cannot be resolved or captured reliably."""


def git(repo: Path, *args: str, input_bytes: bytes | None = None,
        allow_missing: bool = False) -> bytes:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    result = subprocess.run(
        ["git", "--no-pager", "-c", "core.fsmonitor=false", "-C", str(repo), *args],
        input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
        check=False,
    )
    if result.returncode:
        if allow_missing:
            return b""
        message = result.stderr.decode("utf-8", "replace").strip()
        raise ScopeError(message or f"git {args[0]} failed ({result.returncode})")
    return result.stdout


def commit(repo: Path, ref: str, optional: bool = False) -> str | None:
    if not ref or ref.startswith("-") or "\x00" in ref:
        raise ScopeError("A revision must be a non-empty commit reference, not an option")
    value = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}",
                allow_missing=optional).strip()
    if not value:
        if optional:
            if git(repo, "rev-parse", "--verify", "--end-of-options", ref, allow_missing=True):
                raise ScopeError(f"Reference exists but is not a readable commit: {ref}")
            return None
        raise ScopeError(f"Cannot resolve commit reference: {ref}")
    return value.decode("ascii")


def parse_changes(raw: bytes) -> list[dict]:
    """Parse --raw -z without splitting filenames on whitespace or newlines."""
    fields = raw.split(b"\0")
    changes, index = [], 0
    while index < len(fields) and fields[index]:
        header = fields[index].split()
        if len(header) != 5 or not header[0].startswith(b":"):
            raise ScopeError("Unexpected Git raw-diff format")
        index += 1
        status = header[4].decode("ascii")
        path = os.fsdecode(fields[index])
        index += 1
        item = {"status": status, "path": path,
                "old_mode": header[0][1:].decode("ascii"),
                "new_mode": header[1].decode("ascii")}
        if status[0] in "RC":
            item["old_path"] = path
            item["path"] = os.fsdecode(fields[index])
            index += 1
        changes.append(item)
    return changes


def signature(info: os.stat_result) -> tuple:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def untracked_paths(repo: Path) -> list[bytes]:
    raw = git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted(path for path in raw.split(b"\0") if path)


def reject_external_filters(repo: Path) -> None:
    """A worktree diff can execute clean/process filters despite --no-ext-diff."""
    config = git(repo, "config", "--null", "--get-regexp", r"^filter\..*\.(clean|process)$",
                 allow_missing=True)
    active = set()
    for record in config.split(b"\0"):
        key, _, value = record.partition(b"\n")
        if value.strip():
            active.add(key[len(b"filter."):].rsplit(b".", 1)[0])
    if not active:
        return
    tracked = git(repo, "ls-files", "-z")
    attributes = git(repo, "check-attr", "-z", "--stdin", "filter", input_bytes=tracked).split(b"\0")
    if any(driver in active for driver in attributes[2::3]):
        raise ScopeError("Tracked files use external Git clean/process filters; worktree capture is refused "
                         "to avoid executing them. Use a committed or staged scope.")


def fingerprint_untracked(repo: Path, paths: list[bytes]) -> tuple[list[dict], dict]:
    records, signatures = [], {}
    for raw_path in paths:
        path = repo / os.fsdecode(raw_path)
        before = path.lstat()
        digest = hashlib.sha256()
        if stat.S_ISLNK(before.st_mode):
            # Hash the link itself, never the destination or its contents.
            content = os.fsencode(os.readlink(path))
            digest.update(content)
            kind, mode, size = "symlink", "120000", len(content)
        elif stat.S_ISREG(before.st_mode):
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags)
            with os.fdopen(descriptor, "rb") as stream:
                if signature(os.fstat(stream.fileno())) != signature(before):
                    raise ScopeError(f"Untracked file changed during capture: {path.name}")
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
                if signature(os.fstat(stream.fileno())) != signature(before):
                    raise ScopeError(f"Untracked file changed during capture: {path.name}")
            kind, size = "file", before.st_size
            mode = "100755" if before.st_mode & stat.S_IXUSR else "100644"
        else:
            raise ScopeError(f"Unsupported untracked file type: {os.fsdecode(raw_path)}")
        if signature(path.lstat()) != signature(before):
            raise ScopeError(f"Untracked path changed during capture: {path.name}")
        signatures[raw_path] = signature(before)
        records.append({"status": "?", "path": os.fsdecode(raw_path), "kind": kind,
                        "mode": mode, "size_bytes": size, "sha256": digest.hexdigest()})
    return records, signatures


def capture(args: argparse.Namespace) -> dict:
    location = Path(args.repo).resolve()
    repo = Path(os.fsdecode(git(location, "rev-parse", "--show-toplevel").removesuffix(b"\n")))
    repository_head = commit(repo, "HEAD", optional=True)
    empty_tree = git(repo, "hash-object", "-t", "tree", "--stdin", input_bytes=b"").strip().decode()
    mode = "base" if args.base is not None else "commit" if args.commit is not None else "staged" if args.staged else "worktree"
    include_untracked = args.worktree or args.include_worktree
    local_diff = args.staged or include_untracked
    if local_diff and git(repo, "ls-files", "--unmerged", "-z"):
        raise ScopeError("Resolve unmerged index entries before reviewing staged/worktree changes")
    if include_untracked:
        reject_external_filters(repo)
    head, base, merge_base = repository_head, None, None
    if mode == "base":
        if head is None:
            raise ScopeError("--base requires a committed HEAD")
        base = commit(repo, args.base)
        bases = git(repo, "merge-base", "--all", base, head, allow_missing=True).splitlines()
        if not bases:
            raise ScopeError("No merge base could be resolved between the selected base and HEAD")
        if len(bases) != 1:
            raise ScopeError("Multiple merge bases found; choose an explicit unambiguous base")
        merge_base = bases[0].decode("ascii")
        diff_base = merge_base
        revisions = [diff_base] if args.include_worktree else [diff_base, head]
    elif mode == "commit":
        head = commit(repo, args.commit)
        parents = git(repo, "rev-list", "--parents", "-n", "1", head).split()
        base = parents[1].decode("ascii") if len(parents) > 1 else None
        diff_base = base or empty_tree
        revisions = [diff_base, head]
    else:
        base = repository_head
        diff_base = base or empty_tree
        revisions = (["--cached"] if args.staged else []) + [diff_base]
    options = ["diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-relative",
               "--find-renames=50%", "--diff-algorithm=myers", "--no-indent-heuristic",
               "--unified=3", "--inter-hunk-context=0", "--src-prefix=a/", "--dst-prefix=b/",
               "--ignore-submodules=none", "--submodule=short"]
    patch_args = options + ["--patch", "--binary", "--full-index"] + revisions + ["--"]
    patch = git(repo, *patch_args)
    changes = parse_changes(git(repo, *(options + ["--raw", "--no-abbrev", "-z"] + revisions + ["--"])))
    paths = untracked_paths(repo) if include_untracked else []
    untracked, signatures = fingerprint_untracked(repo, paths)
    if patch != git(repo, *patch_args):
        raise ScopeError("Selected diff changed during capture; rerun once the worktree is stable")
    if local_diff and repository_head != commit(repo, "HEAD", optional=True):
        raise ScopeError("HEAD changed during capture; rerun once the worktree is stable")
    if include_untracked:
        if paths != untracked_paths(repo):
            raise ScopeError("Untracked path set changed during capture; rerun")
        for raw_path, before in signatures.items():
            if signature((repo / os.fsdecode(raw_path)).lstat()) != before:
                raise ScopeError("An untracked file changed during capture; rerun")
    limitations = []
    if any("160000" in (item["old_mode"], item["new_mode"]) for item in changes):
        limitations.append("Submodule contents are not traversed; only gitlink pointers/dirty markers are captured")
    selection = {
        "mode": mode, "include_worktree": bool(args.include_worktree),
        "base_sha": base, "head_sha": head, "merge_base_sha": merge_base,
        "diff_base": diff_base, "diff_base_kind": "commit" if base else "empty_tree",
        "tracked_diff_sha256": hashlib.sha256(patch).hexdigest(),
        "changes": changes, "untracked": untracked,
        "coverage": {"complete": not limitations, "limitations": limitations},
    }
    encoded = json.dumps(selection, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
    result = {
        "schema_version": 1, "repo": str(repo),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "requested_ref": args.base or args.commit,
        **selection, "snapshot_sha256": hashlib.sha256(encoded).hexdigest(),
        "excluded": (["Unstaged changes", "Untracked files"] if args.staged else
                     ["Staged changes", "Unstaged changes", "Untracked files"] if not include_untracked else []),
        "warnings": ["References are local snapshots; no fetch was performed and remote-tracking refs may be stale."],
    }
    if mode == "commit":
        result["warnings"].append("A merge commit is compared with its first parent; a root commit with the empty tree.")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Rerun with the same arguments after review and compare snapshot_sha256. "
        "Time and excluded changes do not affect it. No files are written or fetched."))
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--base", metavar="REF", help="Review merge-base(REF, HEAD) to HEAD")
    group.add_argument("--commit", metavar="REF", help="Review one commit against its first parent")
    group.add_argument("--worktree", action="store_true", help="Review HEAD to final tracked worktree, plus untracked files")
    group.add_argument("--staged", action="store_true", help="Review only the index against HEAD")
    parser.add_argument("--include-worktree", action="store_true", help="With --base only: include final tracked worktree and untracked files")
    parser.add_argument("--repo", default=".", metavar="PATH", help="Repository or directory inside it (default: current directory)")
    args = parser.parse_args(argv)
    if args.include_worktree and args.base is None:
        parser.error("--include-worktree is valid only with --base")
    try:
        print(json.dumps(capture(args), indent=2, ensure_ascii=True))
        return 0
    except (ScopeError, OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
