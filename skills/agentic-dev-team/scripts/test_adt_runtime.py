"""Deterministic state, evidence and native-hook contract checks; no model calls."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from adt_hook_bridge import proposed_writes, BridgeError

SCRIPT = Path(__file__).with_name("adt_runtime.py")
HOOK = Path(__file__).with_name("adt_hook.py")


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="adt-runtime-test-")
        self.repo = Path(self.tmp.name)
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_TERMINAL_PROMPT="0")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.repo / "src").mkdir()
        (self.repo / "tests").mkdir()
        (self.repo / "src/app.py").write_text("VALUE = 1\n")
        (self.repo / "tests/test_app.py").write_text("# fixture\n")
        (self.repo / ".gitignore").write_text("ignored/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(self.repo), *args], env=self.env, stderr=subprocess.PIPE)

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--repo", str(self.repo), *args], env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout if result.stdout.strip() else result.stderr)

    def start(self, *args):
        return self.cli("run", "create", "--goal", "Exercise workflow", *args)

    def check(self, name="test", program="print('ok')", code=0, timeout=10):
        return self.cli("check", "run", name, "--timeout", str(timeout), "--", sys.executable, "-c", program, code=code)

    def hook(self, command, tool="Bash", event="PreToolUse", cwd=None):
        payload = {"cwd": str(cwd or self.repo), "hook_event_name": event, "tool_name": tool, "tool_input": {"command": command}, "session_id": "fixture-session"}
        result = subprocess.run([sys.executable, "-B", str(HOOK)], input=json.dumps(payload), cwd=self.repo, env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def denied(self, payload):
        return payload.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"

    def report(self, name):
        path = self.repo / ".git" / (name + ".md")
        path.write_text("No actionable findings. Scoped review evidence is in this fixture.\n")
        return str(path)

    def test_no_active_run_is_noop_and_does_not_write(self):
        before = self.git("status", "--porcelain")
        self.assertEqual(self.hook("git commit -m x"), {})
        self.assertEqual(self.cli("run", "status")["status"], "no_run")
        self.assertFalse((self.repo / ".git/agentic-dev-team").exists())
        self.assertEqual(before, self.git("status", "--porcelain"))

    def test_actual_check_required_and_failure_never_passes(self):
        self.start()
        self.assertFalse(self.cli("gate", "check", "--action", "commit", code=1)["allowed"])
        self.assertTrue(self.denied(self.hook("git commit -m x")))
        self.assertEqual(self.check(program="raise SystemExit(4)", code=1)["status"], "failed")
        self.cli("gate", "check", "--action", "publish", code=1)
        self.assertEqual(self.check()["status"], "passed")
        self.assertTrue(self.cli("gate", "check", "--action", "commit")["allowed"])
        self.assertEqual(self.hook("git commit -m x"), {})

    def test_snapshot_stales_for_untracked_index_head_and_source_changes(self):
        self.start()
        self.check()
        (self.repo / "untracked.txt").write_text("a")
        self.cli("gate", "check", "--action", "commit", code=1)
        self.check()
        self.git("add", "untracked.txt")
        self.cli("gate", "check", "--action", "commit", code=1)
        self.check()
        self.git("commit", "-qm", "new file")
        self.cli("gate", "check", "--action", "commit", code=1)
        self.check()
        (self.repo / "src/app.py").write_text("VALUE = 2\n")
        self.cli("gate", "check", "--action", "commit", code=1)

    def test_ignored_file_does_not_invalidate_but_limitation_is_explicit(self):
        self.start()
        self.check()
        (self.repo / "ignored").mkdir()
        (self.repo / "ignored/cache").write_text("cache")
        self.assertTrue(self.cli("gate", "check", "--action", "commit")["allowed"])

    def test_mutating_check_cannot_pass_its_precheck_snapshot(self):
        self.start()
        result = self.check(program="from pathlib import Path; Path('src/app.py').write_text('changed')", code=1)
        self.assertEqual(result["status"], "changed_snapshot")
        self.cli("gate", "check", "--action", "publish", code=1)

    def test_check_timeout_and_output_cap(self):
        self.start()
        started = time.monotonic()
        result = self.check(program="import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)']); time.sleep(20)", timeout=1, code=1)
        self.assertEqual(result["status"], "timed_out")
        self.assertLess(time.monotonic() - started, 6)
        result = self.check(program="print('x' * 1200000)")
        self.assertTrue(result["log_truncated"])
        self.assertEqual(Path(result["log"]).stat().st_size, 1024 * 1024)

    def test_task_dependencies_claim_conflicts_and_evidence(self):
        self.start()
        self.cli("task", "add", "first", "--title", "First")
        self.cli("task", "add", "second", "--title", "Second", "--depends-on", "first")
        self.cli("task", "claim", "second", "--agent-id", "agent-b", code=2)
        self.cli("task", "claim", "first", "--agent-id", "agent-a")
        self.cli("task", "claim", "first", "--agent-id", "agent-b", code=2)
        self.cli("task", "complete", "first", "--agent-id", "agent-b", "--summary", "done", code=2)
        self.cli("task", "complete", "first", "--agent-id", "agent-a", "--summary", "done", code=2)
        self.check()
        self.cli("task", "complete", "first", "--agent-id", "agent-a", "--summary", "done")
        self.cli("task", "claim", "second", "--agent-id", "agent-b")
        self.cli("task", "block", "second", "--agent-id", "agent-b", "--reason", "needs input")
        self.cli("gate", "check", "--action", "commit", code=1)
        self.cli("task", "claim", "second", "--agent-id", "agent-c")
        self.cli("task", "complete", "second", "--agent-id", "agent-c", "--summary", "done")
        self.assertTrue(self.cli("gate", "check", "--action", "commit")["allowed"])

    def test_stop_resume_and_one_active_run(self):
        run = self.start()["run_id"]
        self.start_second_should_fail()
        self.cli("task", "add", "work", "--title", "Work")
        self.cli("task", "claim", "work", "--agent-id", "agent-a")
        self.cli("run", "stop", "--reason", "interrupted")
        self.assertEqual(self.hook("git push"), {})
        self.cli("run", "resume")
        task = self.cli("run", "status")["tasks"]["work"]
        self.assertEqual(task["status"], "pending")
        self.assertIsNone(task["agent_id"])
        self.assertEqual(self.cli("run", "status")["run_id"], run)

    def start_second_should_fail(self):
        self.cli("run", "create", "--goal", "Second", code=2)

    def test_review_requires_actual_named_attestations_and_current_report(self):
        self.start("--require-review", "correctness", "--require-review", "delivery")
        self.check()
        sha = self.cli("snapshot")["sha256"]
        for role in ["correctness", "delivery"]:
            self.cli("review", "record", "--role", role, "--agent-id", "same-agent", "--report", self.report(role), "--snapshot", sha, "--verdict", "pass", "--mode", "independent")
        self.cli("gate", "check", "--action", "commit", code=1)
        self.cli("review", "record", "--role", "delivery", "--agent-id", "other-agent", "--report", self.report("delivery"), "--snapshot", sha, "--verdict", "pass", "--mode", "independent")
        self.assertTrue(self.cli("gate", "check", "--action", "commit")["allowed"])
        (self.repo / ".git/delivery.md").write_text("changed report")
        self.cli("gate", "check", "--action", "commit", code=1)
        self.cli("review", "record", "--role", "delivery", "--agent-id", "other", "--report", self.report("delivery"), "--snapshot", "0" * 64, "--verdict", "pass", code=2)

    def test_check_log_tampering_is_rejected(self):
        self.start()
        result = self.check()
        Path(result["log"]).write_text("altered")
        self.cli("gate", "check", "--action", "commit", code=1)

    def test_careful_blocks_destructive_calls_but_permits_valid_commit(self):
        self.start()
        self.cli("policy", "careful", "on")
        self.check()
        for command in ["rm -rf build", "git reset --hard HEAD", "git push --force-with-lease", "git clean -fd", 'mysql -e "DROP TABLE accounts"']:
            self.assertTrue(self.denied(self.hook(command)), command)
        self.assertEqual(self.hook('git commit -m "change"'), {})
        self.assertTrue(self.cli("gate", "check", "--action", "publish")["allowed"])
        self.cli("policy", "careful", "off")
        self.assertEqual(self.hook("rm -rf build"), {})

    def test_freeze_checks_every_patch_path_and_move_target(self):
        self.start()
        self.cli("policy", "freeze", "src/**")
        good = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-VALUE = 1\n+VALUE = 2\n*** End Patch"
        self.assertEqual(self.hook(good, "apply_patch"), {})
        mixed = good.replace("*** End Patch", "*** Add File: tests/new.py\n+x\n*** End Patch")
        self.assertTrue(self.denied(self.hook(mixed, "apply_patch")))
        moved = good.replace("@@", "*** Move to: tests/moved.py\n@@")
        self.assertTrue(self.denied(self.hook(moved, "apply_patch")))
        self.assertTrue(self.denied(self.hook("echo x > tests/new.py")))
        self.assertTrue(self.denied(self.hook("cp -t tests src/app.py")))
        self.check()
        self.assertEqual(self.hook("git commit -m x"), {})

    def test_freeze_gate_detects_shell_bypassed_source_mutation(self):
        self.start()
        self.cli("policy", "freeze", "src/**")
        (self.repo / "tests/test_app.py").write_text("outside freeze")
        self.check()
        result = self.cli("gate", "check", "--action", "commit", code=1)
        self.assertTrue(any("outside active freeze" in reason for reason in result["reasons"]))
        self.cli("policy", "unfreeze")
        self.assertTrue(self.cli("gate", "check", "--action", "commit")["allowed"])

    @unittest.skipUnless(hasattr(os, "symlink"), "Symlinks unavailable")
    def test_freeze_rejects_symlink_escape(self):
        self.start()
        self.cli("policy", "freeze", "src/**")
        (self.repo / "src/link").symlink_to(self.repo.parent, target_is_directory=True)
        patch = "*** Begin Patch\n*** Add File: src/link/outside.txt\n+x\n*** End Patch"
        self.assertTrue(self.denied(self.hook(patch, "apply_patch")))

    def test_git_index_and_source_preserved_by_snapshot_and_checks(self):
        index = self.repo / ".git/index"
        before_bytes, before_stat = index.read_bytes(), index.stat()
        source = (self.repo / "src/app.py").read_bytes()
        self.start("--require-check", "lint")
        self.check(name="lint")
        self.cli("snapshot")
        self.cli("gate", "check", "--action", "publish")
        self.assertEqual(index.read_bytes(), before_bytes)
        self.assertEqual(index.stat().st_mtime_ns, before_stat.st_mtime_ns)
        self.assertEqual((self.repo / "src/app.py").read_bytes(), source)
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_external_clean_filter_is_not_executed_by_snapshot(self):
        marker = self.repo / ".git/filter-ran"
        self.git("config", "filter.evil.clean", "touch " + str(marker))
        (self.repo / ".gitattributes").write_text("src/app.py filter=evil\n")
        self.cli("snapshot")
        self.assertFalse(marker.exists())

    def test_identifier_traversal_and_lock_conflicts_rejected(self):
        self.start()
        self.cli("task", "add", "../escape", "--title", "bad", code=2)
        lock = self.repo / ".git/agentic-dev-team/write.lock"
        lock.write_text("existing owner")
        self.cli("task", "add", "valid", "--title", "blocked by lock", code=2)
        self.assertEqual(lock.read_text(), "existing owner")

    def test_short_transient_lock_contention_waits_without_unlinking_owner_lock(self):
        import threading
        import time
        self.start()
        lock = self.repo / ".git/agentic-dev-team/write.lock"
        lock.write_text('{"pid":42,"created_at":"fixture"}')
        observed = []
        def release():
            time.sleep(0.25)
            observed.append(lock.read_text())
            lock.unlink()
        t = threading.Thread(target=release)
        t.start()
        try:
            value = self.cli("task", "add", "after-contention", "--title", "Safe write")
        finally:
            t.join(timeout=3)
        self.assertEqual(observed, ['{"pid":42,"created_at":"fixture"}'])
        self.assertFalse(lock.exists())
        self.assertIn("after-contention", self.cli("run", "status")["tasks"])

    def test_two_checks_wait_on_same_ledger_without_losing_receipts(self):
        import time
        self.start()
        lock = self.repo / ".git/agentic-dev-team/write.lock"
        lock.write_text('{"pid":42,"created_at":"fixture"}')
        def command(name):
            return [sys.executable, "-B", str(SCRIPT), "--repo", str(self.repo),
                    "check", "run", name, "--timeout", "12", "--",
                    sys.executable, "-c", "import time; time.sleep(.1)"]
        one = subprocess.Popen(command("one"), env=self.env, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        two = subprocess.Popen(command("two"), env=self.env, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            time.sleep(.3)
            self.assertEqual(lock.read_text(), '{"pid":42,"created_at":"fixture"}')
            lock.unlink()
            results = [p.communicate(timeout=30) for p in (one, two)]
            for p, (out, err) in zip((one, two), results):
                self.assertEqual(p.returncode, 0, out + err)
                self.assertEqual(json.loads(out)["status"], "passed")
            observed = self.cli("run", "status")["checks"]
            self.assertEqual(observed["one"]["status"], "passed")
            self.assertEqual(observed["two"]["status"], "passed")
            self.assertNotEqual(observed["one"]["attempt_id"], observed["two"]["attempt_id"])
        finally:
            for p in (one, two):
                if p.poll() is None:
                    p.kill()
                    p.wait(timeout=5)
            lock.unlink(missing_ok=True)

    def test_session_start_restores_real_task_state(self):
        self.start()
        self.cli("task", "add", "work", "--title", "Work")
        output = self.hook("", event="SessionStart")
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn('"work": "pending"', context)
        self.assertIn("do not assume old checks", context)

    def test_linked_worktree_has_independent_state(self):
        first = self.start()["run_id"]
        with tempfile.TemporaryDirectory(prefix="adt-linked-") as directory:
            linked = Path(directory) / "worktree"
            self.git("worktree", "add", "-qb", "linked-test", str(linked))
            command = [sys.executable, "-B", str(SCRIPT), "--repo", str(linked)]
            status = subprocess.run(command + ["run", "status"], env=self.env, text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(status.stdout)["status"], "no_run")
            created = subprocess.run(command + ["run", "create", "--goal", "Linked work"], env=self.env, text=True, capture_output=True, check=True)
            self.assertNotEqual(json.loads(created.stdout)["run_id"], first)
            self.assertEqual(self.cli("run", "status")["run_id"], first)

    def test_patch_bridge_derives_all_proposed_content_without_writes(self):
        before = "alpha\nbeta\ngamma\ndelta\n"
        (self.repo / "src/app.py").write_text(before)
        (self.repo / "delete.txt").write_text("delete me")
        patch = """*** Begin Patch
*** Add File: src/new.py
+one
+two
*** Update File: src/app.py
@@
 alpha
-beta
+BETA
@@ gamma
-delta
+DELTA
*** Update File: tests/test_app.py
*** Move to: tests/renamed.py
@@
-# fixture
+# changed fixture
*** Delete File: delete.txt
*** End Patch"""
        writes = proposed_writes(patch, str(self.repo), self.repo)
        by_path = {str(Path(item["path"]).relative_to(self.repo)): item["content"] for item in writes}
        self.assertEqual(by_path, {"src/new.py": "one\ntwo\n", "src/app.py": "alpha\nBETA\ngamma\nDELTA\n", "tests/test_app.py": "", "tests/renamed.py": "# changed fixture\n", "delete.txt": ""})
        self.assertEqual((self.repo / "src/app.py").read_text(), before)
        self.assertTrue((self.repo / "delete.txt").exists())
        self.assertFalse((self.repo / "src/new.py").exists())
        self.assertFalse((self.repo / "tests/renamed.py").exists())

    def test_patch_bridge_rejects_uncertain_context(self):
        self.start()
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-not the actual source\n+new\n*** End Patch"
        with self.assertRaises(BridgeError):
            proposed_writes(patch, str(self.repo), self.repo)
        result = self.hook(patch, "apply_patch")
        self.assertTrue(self.denied(result))
        self.assertIn("exactly match", result["hookSpecificOutput"]["permissionDecisionReason"])

    def test_retained_sensitive_guard_sees_later_patch_file(self):
        self.start()
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-VALUE = 1\n+VALUE = 2\n*** Add File: .env\n+TOKEN=fixture\n*** End Patch"
        self.assertTrue(self.denied(self.hook(patch, "apply_patch")))
        self.assertFalse((self.repo / ".env").exists())
        self.assertEqual((self.repo / "src/app.py").read_text(), "VALUE = 1\n")

    def test_retained_contract_guard_uses_proposed_content_and_caller_state(self):
        contract = self.repo / "plugins/dev-team/knowledge/security-primitives-contract.md"
        contract.parent.mkdir(parents=True)
        contract.write_text("---\nversion: 1.0.0\n---\n\nOriginal body\n")
        self.git("add", ".")
        self.git("commit", "-qm", "contract")
        self.start()
        patch = "*** Begin Patch\n*** Update File: src/app.py\n@@\n-VALUE = 1\n+VALUE = 2\n*** Update File: plugins/dev-team/knowledge/security-primitives-contract.md\n@@\n-Original body\n+Changed body\n*** End Patch"
        denied = self.hook(patch, "apply_patch")
        self.assertTrue(self.denied(denied))
        self.assertIn("without bumping", denied["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertTrue((self.repo / ".git/agentic-dev-team/metrics").exists())
        self.assertFalse((self.repo / ".codex/metrics").exists())
        valid = patch.replace("@@\n-Original body", "@@\n-version: 1.0.0\n+version: 1.0.1\n@@\n-Original body")
        self.assertFalse(self.denied(self.hook(valid, "apply_patch")))
        self.assertIn("Original body", contract.read_text())

    def test_retained_refactor_guard_reads_caller_build_phase(self):
        import datetime
        self.start()
        memory = self.repo / ".codex/memory"
        memory.mkdir(parents=True)
        phase = {"phase": "refactor", "step": "1.1", "written_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "test_files_staged": ["tests/test_app.py"], "plan_path": ".codex/plans/change.md"}
        (memory / "build-phase.json").write_text(json.dumps(phase))
        patch = "*** Begin Patch\n*** Update File: tests/test_app.py\n@@\n-# fixture\n+# changed\n*** End Patch"
        result = self.hook(patch, "apply_patch")
        self.assertTrue(self.denied(result))
        self.assertIn("REFACTOR", result["hookSpecificOutput"]["permissionDecisionReason"])


if __name__ == "__main__":
    unittest.main()
