"""v0.7.2 delivery-gate regression suite using real disposable Git repositories."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

from adt_delivery import SCHEMA, run_command, REVIEW_TOKEN_PREFIX
from adt_runtime import WorkflowError


def git(repo, *argv):
    return subprocess.check_output(['git', '-C', str(repo), *argv], stderr=subprocess.DEVNULL).decode().strip()


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', 'user.email', 'test@example.com')
        git(self.repo, 'config', 'user.name', 'Test')
        (self.repo / 'app.py').write_text('def add(a, b):\n    return a + b\n')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-qm', 'baseline')
        self.base = git(self.repo, 'rev-parse', 'HEAD')
        self.plan = self.root / 'plan.md'
        self.plan.write_text('Implement subtraction; preserve addition.\n')
        self.files = {}
        self.check_cmd = [sys.executable, '-B', '-c', 'import ast; ast.parse(open("app.py").read())']

    def act(self, command, **kw):
        return run_command(SimpleNamespace(repo=str(self.repo), command=command, **kw))

    def report_file(self, name, contents):
        n = sum(1 for k in self.files if k.startswith(name))
        path = self.root / f'{name}-{n}.md'
        path.write_text(contents)
        self.files[f'{name}-{n}'] = path
        return str(path)

    def planning(self, reviews=True, approve=True):
        self.act('start', base=self.base, goal='Add subtraction')
        self.act('plan', file=str(self.plan))
        self.act('define-check', name='unit-tests', argv=['--'] + self.check_cmd)
        if reviews:
            self.act('review-plan', role='acceptance', file=self.report_file('acc', 'Acceptance independently checked\n'), agent_id='acc-agent', verdict='pass')
            self.act('review-plan', role='design', file=self.report_file('design', 'Design independently checked\n'), agent_id='design-agent', verdict='pass')
        if approve:
            self.act('approve', note='The user explicitly approved the reviewed plan')

    def build(self):
        self.act('begin-build', owner='writer')
        with (self.repo / 'app.py').open('a') as stream:
            stream.write('\ndef subtract(a, b):\n    return a - b\n')
        return self.act('complete-build', owner='writer')[0]['build']['review_token']

    def verify(self, token=None, verdict='pass'):
        token = token or self.act('status')[0]['build']['review_token']
        self.act('check', name='unit-tests', timeout=15, argv=['--'] + self.check_cmd)
        reports = {}
        for role in ('correctness', 'quality'):
            path = self.report_file(role, f'Actual {role} review of this snapshot\n{REVIEW_TOKEN_PREFIX}{token}\n')
            self.act('review-build', role=role, agent_id=role + '-agent-' + token[:8], file=path,
                     verdict=verdict if role == 'correctness' else 'pass')
            reports[role] = path
        return reports

    def passed(self):
        self.planning()
        token = self.build()
        reports = self.verify(token)
        self.assertEqual(self.act('status')[0]['outcome'], 'PASS')
        return token, reports

    def test_01_full_chain_pass_and_source_drift_rejected(self):
        self.passed()
        (self.repo / 'app.py').write_text((self.repo / 'app.py').read_text() + '# later change\n')
        status, _ = self.act('status')
        self.assertEqual(status['outcome'], 'INCOMPLETE')
        self.assertTrue(any('source' in reason for reason in status['gaps']))

    def test_02_approval_requires_two_reviews(self):
        self.planning(reviews=False, approve=False)
        with self.assertRaises(WorkflowError):
            self.act('approve', note='I approve')
        with self.assertRaises(WorkflowError):
            self.act('begin-build', owner='writer')

    def test_03_plan_change_before_approval_blocks(self):
        self.planning(approve=False)
        self.plan.write_text('Changed before approval\n')
        with self.assertRaises(WorkflowError):
            self.act('approve', note='I approve')

    def test_04_approved_plan_tamper_after_pass_blocks(self):
        self.passed()
        self.plan.write_text('Changed after PASS\n')
        status, _ = self.act('status')
        self.assertEqual(status['outcome'], 'INCOMPLETE')
        self.assertTrue(any('plan' in reason.lower() for reason in status['gaps']))

    def test_05_plan_review_tamper_after_pass_blocks(self):
        self.passed()
        acc = next(value for name, value in self.files.items() if name.startswith('acc-'))
        acc.write_text('Tampered plan review\n')
        status, _ = self.act('status')
        self.assertEqual(status['outcome'], 'INCOMPLETE')
        self.assertTrue(any('plan review' in reason.lower() or 'planning' in reason.lower() for reason in status['gaps']))

    def test_06_failed_check_produces_fail(self):
        self.planning(reviews=False, approve=False)
        failing = [sys.executable, '-B', '-c', 'raise SystemExit(6)']
        # Define before reviewers: approved contract is the deliberately failing executable.
        self.act('define-check', name='unit-tests', argv=['--'] + failing)
        for role, agent in [('acceptance', 'acc'), ('design', 'design')]:
            self.act('review-plan', role=role, file=self.report_file(agent, agent + '\n'), agent_id=agent, verdict='pass')
        self.act('approve', note='Fixture approves failing contract')
        self.build()
        out, code = self.act('check', name='unit-tests', timeout=15, argv=['--'] + failing)
        self.assertEqual(code, 1)
        self.assertEqual(out['outcome'], 'FAIL')

    def test_07_check_that_modifies_source_not_pass(self):
        self.planning(reviews=False, approve=False)
        modifier = [sys.executable, '-B', '-c', 'open("app.py", "a").write("# new\\n")']
        self.act('define-check', name='unit-tests', argv=['--'] + modifier)
        for role in ('acceptance', 'design'):
            self.act('review-plan', role=role, file=self.report_file(role, 'review\n'), agent_id=role, verdict='pass')
        self.act('approve', note='Fixture')
        self.build()
        out, code = self.act('check', name='unit-tests', timeout=15, argv=['--'] + modifier)
        self.assertEqual(code, 1)
        self.assertNotEqual(out['outcome'], 'PASS')

    def test_08_review_request_changes_is_fail_and_revision_resets(self):
        self.planning(); token = self.build(); self.verify(token, verdict='changes')
        self.assertEqual(self.act('status')[0]['outcome'], 'FAIL')
        self.act('revise')
        self.assertEqual(self.act('status')[0]['outcome'], 'INCOMPLETE')
        with (self.repo / 'app.py').open('a') as stream: stream.write('# second pass\n')
        second = self.act('complete-build', owner='writer')[0]['build']['review_token']
        self.assertNotEqual(token, second)
        self.assertEqual(self.act('status')[0]['outcome'], 'INCOMPLETE')
        self.verify(second)
        self.assertEqual(self.act('status')[0]['outcome'], 'PASS')

    def test_09_old_review_cannot_be_reused_after_revision(self):
        token, reports = self.passed()
        self.act('revise')
        with (self.repo / 'app.py').open('a') as stream: stream.write('# a new revision\n')
        second = self.act('complete-build', owner='writer')[0]['build']['review_token']
        self.assertNotEqual(second, token)
        with self.assertRaises(WorkflowError):
            self.act('review-build', role='correctness', agent_id='new-native-id', file=reports['correctness'], verdict='pass')
        copy = self.root / 'copied-review.md'
        copy.write_bytes(Path(reports['correctness']).read_bytes())
        with self.assertRaises(WorkflowError):
            self.act('review-build', role='correctness', agent_id='another-native-id', file=str(copy), verdict='pass')
        self.assertNotEqual(self.act('status')[0]['outcome'], 'PASS')

    def test_10_failed_check_cannot_be_replaced_by_weaker_command(self):
        failing = [sys.executable, '-B', '-c', 'raise SystemExit(9)']
        self.planning(reviews=False, approve=False)
        self.act('define-check', name='unit-tests', argv=['--'] + failing)
        for role in ('acceptance', 'design'):
            self.act('review-plan', role=role, file=self.report_file(role, 'reviewed\n'), agent_id=role, verdict='pass')
        self.act('approve', note='Fixture contract')
        self.build()
        self.assertEqual(self.act('check', name='unit-tests', timeout=15, argv=['--'] + failing)[1], 1)
        with self.assertRaises(WorkflowError):
            self.act('check', name='unit-tests', timeout=15,
                     argv=['--', sys.executable, '-B', '-c', 'import ast; ast.parse(open("app.py").read())'])
        self.assertEqual(self.act('status')[0]['outcome'], 'FAIL')

    def test_11_same_command_can_rerun_after_transient_failure(self):
        flag = self.root / 'flag'
        flag.write_text('fail')
        code = f'from pathlib import Path; raise SystemExit(1 if Path({str(flag)!r}).exists() else 0)'
        command = [sys.executable, '-B', '-c', code]
        self.planning(reviews=False, approve=False)
        self.act('define-check', name='unit-tests', argv=['--'] + command)
        for role in ('acceptance', 'design'):
            self.act('review-plan', role=role, file=self.report_file(role, role), agent_id=role, verdict='pass')
        self.act('approve', note='Fixture')
        token = self.build()
        self.assertEqual(self.act('check', name='unit-tests', timeout=15, argv=['--'] + command)[1], 1)
        flag.unlink()
        self.assertEqual(self.act('check', name='unit-tests', timeout=15, argv=['--'] + command)[1], 0)
        for role in ('correctness', 'quality'):
            f = self.report_file(role, f'{role}\n{REVIEW_TOKEN_PREFIX}{token}\n')
            self.act('review-build', role=role, agent_id=role + '-agent', file=f, verdict='pass')
        self.assertEqual(self.act('status')[0]['outcome'], 'PASS')

    def test_12_duplicate_reviewer_id_is_rejected(self):
        self.planning(); token = self.build()
        correct = self.report_file('correctness', f'Independent\n{REVIEW_TOKEN_PREFIX}{token}\n')
        quality = self.report_file('quality', f'Independent\n{REVIEW_TOKEN_PREFIX}{token}\n')
        self.act('review-build', role='correctness', agent_id='shared-agent', file=correct, verdict='pass')
        with self.assertRaises(WorkflowError):
            self.act('review-build', role='quality', agent_id='shared-agent', file=quality, verdict='pass')

    def test_13_writer_cannot_self_review(self):
        self.planning(); token = self.build()
        correct = self.report_file('correctness', f'Review\n{REVIEW_TOKEN_PREFIX}{token}\n')
        with self.assertRaises(WorkflowError):
            self.act('review-build', role='correctness', agent_id='writer', file=correct, verdict='pass')

    def test_14_plan_reviewer_changes_blocks_approval(self):
        self.act('start', base=self.base, goal='Implement subtraction')
        self.act('plan', file=str(self.plan))
        self.act('define-check', name='unit-tests', argv=['--'] + self.check_cmd)
        self.act('review-plan', role='acceptance', file=self.report_file('acc', 'findings'), agent_id='acc', verdict='changes')
        self.act('review-plan', role='design', file=self.report_file('design', 'pass'), agent_id='design', verdict='pass')
        with self.assertRaises(WorkflowError): self.act('approve', note='Approve')

    def test_15_missing_required_check_cannot_pass(self):
        self.planning(); token = self.build()
        for role in ('correctness', 'quality'):
            p = self.report_file(role, f'Review\n{REVIEW_TOKEN_PREFIX}{token}\n')
            self.act('review-build', role=role, file=p, agent_id=role, verdict='pass')
        status, _ = self.act('status')
        self.assertEqual(status['outcome'], 'INCOMPLETE')
        self.assertTrue(any('required check' in gap.lower() for gap in status['gaps']))

    def test_16_plan_check_contract_change_after_approval_blocks(self):
        self.passed()
        state = self.repo / '.git' / 'agentic-dev-team' / 'delivery' / 'active.json'
        d = json.loads(state.read_text())
        d['required_checks']['unit-tests'] = [sys.executable, '-B', '-c', 'pass']
        state.write_text(json.dumps(d))
        verdict, _ = self.act('status')
        self.assertEqual(verdict['outcome'], 'INCOMPLETE')

    def test_17_tampered_post_build_report_blocks(self):
        _, reports = self.passed()
        Path(reports['quality']).write_text('Changed after PASS\n')
        self.assertEqual(self.act('status')[0]['outcome'], 'INCOMPLETE')

    def test_18_unverified_legacy_v1_state_cannot_be_promoted(self):
        self.passed()
        state = self.repo / '.git' / 'agentic-dev-team' / 'delivery' / 'active.json'
        d = json.loads(state.read_text())
        self.assertEqual(d['schema'], SCHEMA)
        d['schema'] = 1
        state.write_text(json.dumps(d))
        with self.assertRaises(WorkflowError):
            self.act('status')

    def test_19_archives_old_state_only_when_explicitly_authorised(self):
        self.passed()
        state = self.repo / '.git' / 'agentic-dev-team' / 'delivery' / 'active.json'
        d = json.loads(state.read_text()); d['schema'] = 1
        state.write_text(json.dumps(d))
        with self.assertRaises(WorkflowError): self.act('archive-legacy', confirm='NO')
        result, code = self.act('archive-legacy', confirm='ARCHIVE-LEGACY')
        self.assertEqual(code, 0)
        self.assertTrue(Path(result['archived']).exists())
        self.assertFalse(state.exists())
        self.act('start', base=self.base, goal='New verified run')
        self.assertEqual(self.act('status')[0]['outcome'], 'INCOMPLETE')

    def test_20_reviewer_report_must_include_current_cycle_nonce(self):
        self.planning(); self.build()
        path = self.report_file('correctness', 'Old standalone report without token\n')
        with self.assertRaises(WorkflowError):
            self.act('review-build', role='correctness', file=path, agent_id='some-agent', verdict='pass')

    def test_21_same_role_cannot_replace_report_without_revision(self):
        self.planning(); token = self.build()
        path = self.report_file('correctness', f'Review\n{REVIEW_TOKEN_PREFIX}{token}\n')
        self.act('review-build', role='correctness', file=path, agent_id='a', verdict='pass')
        new = self.report_file('correctness', f'Other review\n{REVIEW_TOKEN_PREFIX}{token}\n')
        with self.assertRaises(WorkflowError):
            self.act('review-build', role='correctness', file=new, agent_id='b', verdict='pass')

if __name__ == '__main__':
    unittest.main()
