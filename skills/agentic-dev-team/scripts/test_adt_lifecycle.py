"""Offline Codex lifecycle event checks, no real hook trust or GitHub calls."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).parent
LIFECYCLE = ROOT / 'adt_lifecycle.py'
RUNTIME = ROOT / 'adt_runtime.py'
MANIFEST = ROOT.parent.parent.parent / 'hooks' / 'hooks.json'


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='adt-life-')
        self.repo = Path(self.temp.name)
        self.env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'GIT_TERMINAL_PROMPT': '0'}
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.invalid')
        (self.repo / 'app.py').write_text('VALUE = 1\n')
        self.git('add', 'app.py')
        self.git('commit', '-qm', 'baseline')

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *argv):
        return subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-C', str(self.repo), *argv], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env).stdout.decode().strip()

    def call(self, script, *args, input_json=None, expected=0):
        proc = subprocess.run([sys.executable, '-B', str(script), '--repo', str(self.repo), *args], input=json.dumps(input_json) if input_json is not None else None, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=self.repo, env=self.env)
        self.assertEqual(proc.returncode, expected, proc.stderr + proc.stdout)
        return json.loads(proc.stdout)

    def start(self, *args):
        return self.call(RUNTIME, 'run', 'create', '--goal', 'fixture', *args)

    def check(self):
        return self.call(RUNTIME, 'check', 'run', 'test', '--', sys.executable, '-c', 'print("PASS")')

    def hook(self, event, **kwargs):
        payload = {'hook_event_name': event, 'session_id': 'session-A', 'cwd': str(self.repo), 'turn_id': 'turn-A', **kwargs}
        return self.call(LIFECYCLE, 'hook', input_json=payload)

    def log(self):
        path = self.repo / '.git' / 'agentic-dev-team' / 'lifecycle.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_no_active_run_no_mutations(self):
        self.assertEqual(self.hook('Stop', last_assistant_message='secret key'), {})
        self.assertEqual(self.call(LIFECYCLE, 'status')['status'], 'no_active_run')
        self.assertFalse((self.repo / '.git' / 'agentic-dev-team').exists())

    def test_post_tool_use_warns_when_check_stale(self):
        self.start()
        self.check()
        (self.repo / 'app.py').write_text('VALUE = 2\n')
        output = self.hook('PostToolUse', tool_name='apply_patch', tool_use_id='tool-1', tool_input={'command': 'TOP SECRET CONTENT'}, tool_response={'text': 'token=NEVERLOG'})
        self.assertIn('may be stale', output['hookSpecificOutput']['additionalContext'])
        record = self.log()[-1]
        self.assertTrue(record['stale_evidence'])
        log = (self.repo / '.git' / 'agentic-dev-team' / 'lifecycle.jsonl')
        self.assertEqual(log.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('NEVERLOG', log.read_text())
        self.assertNotIn('TOP SECRET', log.read_text())
        self.assertEqual(self.call(RUNTIME, 'gate', 'check', '--action', 'publish', expected=1)['allowed'], False)

    def test_post_tool_use_not_claiming_verification(self):
        self.start()
        output = self.hook('PostToolUse', tool_name='Bash', tool_input={'command': 'echo hello'}, tool_response={'exit_code': 0})
        self.assertEqual(output, {})
        self.assertEqual(self.call(LIFECYCLE, 'status')['required_checks'], ['test'])
        self.assertEqual(self.call(RUNTIME, 'run', 'status')['checks'], {})

    def test_stop_advises_but_never_auto_continues(self):
        self.start('--require-review', 'correctness')
        out = self.hook('Stop', stop_hook_active=True, last_assistant_message='all done')
        self.assertIn('unmet evidence', out['systemMessage'])
        self.assertNotIn('decision', out)
        self.assertNotIn('continue', out)
        self.assertGreater(self.log()[-1]['gate_unmet_count'], 0)

    def test_subagent_stop_is_an_observation_not_a_review(self):
        self.start('--require-review', 'correctness')
        out = self.hook('SubagentStop', agent_id='observed-123', agent_type='correctness', last_assistant_message='PASS')
        self.assertIn('does not satisfy independent review', out['systemMessage'])
        self.assertEqual(self.log()[-1]['agent_id'], 'observed-123')
        self.assertEqual(self.call(RUNTIME, 'run', 'status')['reviews'], {})

    def test_subagent_start_and_stop_remain_observations(self):
        self.start('--require-review', 'correctness')
        self.assertEqual(self.hook('SubagentStart', agent_id='agent-1', agent_type='adt-dev-team-correctness-review'), {})
        self.hook('SubagentStop', agent_id='agent-1', agent_type='adt-dev-team-correctness-review')
        status = self.call(LIFECYCLE, 'status')
        self.assertEqual(status['observed_agent_starts'], ['agent-1'])
        self.assertEqual(status['observed_subagent_ids'], ['agent-1'])
        self.assertEqual(status['recorded_review_roles'], [])

    def test_compaction_context_bounded_and_does_not_mutate_gate(self):
        self.start()
        a = self.hook('PreCompact', trigger='auto')
        b = self.hook('PostCompact', trigger='auto')
        self.assertIn('active run', a['systemMessage'])
        self.assertIn('active run', b['systemMessage'])
        self.assertLessEqual(len(b['systemMessage']), 1450)
        self.assertEqual(self.call(RUNTIME, 'run', 'status')['checks'], {})

    def test_session_end_does_not_mark_run_completed(self):
        self.start()
        self.assertEqual(self.hook('SessionEnd'), {})
        self.assertEqual(self.log()[-1]['note'], 'session-ended-not-run-completed')
        self.assertEqual(self.call(RUNTIME, 'run', 'status')['status'], 'active')

    def test_payload_invalid_or_oversized_cannot_pass_gate(self):
        self.start()
        bad = subprocess.run([sys.executable, str(LIFECYCLE), '--repo', str(self.repo), 'hook'], input='{', text=True, stdout=subprocess.PIPE)
        self.assertEqual(bad.returncode, 0)
        self.assertIn('invalid', json.loads(bad.stdout)['systemMessage'])
        self.assertFalse(self.call(RUNTIME, 'gate', 'check', '--action', 'publish', expected=1)['allowed'])

    def test_lifecycle_log_symlink_is_not_followed(self):
        self.start()
        target = self.repo / '.git' / 'external.txt'
        target.write_text('SAFE\n')
        (self.repo / '.git' / 'agentic-dev-team' / 'lifecycle.jsonl').symlink_to(target)
        out = self.hook('Stop')
        self.assertIn('event not recorded', out['systemMessage'])
        self.assertEqual(target.read_text(), 'SAFE\n')

    def test_audit_rotation_is_bounded_and_reports_evicted_history(self):
        import adt_lifecycle as life
        from unittest.mock import patch
        from adt_runtime import Repo, Store
        self.start()
        store = Store(Repo(str(self.repo)))
        with patch.object(life, 'MAX_AUDIT', 4200):
            for i in range(92):
                result = life.append_audit(store, {"event": "SubagentStart", "run_id": 'run', "agent_id": f'agent-{i:03d}', "padding": 'x' * 100})
                self.assertTrue(result['stored'])
            metadata = life._metadata(store.base)
            self.assertEqual(metadata['total_events'], 92)
            self.assertGreater(metadata['discarded_events'], 0)
            self.assertGreaterEqual(metadata['rotations'], 2)
            records = life._events(store.base)
            self.assertLess(len(records), 92)
            self.assertEqual(metadata['total_events'] - len(records), metadata['discarded_events'])
            self.assertLessEqual((store.base / 'lifecycle.jsonl').stat().st_size, 4200)
            self.assertLessEqual((store.base / 'lifecycle.1.jsonl').stat().st_size, 4200)
            self.assertEqual((store.base / 'lifecycle.meta.json').stat().st_mode & 0o777, 0o600)

    def test_status_scans_full_retained_history_not_just_last_100(self):
        import adt_lifecycle as life
        from adt_runtime import Repo, Store
        run = self.start()
        store = Store(Repo(str(self.repo)))
        for i in range(125):
            result = life.append_audit(store, {'event':'SubagentStop', 'run_id':run['run_id'], 'agent_id':f'agent-{i:03d}'})
            self.assertTrue(result['stored'])
        page = life.status(str(self.repo), limit=25, offset=0)
        self.assertEqual(page['events_observed'], 125)
        self.assertEqual(len(page['observed_subagent_ids']), 125)
        self.assertEqual(page['observed_subagent_ids'][0], 'agent-000')
        self.assertEqual(page['page']['next_offset'], 25)
        last = life.status(str(self.repo), limit=25, offset=100)
        self.assertIsNone(last['page']['next_offset'])
        self.assertEqual(last['page']['returned'], 25)

    def test_oversized_observation_warns_instead_of_silent_drop(self):
        import adt_lifecycle as life
        from unittest.mock import patch
        self.start()
        with patch.object(life, 'MAX_AUDIT', 15):
            result = life.evaluate({'hook_event_name': 'SessionEnd', 'cwd': str(self.repo)})
        self.assertIn('event not recorded', result['systemMessage'])
        self.assertNotIn('PASS', result['systemMessage'])

    def test_hook_doctor_never_claims_live_host_trust(self):
        result = self.call(LIFECYCLE, 'doctor')
        self.assertIn('PostToolUse', result['declared_events'])
        self.assertTrue(result['local_commands_bytecode_safe'])
        self.assertEqual(result['host_loaded'], 'unverified')
        self.assertEqual(result['host_trusted'], 'unverified')
        self.assertFalse(result['native_invocation_authenticated'])
        self.start()
        self.hook('SubagentStop', agent_id='synthetic')
        result = self.call(LIFECYCLE, 'doctor')
        self.assertGreater(result['observed_hook_shaped_payloads']['SubagentStop'], 0)
        self.assertEqual(result['host_loaded'], 'unverified')

    def test_hardlinked_audit_is_rejected_without_modification(self):
        self.start()
        target = self.repo / '.git' / 'external-record.txt'
        target.write_text('sensitive intact\n')
        os.link(target, self.repo / '.git' / 'agentic-dev-team' / 'lifecycle.jsonl')
        result = self.hook('Stop')
        self.assertIn('not recorded', result['systemMessage'])
        self.assertEqual(target.read_text(), 'sensitive intact\n')

    def test_hook_python_no_bytecode_writes_when_invoked_with_dash_b(self):
        import shutil
        script_dir = self.repo / '.git' / 'isolated-hook-copy'
        script_dir.mkdir()
        shutil.copy2(LIFECYCLE, script_dir / 'adt_lifecycle.py')
        shutil.copy2(RUNTIME, script_dir / 'adt_runtime.py')
        env = {**self.env}
        env.pop('PYTHONDONTWRITEBYTECODE', None)
        proc = subprocess.run([sys.executable, '-B', str(script_dir / 'adt_lifecycle.py'),
                               '--repo', str(self.repo), 'hook'],
                              input=json.dumps({'hook_event_name':'SessionEnd','cwd':str(self.repo)}),
                              text=True, capture_output=True, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse((script_dir / '__pycache__').exists())

    def test_hook_manifest_has_no_unrequested_update_and_supported_events(self):
        doc = json.loads(MANIFEST.read_text())
        commands = [hook['command'] for groups in doc['hooks'].values() for group in groups for hook in group['hooks']]
        self.assertNotIn('enable_autoupdate.py', ' '.join(commands))
        self.assertEqual(set(doc['hooks']), {'SessionStart','PreToolUse','PostToolUse','PreCompact','PostCompact','Stop','SubagentStop','SubagentStart','SessionEnd'})
        self.assertTrue(all('adt_lifecycle.py' in h['command'] for e in ('PostToolUse','Stop','SubagentStop','PostCompact') for g in doc['hooks'][e] for h in g['hooks']))
        self.assertTrue(all('python3 -B ' in command for command in commands))


if __name__ == '__main__':
    unittest.main()
