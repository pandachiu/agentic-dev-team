"""Offline PR enforcement tests. Uses bare Git remotes and a fake gh binary only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
PR = HERE / 'adt_pr.py'
LEDGER = HERE / 'adt_runtime.py'
HOOK = HERE / 'adt_hook.py'


class ExplicitPRCreationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='adt-pr-create-')
        self.root = Path(self.tmp.name) / 'repo'
        self.root.mkdir()
        self.remote = Path(self.tmp.name) / 'git-remote.git'
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', GIT_TERMINAL_PROMPT='0')
        self.run_system(['git', 'init', '--bare', '-q', str(self.remote)])
        self.git('init', '-q', '-b', 'master')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        (self.root / 'README.md').write_text('old\n')
        self.git('add', 'README.md')
        self.git('commit', '-qm', 'baseline')
        # Advertise a GitHub URL but route only the test's Git traffic
        # to a local bare remote. Every gh invocation is separately faked.
        self.git('config', 'url.' + self.remote.as_uri() + '.insteadOf', 'https://github.com/example/project.git')
        self.git('remote', 'add', 'origin', 'https://github.com/example/project.git')
        self.git('push', '-q', 'origin', 'master')
        self.git('checkout', '-qb', 'upgrade')
        self.log = Path(self.tmp.name) / 'gh-log.jsonl'
        bindir = Path(self.tmp.name) / 'bin'
        bindir.mkdir()
        fake = bindir / 'gh'
        fake.write_text('''#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
args=sys.argv[1:]
with Path(os.environ['GH_LOG']).open('a') as f: f.write(json.dumps(args)+'\\n')
if args[:2]==['pr','list']:
    if os.environ.get('GH_LIST_ERROR'):
        print('GitHub unavailable',file=sys.stderr);sys.exit(1)
    print(os.environ.get('GH_EXISTING_JSON','[]'))
elif args[:2]==['pr','create']:
    if os.environ.get('GH_CREATE_ERROR'):
        print('server unexpectedly closed',file=sys.stderr);sys.exit(1)
    print(os.environ.get('GH_CREATED_URL','https://github.com/example/project/pull/123'))
elif args[:2]==['pr','view']:
    print(json.dumps({'url':os.environ.get('GH_CREATED_URL','https://github.com/example/project/pull/123'),
        'headRefOid':os.environ.get('GH_VERIFY_SHA',''),
        'headRefName':'upgrade','baseRefName':'master',
        'state':os.environ.get('GH_STATE','OPEN'), 'autoMergeRequest':None,
        'isDraft':os.environ.get('GH_DRAFT')=='true'}))
else:
    print('unexpected gh call: '+repr(args),file=sys.stderr);sys.exit(20)
''')
        fake.chmod(0o755)
        self.env['GH_LOG'] = str(self.log)
        self.env['PATH'] = str(bindir) + os.pathsep + self.env.get('PATH', '')
        self.body = Path(self.tmp.name) / 'body.md'
        self.body.write_text('## Summary\nSafe changes\n\n## Test plan\nVerified locally.\n')
        (self.root / 'package.json').write_text(json.dumps({'scripts': {'test': 'node --version'}}))
        pol = self.root / '.agentic-dev-team/pr-checks.json'
        pol.parent.mkdir()
        pol.write_text(json.dumps({'schema_version': 1, 'checks': [
            {'name': 'node-test', 'argv': [sys.executable, '-c', 'print("ok")'], 'required': True}]}))
        (self.root / 'README.md').write_text('new\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'upgrade')
        self.head = self.git('rev-parse', 'HEAD').decode().strip()
        self.base = self.git('rev-parse', 'master').decode().strip()
        self.env['GH_VERIFY_SHA'] = self.head

    def tearDown(self):
        self.tmp.cleanup()

    def run_system(self, argv):
        return subprocess.check_output(argv, env=self.env)

    def git(self, *args):
        return self.run_system(['git', '-c', 'core.hooksPath=' + os.devnull, '-C', str(self.root), *args])

    def cli(self, script, *args, expected=None):
        p = subprocess.run([sys.executable, '-B', str(script), '--repo', str(self.root), *args], env=self.env,
                           text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
        if expected is not None:
            self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
        return p, json.loads(p.stdout or p.stderr)

    def start(self):
        return self.cli(PR, 'check-only', '--base', 'master', '--expected-head', self.head, expected=2)[1]

    def review(self, role='correctness', verdict='pass'):
        snap = self.cli(LEDGER, 'snapshot', expected=0)[1]['sha256']
        report = Path(self.tmp.name) / (role + '.json')
        report.write_text(json.dumps({'role': role, 'verdict': verdict}))
        self.cli(LEDGER, 'review', 'record', '--role', role, '--agent-id', role + '-agent',
                 '--snapshot', snap, '--report', str(report), '--verdict', verdict,
                 '--mode', 'independent', expected=0)

    def approve(self):
        self.start()
        self.review('correctness')
        self.review('delivery')
        return self.cli(PR, 'check-only', '--resume', expected=0)[1]

    def create(self, expected=None, **kw):
        args=['create', '--target-base', kw.get('target_base', 'master'),
              '--expected-head', kw.get('expected_head', self.head),
              '--title', kw.get('title', 'Upgrade the example'), '--body-file', str(self.body)]
        if kw.get('draft'): args.append('--draft')
        if kw.get('verify_only'): args.append('--verify-only')
        return self.cli(PR, *args, expected=expected)[1]

    def gh_calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_no_preflight_blocks_before_gh(self):
        result = self.create(expected=2)
        self.assertEqual(result['outcome'], 'INCOMPLETE')
        self.assertFalse(result['published'])
        self.assertEqual(self.gh_calls(), [])

    def test_incomplete_and_changes_review_block_without_gh(self):
        self.start()
        self.git('push', '-q', 'origin', 'upgrade')
        self.create(expected=2)
        self.assertEqual(self.gh_calls(), [])
        self.review('correctness', 'changes')
        self.review('delivery', 'pass')
        result = self.create(expected=2)
        self.assertIn('FAIL', result['reasons'][0])
        self.assertEqual(self.gh_calls(), [])

    def test_new_commit_after_pass_invalidates_gate_before_gh(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        (self.root / 'README.md').write_text('changed since review\n')
        self.git('add', 'README.md')
        self.git('commit', '-qm', 'unreviewed change')
        result = self.create(expected=2)
        self.assertIn('Preflight gate', result['reasons'][0])
        self.assertEqual(self.gh_calls(), [])

    def test_passing_preflight_blocks_when_unpushed(self):
        self.approve()
        result = self.create(expected=2)
        self.assertIn('Expected one remote branch', result['reasons'][0])
        self.assertEqual(self.gh_calls(), [])

    def test_passing_preflight_blocks_when_target_moved(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.run_system(['git', '--git-dir', str(self.remote), 'update-ref', 'refs/heads/master', self.head])
        result = self.create(expected=2)
        self.assertIn('reviewed base', result['reasons'][0])
        self.assertEqual(self.gh_calls(), [])

    def test_passing_preflight_blocks_mismatched_expected_head(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        result = self.create(expected=2, expected_head=self.base)
        self.assertIn('does not match', result['reasons'][0])
        self.assertEqual(self.gh_calls(), [])

    def test_verify_only_checks_readiness_but_never_calls_create(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        result = self.create(expected=0, verify_only=True)
        self.assertEqual(result['outcome'], 'PASS')
        self.assertFalse(result['published'])
        self.assertEqual(result['mode'], 'verify-only')
        self.assertEqual([cmd[:2] for cmd in self.gh_calls()], [['pr', 'list']])
        self.assertEqual(self.git('status', '--porcelain'), b'')

    def test_success_uses_approved_title_body_and_verifies_pr_with_no_auto_merge(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        before = self.git('status', '--porcelain')
        self.env['GH_DRAFT'] = 'true'
        result = self.create(expected=0, draft=True)
        self.assertEqual(result['outcome'], 'PASS')
        self.assertEqual(result['published'], True)
        self.assertTrue(result['draft'])
        self.assertEqual(result['head_sha'], self.head)
        self.assertFalse(result['auto_merge'])
        cmds = self.gh_calls()
        self.assertEqual([cmd[:2] for cmd in cmds], [['pr', 'list'], ['pr', 'create'], ['pr', 'view']])
        self.assertEqual(cmds[1][cmds[1].index('--base')+1], 'master')
        self.assertIn('--draft', cmds[1])
        self.assertNotIn('--auto', cmds[1])
        self.assertEqual(before, self.git('status', '--porcelain'))
        second = self.create(expected=2)
        self.assertIn('already created', second['reasons'][0])
        self.assertEqual(len(self.gh_calls()), 3)

    def test_github_url_outside_verified_remote_is_not_accepted(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.env['GH_CREATED_URL'] = 'https://github.com/someone-else/project/pull/123'
        result = self.create(expected=2)
        self.assertEqual(result['published'], 'unknown')
        self.assertIn('outside the verified Git remote', result['reasons'][0])

    def test_existing_open_pr_prevents_duplicate_creation(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.env['GH_EXISTING_JSON']=json.dumps([{'url':'https://github.com/example/project/pull/4'}])
        result = self.create(expected=2)
        self.assertIn('already exists', result['reasons'][0])
        self.assertEqual([c[:2] for c in self.gh_calls()], [['pr', 'list']])

    def test_failed_gh_list_is_fail_closed(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.env['GH_LIST_ERROR']='1'
        result = self.create(expected=2)
        self.assertIn('GitHub CLI pr list failed', result['reasons'][0])
        self.assertEqual([c[:2] for c in self.gh_calls()], [['pr', 'list']])

    def test_post_create_mismatched_sha_reports_existing_but_not_ready(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.env['GH_VERIFY_SHA'] = self.base
        result = self.create(expected=2)
        self.assertEqual(result['published'], True)
        self.assertEqual(result['outcome'], 'INCOMPLETE')
        self.assertIn('metadata does not match', result['reasons'][0])
        self.assertEqual([c[:2] for c in self.gh_calls()], [['pr', 'list'], ['pr', 'create'], ['pr', 'view']])

    def test_created_pr_unexpectedly_merged_is_incomplete(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.env['GH_STATE'] = 'MERGED'
        result = self.create(expected=2)
        self.assertTrue(result['published'])
        self.assertIn('not open', result['reasons'][0])

    def test_gh_create_timeout_or_error_cannot_claim_no_pr(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.env['GH_CREATE_ERROR']='1'
        result = self.create(expected=2)
        self.assertEqual(result['published'], 'unknown')
        self.assertIn('Check GitHub', result['note'])

    def test_stopped_run_cannot_publish(self):
        self.approve()
        self.git('push', '-q', 'origin', 'upgrade')
        self.cli(LEDGER, 'run', 'stop', '--reason', 'user pause', expected=0)
        result = self.create(expected=2)
        self.assertIn('not active', result['reasons'][0])
        self.assertEqual(self.gh_calls(), [])

    def test_native_hook_rejects_manual_gh_pr_create_during_active_run(self):
        self.approve()
        payload={'hook_event_name':'PreToolUse', 'cwd':str(self.root),
                 'tool_name':'Bash','tool_input':{'command':'gh pr create --base master --head upgrade'}}
        p=subprocess.run([sys.executable,'-B',str(HOOK)],input=json.dumps(payload),
                         env=self.env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        self.assertEqual(p.returncode,0,p.stderr)
        reply=json.loads(p.stdout)
        self.assertEqual(reply['hookSpecificOutput']['permissionDecision'],'deny')
        self.assertIn('adt_pr.py create',reply['hookSpecificOutput']['permissionDecisionReason'])

if __name__ == '__main__':
    unittest.main()
