"""Offline regression tests for opt-in native Codex agent registration/dispatch plans."""
from __future__ import annotations
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

import adt_agents as a


class NativeAgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / "agents"

    def call(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = a.main(list(args))
        return status, json.loads(output.getvalue())

    def repo(self):
        repo = self.root / "repo"
        repo.mkdir(exist_ok=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Fixture"], check=True)
        (repo / "README.md").write_text("baseline\n")
        subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-qm", "base"], check=True)
        base = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        subprocess.run(["git", "-C", str(repo), "checkout", "-qb", "feature"], check=True)
        (repo / "README.md").write_text("candidate\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-qam", "candidate"], check=True)
        head = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
        return repo, base, head

    def test_role_catalogue_is_complete_and_namespaced(self):
        roles = a.catalogue_roles()
        self.assertEqual(len(roles), 63)
        self.assertEqual(sum(r['source_kind'] != 'codex-native' for r in roles), 62)
        names = [a.name_for(r) for r in roles]
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(n.startswith("adt-") for n in names))

    def test_every_agent_is_valid_toml_without_model_overrides(self):
        for role in a.catalogue_roles():
            with self.subTest(role=role["id"]):
                raw = a._render(role)
                data = tomllib.loads(raw)
                self.assertEqual(data["name"], a.name_for(role))
                self.assertTrue(data["description"])
                self.assertIn(role["id"], data["developer_instructions"])
                self.assertNotIn("model", data)
                self.assertNotIn("sandbox_mode", data)
                self.assertIsNotNone(a._managed_body_hash(raw))

    def test_explicit_roles_are_required(self):
        code, result = self.call("register", "--destination", str(self.target))
        self.assertEqual(code, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(self.target.exists())

    def test_preview_does_not_create_files(self):
        code, result = self.call("register", "--destination", str(self.target), "--preset", "pre-pr")
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "preview")
        self.assertFalse(self.target.exists())

    def test_register_and_verify(self):
        code, result = self.call("register", "--destination", str(self.target), "--preset", "pre-pr", "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(len(list(self.target.glob("*.toml"))), 2)
        code, result = self.call("verify", "--destination", str(self.target), "--preset", "pre-pr")
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "files_current")

    def test_repeat_install_is_idempotent(self):
        self.call("register", "--destination", str(self.target), "--preset", "pre-pr", "--apply")
        code, result = self.call("register", "--destination", str(self.target), "--preset", "pre-pr", "--apply")
        self.assertEqual(code, 0)
        self.assertEqual({r["action"] for r in result["agents"]}, {"current"})

    def test_conflict_prevents_partial_install(self):
        self.target.mkdir()
        (self.target / "adt-dev-team-platform-engineer.toml").write_text("user file\n")
        code, result = self.call("register", "--destination", str(self.target), "--preset", "pre-pr", "--apply")
        self.assertEqual(code, 2)
        self.assertIn("Existing role", result["error"])
        self.assertFalse((self.target / "adt-dev-team-correctness-review.toml").exists())

    def test_modified_managed_agent_never_overwritten(self):
        self.call("register", "--destination", str(self.target), "--preset", "pre-pr", "--apply")
        path = self.target / "adt-dev-team-correctness-review.toml"
        path.write_text(path.read_text() + "# operator edit\n")
        code, result = self.call("register", "--destination", str(self.target), "--role", "correctness-review", "--upgrade-managed", "--apply")
        self.assertEqual(code, 2)
        self.assertIn("operator edit", path.read_text())

    def test_managed_upgrade_of_intact_previous_role(self):
        self.call("register", "--destination", str(self.target), "--role", "correctness-review", "--apply")
        path = self.target / "adt-dev-team-correctness-review.toml"
        old = path.read_text()
        path.write_text(old.replace("Agentic Dev Team Codex native role", "Older generated role", 1).replace(
            old.splitlines()[1], "# adt-body-sha256: " + __import__("hashlib").sha256(old.split("\n",2)[2].replace("Agentic Dev Team Codex native role", "Older generated role", 1).encode()).hexdigest()))
        self.assertTrue(a._managed_body_hash(path.read_text()))
        code, result = self.call("register", "--destination", str(self.target), "--role", "correctness-review", "--upgrade-managed", "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(result["agents"][0]["action"], "upgrade")
        self.assertEqual(path.read_text(), old)

    def test_wrong_managed_source_must_not_be_replaced(self):
        self.call("register", "--destination", str(self.target), "--role", "correctness-review", "--apply")
        path = self.target / "adt-dev-team-correctness-review.toml"
        path.write_text(path.read_text().replace("source: dev-team:correctness-review", "source: dev-team:security-review", 1))
        code, result = self.call("register", "--destination", str(self.target), "--role", "correctness-review", "--upgrade-managed", "--apply")
        self.assertEqual(code, 2)
        self.assertIn("different source role", result["error"])

    def test_symlinked_agents_dir_is_rejected(self):
        other = self.root / "real"
        other.mkdir()
        self.target.symlink_to(other)
        code, result = self.call("register", "--destination", str(self.target), "--role", "correctness-review", "--apply")
        self.assertEqual(code, 2)
        self.assertFalse(list(other.iterdir()))

    def test_symlinked_agent_file_is_rejected(self):
        self.target.mkdir()
        other = self.root / "unrelated.toml"
        other.write_text("safe\n")
        (self.target / "adt-dev-team-correctness-review.toml").symlink_to(other)
        code, _ = self.call("register", "--destination", str(self.target), "--role", "correctness-review", "--apply")
        self.assertEqual(code, 2)
        self.assertEqual(other.read_text(), "safe\n")

    def test_all_registration_materializes_62_source_plus_one_direct_gate_role(self):
        code, result = self.call("register", "--destination", str(self.target), "--preset", "all", "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(result["count"], 63)
        self.assertEqual(len(list(self.target.glob("*.toml"))), 63)

    def test_verify_detects_absence_and_modified(self):
        code, result = self.call("verify", "--destination", str(self.target), "--preset", "pre-pr")
        self.assertEqual(code, 2)
        self.assertEqual({x["status"] for x in result["roles"]}, {"missing"})
        self.call("register", "--destination", str(self.target), "--preset", "pre-pr", "--apply")
        (self.target / "adt-dev-team-correctness-review.toml").write_text("not valid TOML")
        code, result = self.call("verify", "--destination", str(self.target), "--preset", "pre-pr")
        self.assertEqual(code, 2)
        self.assertIn(result["roles"][0]["status"], {"modified_or_unmanaged", "invalid_toml"})

    def test_prepr_plan_requires_clean_worktree_and_base(self):
        repo, base, head = self.repo()
        code, result = self.call("plan", "--workflow", "pre-pr", "--repo", str(repo), "--goal", "Review candidate")
        self.assertEqual(code, 2)
        code, result = self.call("plan", "--workflow", "pre-pr", "--repo", str(repo), "--base", base, "--head", head, "--goal", "Review candidate")
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "prepared_not_dispatched")
        self.assertEqual(len(result["agents"]), 2)
        self.assertTrue(all(agent["read_only"] and agent["wave"] == 0 for agent in result["agents"]))
        self.assertEqual(result["base"], base)
        self.assertEqual(result["head"], head)
        self.assertIn("No model calls", result["next"])
        (repo / "new.txt").write_text("dirty\n")
        code, _ = self.call("plan", "--workflow", "pre-pr", "--repo", str(repo), "--base", base, "--head", head, "--goal", "Review candidate")
        self.assertEqual(code, 2)

    def test_head_mismatch_is_blocked(self):
        repo, base, head = self.repo()
        code, result = self.call("plan", "--workflow", "review", "--repo", str(repo), "--head", base, "--goal", "Review")
        self.assertEqual(code, 2)
        self.assertIn("pinned head", result["error"].lower())

    def test_build_plan_serializes_write_and_review(self):
        repo, base, head = self.repo()
        code, result = self.call("plan", "--workflow", "build", "--repo", str(repo), "--goal", "Implement safe change", "--head", head)
        self.assertEqual(code, 0)
        self.assertEqual([r["wave"] for r in result["agents"]], [0,1,1])
        self.assertEqual([r["read_only"] for r in result["agents"]], [False,True,True])
        self.assertTrue(all(r["needs_post_write_rebind"] for r in result["agents"][1:]))
        self.assertEqual(result["agents"][1]["depends_on"], [result["agents"][0]["task_id"]])
        self.assertEqual(len(list(repo.glob(".codex/agents/*.toml"))), 0)

    def test_custom_build_reviewer_cannot_run_parallel_with_writer(self):
        repo, base, head = self.repo()
        code, result = self.call("plan", "--workflow", "build", "--repo", str(repo),
                                 "--goal", "Implement safe change", "--head", head,
                                 "--role", "security-review")
        self.assertEqual(code, 0)
        self.assertEqual([r["wave"] for r in result["agents"]], [0,1,1,1])
        self.assertEqual([r["read_only"] for r in result["agents"]], [False, True, True, True])

    def test_dispatch_plan_reports_registration_without_claiming_host_activation(self):
        repo, base, head = self.repo()
        self.call("register", "--destination", str(self.target), "--preset", "pre-pr", "--apply")
        code, result = self.call("plan", "--workflow", "pre-pr", "--repo", str(repo), "--base", base, "--head", head, "--goal", "Review", "--agents-dir", str(self.target))
        self.assertEqual(code, 0)
        self.assertTrue(all(r["agent_profile"] == "files_current" for r in result["agents"]))
        self.assertNotIn("host_loaded", str(result))

    def test_outdated_managed_role_is_detected_and_requires_explicit_upgrade(self):
        import hashlib
        self.call('register', '--destination', str(self.target), '--preset', 'pre-pr', '--apply')
        path = self.target / 'adt-dev-team-correctness-review.toml'
        new = path.read_text()
        old_body = new.split('\n', 2)[2].replace('Pack release: ' + a.VERSION, 'Pack release: 0.5.0')
        old = new.splitlines()[0] + '\n# adt-body-sha256: ' + hashlib.sha256(old_body.encode()).hexdigest() + '\n' + old_body
        self.assertTrue(a._managed_body_hash(old))
        path.write_text(old)
        code, result = self.call('verify', '--destination', str(self.target), '--preset', 'pre-pr')
        self.assertEqual(code, 2)
        self.assertTrue(result['managed_upgrade_available'])
        self.assertEqual(result['roles'][0]['status'], 'outdated_managed')
        code, result = self.call('register', '--destination', str(self.target), '--preset', 'pre-pr', '--apply')
        self.assertEqual(code, 2)
        self.assertEqual(path.read_text(), old)
        code, result = self.call('register', '--destination', str(self.target), '--preset', 'pre-pr', '--upgrade-managed')
        self.assertEqual(code, 0)
        self.assertEqual(result['agents'][0]['action'], 'upgrade')
        self.assertEqual(path.read_text(), old)
        code, result = self.call('register', '--destination', str(self.target), '--preset', 'pre-pr', '--upgrade-managed', '--apply')
        self.assertEqual(code, 0)
        self.assertEqual(path.read_text(), new)

    def test_worktree_verification_blocks_wrong_session_root_and_head(self):
        repo, base, head = self.repo()
        isolated = self.root / 'linked-review'
        subprocess.run(['git', '-C', str(repo), 'worktree', 'add', '--detach', str(isolated), head], check=True, capture_output=True)
        code, result = self.call('check-worktree', '--repo', str(isolated), '--cwd', str(isolated), '--head', head, '--require-linked-worktree')
        self.assertEqual(code, 0)
        self.assertTrue(result['worktree']['linked_worktree'])
        code, result = self.call('check-worktree', '--repo', str(isolated), '--cwd', str(repo), '--head', head)
        self.assertEqual(code, 2)
        self.assertIn('different Git root', ' '.join(result['reasons']))
        code, result = self.call('check-worktree', '--repo', str(isolated), '--cwd', str(isolated), '--head', base)
        self.assertEqual(code, 2)
        self.assertIn('HEAD differs', ' '.join(result['reasons']))
        code, result = self.call('plan', '--workflow', 'pre-pr', '--repo', str(isolated), '--base', base, '--head', head, '--goal', 'Review', '--require-linked-worktree')
        self.assertEqual(code, 0)
        self.assertFalse(result['agent_execution_directory_verified'])
        self.assertIn('check-worktree', result['agents'][0]['prompt'])
        self.assertTrue(result['worktree']['linked_worktree'])
        code, result = self.call('plan', '--workflow', 'pre-pr', '--repo', str(repo), '--base', base, '--head', head, '--goal', 'Review', '--require-linked-worktree')
        self.assertEqual(code, 2)
        self.assertIn('not a linked', result['error'])

    def test_project_scope_requires_git_root(self):
        nonrepo = self.root / "not_git"
        nonrepo.mkdir()
        code, _ = self.call("register", "--scope", "project", "--repo", str(nonrepo), "--preset", "pre-pr", "--apply")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
