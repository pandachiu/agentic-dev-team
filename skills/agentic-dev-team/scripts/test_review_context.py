"""Scope tests use temporary repositories; they never access the user's repository."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HELPER = Path(__file__).with_name("review_context.py")


class ReviewContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="dev-review-test-")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Review Test")
        self.git("config", "user.email", "review@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.write("tracked.txt", "initial\n")
        self.git("add", ".")
        self.git("commit", "-qm", "root")
        self.root = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True, stderr=subprocess.PIPE)

    def write(self, path, content):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def run_scope(self, *args, success=True):
        run = subprocess.run([sys.executable, str(HELPER), "--repo", str(self.repo), *args],
                             text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if success:
            self.assertEqual(run.returncode, 0, run.stderr)
            return json.loads(run.stdout)
        self.assertNotEqual(run.returncode, 0)
        return run

    @staticmethod
    def paths(result):
        return {item["path"] for item in result["changes"] + result["untracked"]}

    def test_branch_scope_excludes_dirty_until_explicitly_included(self):
        self.git("checkout", "-qb", "feature")
        self.write("feature.txt", "committed\n")
        self.git("add", ".")
        self.git("commit", "-qm", "feature")
        clean = self.run_scope("--base", "main")
        self.write("tracked.txt", "dirty\n")
        self.write("new.txt", "untracked\n")
        branch = self.run_scope("--base", "main")
        self.assertEqual(self.paths(branch), {"feature.txt"})
        self.assertEqual(clean["snapshot_sha256"], branch["snapshot_sha256"])
        full = self.run_scope("--base", "main", "--include-worktree")
        self.assertEqual(self.paths(full), {"feature.txt", "tracked.txt", "new.txt"})
        self.assertEqual(branch["merge_base_sha"], self.root)

    def test_staged_only_ignores_later_worktree_edits_and_untracked(self):
        self.write("tracked.txt", "staged\n")
        self.git("add", "tracked.txt")
        before = self.run_scope("--staged")
        self.write("tracked.txt", "unstaged\n")
        self.write("new.txt", "untracked\n")
        after = self.run_scope("--staged")
        self.assertEqual(before["snapshot_sha256"], after["snapshot_sha256"])
        self.assertEqual(self.paths(after), {"tracked.txt"})
        self.assertNotEqual(after["tracked_diff_sha256"], self.run_scope("--worktree")["tracked_diff_sha256"])

    def test_untracked_bytes_change_hash_without_printing_content(self):
        self.write("secret name.txt", "unique-untracked-content-A")
        first = self.run_scope("--worktree")
        self.write("secret name.txt", "unique-untracked-content-B")
        second = self.run_scope("--worktree")
        self.assertNotEqual(first["snapshot_sha256"], second["snapshot_sha256"])
        self.assertNotIn("unique-untracked", json.dumps(second))

    def test_rename_and_deletion_with_spaces(self):
        self.write("old name.txt", "same contents\n")
        self.git("add", ".")
        self.git("commit", "-qm", "add spaced file")
        self.git("mv", "old name.txt", "new name.txt")
        self.git("rm", "tracked.txt")
        result = self.run_scope("--staged")
        renamed = next(item for item in result["changes"] if item["status"].startswith("R"))
        self.assertEqual((renamed["old_path"], renamed["path"]), ("old name.txt", "new name.txt"))
        self.assertTrue(any(item["status"] == "D" and item["path"] == "tracked.txt" for item in result["changes"]))

    def test_root_commit_uses_empty_tree(self):
        result = self.run_scope("--commit", self.root)
        self.assertEqual(result["head_sha"], self.root)
        self.assertIsNone(result["base_sha"])
        self.assertEqual(result["diff_base_kind"], "empty_tree")
        self.assertEqual(result["changes"][0]["status"], "A")

    def test_invalid_reference_and_option_like_reference_fail(self):
        self.run_scope("--base", "does-not-exist", success=False)
        self.run_scope("--base", "", success=False)
        self.run_scope("--commit=--help", success=False)
        self.run_scope("--staged", "--include-worktree", success=False)

    def test_gitignored_files_do_not_affect_scope(self):
        self.write(".gitignore", "ignored/\n")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "ignore output")
        before = self.run_scope("--worktree")
        self.write("ignored/secrets.txt", "not included")
        after = self.run_scope("--worktree")
        self.assertEqual(before["snapshot_sha256"], after["snapshot_sha256"])
        self.assertNotIn("ignored/secrets.txt", self.paths(after))

    @unittest.skipUnless(hasattr(os, "symlink"), "symlinks unavailable")
    def test_untracked_symlink_hashes_link_without_following(self):
        self.write("target.txt", "target A")
        self.write(".gitignore", "target.txt\n")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "ignore target")
        (self.repo / "link with space").symlink_to("target.txt")
        first = self.run_scope("--worktree")
        self.write("target.txt", "target B")
        second = self.run_scope("--worktree")
        self.assertEqual(first["snapshot_sha256"], second["snapshot_sha256"])
        self.assertEqual(first["untracked"][0]["kind"], "symlink")
        (self.repo / "link with space").unlink()
        (self.repo / "link with space").symlink_to("missing-target")
        third = self.run_scope("--worktree")
        self.assertNotEqual(second["snapshot_sha256"], third["snapshot_sha256"])

    def test_binary_changes_are_fingerprinted(self):
        target = self.repo / "binary.dat"
        target.write_bytes(b"\x00first")
        self.git("add", ".")
        self.git("commit", "-qm", "binary")
        target.write_bytes(b"\x00other")
        first = self.run_scope("--worktree")
        target.write_bytes(b"\x00third")
        second = self.run_scope("--worktree")
        self.assertNotEqual(first["snapshot_sha256"], second["snapshot_sha256"])
        self.assertEqual(self.paths(second), {"binary.dat"})

    def test_multiple_merge_bases_are_rejected(self):
        tree = self.git("rev-parse", "HEAD^{tree}").strip()
        first = self.git("commit-tree", tree, "-p", self.root, "-m", "first").strip()
        second = self.git("commit-tree", tree, "-p", self.root, "-m", "second").strip()
        left = self.git("commit-tree", tree, "-p", first, "-p", second, "-m", "left").strip()
        right = self.git("commit-tree", tree, "-p", second, "-p", first, "-m", "right").strip()
        self.git("update-ref", "refs/heads/ambiguous", left)
        self.git("update-ref", "refs/heads/main", right)
        result = self.run_scope("--base", "ambiguous", success=False)
        self.assertIn("Multiple merge bases", result.stderr)

    def test_capture_does_not_mutate_index(self):
        index = self.repo / ".git" / "index"
        self.write("tracked.txt", "changed\n")
        before = (index.read_bytes(), index.stat().st_mtime_ns)
        self.run_scope("--worktree")
        self.assertEqual(before, (index.read_bytes(), index.stat().st_mtime_ns))

    def test_worktree_does_not_execute_external_clean_filters(self):
        self.write(".gitattributes", "tracked.txt filter=unsafe\n")
        self.git("add", ".gitattributes")
        self.git("commit", "-qm", "declare filter")
        self.git("config", "filter.unsafe.clean", "touch filter-ran; cat")
        self.write("tracked.txt", "changed\n")
        result = self.run_scope("--worktree", success=False)
        self.assertIn("external Git clean/process filters", result.stderr)
        self.run_scope("--staged")
        self.assertFalse((self.repo / "filter-ran").exists())


if __name__ == "__main__":
    unittest.main()
