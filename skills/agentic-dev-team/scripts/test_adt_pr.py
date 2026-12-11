"""Read-only PR preflight contracts on isolated local Git fixture repositories."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PR = Path(__file__).with_name('adt_pr.py')
LEDGER = Path(__file__).with_name('adt_runtime.py')


class PRPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='adt-preflight-')
        self.root = Path(self.tmp.name)
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', GIT_TERMINAL_PROMPT='0')
        self.git('init', '-q', '-b', 'master')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        (self.root / 'README.md').write_text('baseline\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'baseline')
        self.git('checkout', '-qb', 'upgrade')

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.check_output(['git', '-c', 'core.hooksPath=' + os.devnull, '-C', str(self.root), *args], env=self.env)

    def commit(self):
        (self.root / 'README.md').write_text('candidate\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'candidate')
        return self.git('rev-parse', 'HEAD').decode().strip()

    def cli(self, script, *args, expected=None):
        p = subprocess.run([sys.executable, '-B', str(script), '--repo', str(self.root), *args], env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        if expected is not None:
            self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
        return p, json.loads(p.stdout or p.stderr)

    def configure(self, cmd=None):
        (self.root / 'package.json').write_text(json.dumps({'scripts': {'test': 'node fake tests'}}))
        policy = self.root / '.agentic-dev-team/pr-checks.json'
        policy.parent.mkdir(exist_ok=True)
        policy.write_text(json.dumps({'schema_version': 1, 'checks': [
            {'name': 'node-test', 'argv': cmd if cmd is not None else [sys.executable, '-c', 'print("tests passed")']}
        ]}))
        self.git('add', '.')

    def start(self, expected=2, head=None):
        args = ['check-only', '--base', 'master']
        if head:
            args.extend(['--expected-head', head])
        return self.cli(PR, *args, expected=expected)[1]

    def record_fixture_reviews(self):
        current = self.cli(LEDGER, 'snapshot', expected=0)[1]['sha256']
        for role, ident in [('correctness', 'fixture-agent-one'), ('delivery', 'fixture-agent-two')]:
            report = self.root / '.git' / (role + '.json')
            report.write_text(json.dumps({'role': role, 'finding_count': 0}))
            self.cli(LEDGER, 'review', 'record', '--role', role, '--agent-id', ident,
                     '--mode', 'independent', '--snapshot', current, '--report', str(report), '--verdict', 'pass', expected=0)

    def test_pass_requires_two_real_review_receipts_and_keeps_repo_untouched(self):
        self.configure()
        head = self.commit()
        before = self.git('status', '--porcelain')
        result = self.start(head=head)
        self.assertEqual(result['outcome'], 'INCOMPLETE')
        self.assertEqual(result['scope']['head_sha'], head)
        self.assertEqual(result['checks'][0]['name'], 'node-test')
        self.assertEqual(result['checks'][0]['status'], 'passed')
        self.assertEqual(before, self.git('status', '--porcelain'))
        self.assertEqual(self.git('rev-parse', 'HEAD').decode().strip(), head)
        current = self.cli(LEDGER, 'snapshot', expected=0)[1]['sha256']
        for role, ident in [('correctness', 'real-agent-one'), ('delivery', 'real-agent-two')]:
            report = self.root / '.git' / (role + '.json')
            report.write_text(json.dumps({'role': role, 'finding_count': 0}))
            self.cli(LEDGER, 'review', 'record', '--role', role, '--agent-id', ident,
                     '--mode', 'independent', '--snapshot', current, '--report', str(report), '--verdict', 'pass', expected=0)
        p, done = self.cli(PR, 'check-only', '--resume', expected=0)
        self.assertEqual(done['outcome'], 'PASS')
        self.assertIn('NOT CI', done['enforcement'])
        self.assertEqual(self.git('status', '--porcelain'), before)
        self.assertFalse((self.root / '.github').exists())

    def test_explicit_external_policy_executes_and_is_bound_through_resume(self):
        self.commit()
        data = self.root / '.git' / 'fixture-context.json'
        data.write_text('{"runtime":"PHP8.5"}')
        import hashlib
        policy = self.root / '.git' / 'operator-pr-policy.json'
        policy.write_text(json.dumps({'schema_version': 1, 'checks': [
            {'name': 'project-tests', 'argv': [sys.executable, '-c', 'print("exact target-runtime test")']}],
            'bound_inputs': [{'path': str(data), 'sha256': hashlib.sha256(data.read_bytes()).hexdigest()}]}))
        result = self.cli(PR, 'discover', '--base', 'master', '--policy-file', str(policy), expected=0)[1]
        self.assertEqual(result['discovery']['external_policy'], str(policy))
        self.assertEqual(result['discovery']['checks'][0]['source'], 'external-policy')
        outcome = self.cli(PR, 'check-only', '--base', 'master', '--policy-file', str(policy), expected=2)[1]
        self.assertEqual(outcome['checks'][0]['status'], 'passed')
        self.record_fixture_reviews()
        self.assertEqual(self.cli(PR, 'check-only', '--resume', expected=0)[1]['outcome'], 'PASS')
        data.write_text('{"runtime":"PHP8.4"}')
        invalid = self.cli(PR, 'check-only', '--resume', expected=2)[1]
        self.assertEqual(invalid['outcome'], 'INCOMPLETE')
        self.assertTrue(any('bound input' in reason for reason in invalid['reasons']))

    def test_external_policy_cannot_downgrade_required_discovered_check(self):
        (self.root / 'package.json').write_text(json.dumps({'scripts': {'test': 'node --test'}}))
        self.commit()
        policy = self.root / '.git' / 'operator-pr-policy.json'
        policy.write_text(json.dumps({'schema_version': 1, 'checks': [
            {'name': 'node-test', 'argv': [sys.executable, '-c', 'print("weak")'], 'required': False}]}))
        result = self.cli(PR, 'discover', '--base', 'master', '--policy-file', str(policy), expected=2)[1]
        self.assertIn('downgrade', result['reasons'][0])


    def test_failed_test_is_fail_and_cannot_be_overridden_by_review(self):
        self.configure([sys.executable, '-c', 'raise SystemExit(12)'])
        self.commit()
        result = self.start(expected=1)
        self.assertEqual(result['outcome'], 'FAIL')
        self.assertEqual(result['checks'][0]['exit_code'], 12)

    def test_review_changes_is_fail_even_if_other_checks_are_unavailable(self):
        self.configure()
        self.commit()
        self.start()
        scope = self.cli(LEDGER, 'snapshot', expected=0)[1]['sha256']
        for role, verdict in [('correctness', 'changes'), ('delivery', 'pass')]:
            report = self.root / '.git' / (role + '.json')
            report.write_text(json.dumps({'role': role, 'verdict': verdict}))
            self.cli(LEDGER, 'review', 'record', '--role', role,
                     '--agent-id', 'different-' + role, '--mode', 'independent',
                     '--snapshot', scope, '--report', str(report), '--verdict', verdict, expected=0)
        report = self.cli(PR, 'check-only', '--resume', expected=1)[1]
        self.assertEqual(report['outcome'], 'FAIL')
        self.assertTrue(any('changes' in reason for reason in report['reasons']))

    def test_missing_executable_is_incomplete_not_pass(self):
        self.configure(['absolutely-nonexistent-adt-tool', '--check'])
        self.commit()
        result = self.start()
        self.assertEqual(result['outcome'], 'INCOMPLETE')
        self.assertTrue(any('unavailable' in s for s in result['reasons']))

    def test_unknown_stack_does_not_greenlight_without_test_configuration(self):
        self.commit()
        result = self.start()
        self.assertEqual(result['outcome'], 'INCOMPLETE')
        self.assertEqual(result['checks'][0]['name'], 'project-tests')

    def test_explicit_base_head_mismatch_blocks_run_without_git_change(self):
        self.configure()
        self.commit()
        p, result = self.cli(PR, 'check-only', '--base', 'master', '--expected-head', 'master', expected=2)
        self.assertEqual(result['outcome'], 'INCOMPLETE')
        self.assertIn('does not match', result['reasons'][0])
        self.assertFalse((self.root / '.git/agentic-dev-team').exists())

    def test_git_base_move_stales_both_preflight_and_native_gate(self):
        self.configure()
        self.commit()
        self.start()
        self.git('branch', '-f', 'master', 'upgrade')
        data = self.cli(PR, 'check-only', '--resume', expected=2)[1]
        self.assertTrue(any('changed' in r or 'moved' in r for r in data['reasons']))
        gate = self.cli(LEDGER, 'gate', 'check', '--action', 'publish', expected=1)[1]
        self.assertFalse(gate['allowed'])
        self.assertTrue(any('base ref' in r for r in gate['reasons']))

    def test_discover_php_composer_and_node_package_scripts(self):
        (self.root / 'composer.json').write_text(json.dumps({'require-dev': {'phpstan/phpstan': '^2'}, 'scripts': {'test': 'phpunit', 'analyse': 'phpstan analyse', 'lint': 'php -l src/index.php'}}))
        (self.root / 'package.json').write_text(json.dumps({'packageManager': 'pnpm@10.0.0', 'scripts': {'test': 'vitest run', 'typecheck': 'tsc --noEmit', 'lint': 'eslint .', 'build': 'vite build'}}))
        self.git('add', '.')
        self.commit()
        report = self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']
        names = {check['name']: check['argv'] for check in report['checks']}
        self.assertEqual(names['php-test'], ['composer', 'run-script', 'test'])
        self.assertEqual(names['composer-validate'], ['composer', 'validate', '--no-check-publish'])
        self.assertEqual(names['php-analyse'], ['composer', 'run-script', 'analyse'])
        self.assertEqual(names['node-test'], ['pnpm', 'run', 'test'])
        self.assertEqual(names['node-typecheck'], ['pnpm', 'run', 'typecheck'])
        self.assertEqual(names['node-build'], ['pnpm', 'run', 'build'])

    def test_composer_configured_vendor_dir_controls_php_runner_paths(self):
        # Mirrors the relevant shape of opia-mirror's composer.json, without
        # bringing organisation-specific paths into production discovery.
        (self.root / 'composer.json').write_text(json.dumps({
            'config': {'vendor-dir': 'src/vendor'},
            'require-dev': {
                'phpunit/phpunit': '^9', 'phpstan/phpstan': '^2',
                'squizlabs/php_codesniffer': '^3'
            }
        }))
        (self.root / 'phpunit.xml').write_text('<phpunit />')
        (self.root / 'phpstan.neon').write_text('parameters:\n  level: 6\n')
        (self.root / 'phpcs.xml').write_text('<ruleset />')
        source = self.root / 'src/app/index.php'
        source.parent.mkdir(parents=True)
        source.write_text('<?php echo "fixture"; ?>')
        self.git('add', '.')
        self.commit()
        result = self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']
        checks = {c['name']: c for c in result['checks']}
        self.assertEqual(checks['php-test']['argv'], ['php', 'src/vendor/bin/phpunit'])
        self.assertEqual(checks['php-analyse']['argv'][:2], ['php', 'src/vendor/bin/phpstan'])
        self.assertEqual(checks['php-lint']['argv'], ['php', 'src/vendor/bin/phpcs'])

    def test_composer_vendor_dir_outside_repository_fails_closed(self):
        (self.root / 'composer.json').write_text(json.dumps({
            'config': {'vendor-dir': '../outside-vendor'},
            'require-dev': {'phpunit/phpunit': '^9'}
        }))
        self.git('add', '.')
        self.commit()
        result = self.cli(PR, 'discover', '--base', 'master', expected=2)[1]
        self.assertIn('outside this repository', result['reasons'][0])

    def test_composer_vendor_binary_symlink_keeps_proxy_invocation_path(self):
        (self.root / '.gitignore').write_text('/src/vendor/\n')
        (self.root / 'composer.json').write_text(json.dumps({
            'config': {'vendor-dir': 'src/vendor'},
            'require-dev': {'phpunit/phpunit': '^9'}
        }))
        target = self.root / 'src/vendor/phpunit/real.php'
        target.parent.mkdir(parents=True)
        target.write_text('<?php echo "OK"; ?>')
        proxy = self.root / 'src/vendor/bin/phpunit'
        proxy.parent.mkdir()
        proxy.symlink_to('../phpunit/real.php')
        self.git('add', '.')
        self.commit()
        checks = self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']
        test = next(c for c in checks if c['name'] == 'php-test')
        self.assertEqual(test['argv'], ['php', 'src/vendor/bin/phpunit'])

    def test_mirror_shaped_php_checks_execute_and_record_real_receipts(self):
        if not shutil.which('php'):
            self.skipTest('PHP executable is not available in this test environment')
        (self.root / '.gitignore').write_text('/src/vendor/\n')
        (self.root / 'composer.json').write_text(json.dumps({
            'config': {'vendor-dir': 'src/vendor'},
            'require-dev': {'phpunit/phpunit': '^9', 'phpstan/phpstan': '^2'}
        }))
        (self.root / 'phpunit.xml').write_text('<phpunit />')
        (self.root / 'phpstan.neon').write_text('parameters:\n  level: 6\n')
        source = self.root / 'src/app/index.php'
        source.parent.mkdir(parents=True)
        source.write_text('<?php echo "fixture"; ?>')
        vendor = self.root / 'src/vendor/bin'
        vendor.mkdir(parents=True)
        for tool in ('phpunit', 'phpstan'):
            (vendor / tool).write_text('<?php echo "synthetic ' + tool + ' check passed\\n"; ?>\n')
        shim = Path(self.tmp.name).parent / ('composer-shim-' + self.root.name)
        shim.mkdir()
        try:
            composer = shim / 'composer'
            composer.write_text('#!/bin/sh\necho "synthetic Composer validation"\n')
            composer.chmod(0o755)
            self.env['PATH'] = str(shim) + os.pathsep + self.env.get('PATH', '')
            self.git('add', '.')
            self.commit()
            result = self.start()
            self.assertEqual(result['outcome'], 'INCOMPLETE')  # reviewers still needed
            self.assertEqual({c['name'] for c in result['checks']}, {'php-test', 'php-analyse', 'composer-validate'})
            self.assertTrue(all(c['status'] == 'passed' and c['tool_receipt'] == 'bound' for c in result['checks']))
            self.record_fixture_reviews()
            self.assertEqual(self.cli(PR, 'check-only', '--resume', expected=0)[1]['outcome'], 'PASS')
            self.assertEqual(self.git('status', '--porcelain'), b'')
        finally:
            shutil.rmtree(shim)

    def _mirror_ci_fixture(self, with_wrapper=True):
        """General CI-in-container pattern, modelled on a real PHP service."""
        (self.root / '.gitignore').write_text('/src/vendor/\n')
        (self.root / 'composer.json').write_text(json.dumps({
            'config': {'vendor-dir': 'src/vendor'},
            'autoload': {'psr-4': {'Fixture\\\\': './src/app/'}},
            'require-dev': {'phpunit/phpunit': '^9', 'phpstan/phpstan': '^2', 'squizlabs/php_codesniffer': '^3'}
        }))
        (self.root / 'phpstan.neon').write_text('parameters:\n  level: 6\n')
        (self.root / 'src/app').mkdir(parents=True, exist_ok=True)
        (self.root / 'src/app/index.php').write_text('<?php echo "fixture"; ?>')
        workflow = self.root / '.github/workflows/ci-cd.yml'
        workflow.parent.mkdir(parents=True)
        statement = 'docker compose -f build.yml run --rm builder php src/vendor/bin/phpstan analyse --memory-limit=1G -c phpstan.neon -a src/vendor/autoload.php src/app'
        if with_wrapper:
            statement += '\n          docker compose -f build.yml run builder /opt/bin/test-code-style'
        workflow.write_text('jobs:\n  checks:\n    steps:\n      - name: Analysis\n        run: |\n          ' + statement + '\n')

    def test_ci_phpstan_command_preserves_full_configuration_and_analysis_path(self):
        self._mirror_ci_fixture()
        self.git('add', '.')
        self.commit()
        checks = {c['name']: c for c in self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']}
        self.assertEqual(checks['php-analyse']['argv'], [
            'php', 'src/vendor/bin/phpstan', 'analyse', '--memory-limit=1G',
            '-c', 'phpstan.neon', '-a', 'src/vendor/autoload.php', 'src/app'])
        self.assertIn('ci:', checks['php-analyse']['source'])
        self.assertIsNone(checks['php-lint']['argv'])
        self.assertIn('CI specifies', checks['php-lint']['reason'])

    def test_ci_wrapper_does_not_disappear_after_independent_reviews(self):
        if not shutil.which('php'):
            self.skipTest('PHP executable not available')
        self._mirror_ci_fixture()
        vendor = self.root / 'src/vendor'
        (vendor / 'bin').mkdir(parents=True)
        (vendor / 'bin/phpunit').write_text('<?php echo "tests passed\\n"; ?>')
        (vendor / 'bin/phpstan').write_text('<?php echo "analysis passed\\n"; ?>')
        (vendor / 'autoload.php').write_text('<?php // fixture autoload')
        shim = Path(self.tmp.name).parent / ('composer-ci-shim-' + self.root.name)
        shim.mkdir()
        try:
            executable = shim / 'composer'
            executable.write_text('#!/bin/sh\necho "composer validation passed"\n')
            executable.chmod(0o755)
            self.env['PATH'] = str(shim) + os.pathsep + self.env.get('PATH', '')
            self.git('add', '.')
            self.commit()
            report = self.start()
            checks = {x['name']: x for x in report['checks']}
            self.assertEqual(checks['php-analyse']['status'], 'passed')
            self.assertEqual(checks['php-analyse']['tool_receipt'], 'bound')
            self.assertEqual(checks['php-lint']['status'], 'unavailable')
            self.record_fixture_reviews()
            result = self.cli(PR, 'check-only', '--resume', expected=2)[1]
            self.assertEqual(result['outcome'], 'INCOMPLETE')
            self.assertTrue(any('php-lint' in reason for reason in result['reasons']))
        finally:
            shutil.rmtree(shim)

    def test_phpstan_fallback_uses_composer_autoload_paths_and_config(self):
        (self.root / 'composer.json').write_text(json.dumps({
            'config': {'vendor-dir': 'src/vendor'},
            'autoload': {'psr-4': {'Fixture\\\\': 'src/app/'}},
            'require-dev': {'phpstan/phpstan': '^2'}
        }))
        (self.root / 'src/app').mkdir(parents=True)
        (self.root / 'src/app/hello.php').write_text('<?php echo "hello"; ?>')
        (self.root / 'phpstan.neon').write_text('parameters:\n  level: 6\n')
        self.git('add', '.')
        self.commit()
        checks = {c['name']: c for c in self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']}
        self.assertEqual(checks['php-analyse']['argv'], [
            'php', 'src/vendor/bin/phpstan', 'analyse', '--no-progress', '-c', 'phpstan.neon', 'src/app'])

    def test_phpstan_config_paths_override_conventional_fallback(self):
        (self.root / 'composer.json').write_text(json.dumps({'require-dev': {'phpstan/phpstan': '^2'}}))
        (self.root / 'packages/example').mkdir(parents=True)
        (self.root / 'packages/example/file.php').write_text('<?php ?>')
        (self.root / 'phpstan.neon').write_text('parameters:\n  level: 6\n  paths:\n    - packages/example\n')
        self.git('add', '.')
        self.commit()
        checks = {c['name']: c for c in self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']}
        self.assertEqual(checks['php-analyse']['argv'][-1], 'packages/example')

    def test_phpstan_without_analysis_paths_fails_incomplete(self):
        (self.root / 'composer.json').write_text(json.dumps({'require-dev': {'phpstan/phpstan': '^2'}}))
        (self.root / 'phpstan.neon').write_text('parameters:\n  level: 6\n')
        self.git('add', '.')
        self.commit()
        checks = {c['name']: c for c in self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']}
        self.assertIsNone(checks['php-analyse']['argv'])
        self.assertIn('no discoverable first-party analysis paths', checks['php-analyse']['reason'])

    def test_unsafe_shell_in_ci_does_not_become_executed_check(self):
        self._mirror_ci_fixture(with_wrapper=False)
        workflow = self.root / '.github/workflows/ci-cd.yml'
        workflow.write_text(workflow.read_text().replace(' src/app', ' src/app; touch dangerous-file'))
        self.git('add', '.')
        self.commit()
        checks = {c['name']: c for c in self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']}
        self.assertIsNone(checks['php-analyse']['argv'])
        self.assertEqual(checks['php-analyse']['source'], 'ci-wrapper')
        self.assertFalse((self.root / 'dangerous-file').exists())

    def test_conflicting_ci_analyser_commands_require_an_explicit_choice(self):
        self._mirror_ci_fixture(with_wrapper=False)
        workflow = self.root / '.github/workflows/ci-cd.yml'
        workflow.write_text(workflow.read_text() +
            '          docker compose -f build.yml run builder php src/vendor/bin/phpstan analyse -c phpstan.neon src/app\n')
        self.git('add', '.')
        self.commit()
        checks = {c['name']: c for c in self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']}
        self.assertIsNone(checks['php-analyse']['argv'])
        self.assertEqual(checks['php-analyse']['source'], 'ci-ambiguous')

    def test_ci_analyser_with_missing_autoload_cannot_receive_a_pass_receipt(self):
        self._mirror_ci_fixture(with_wrapper=False)
        vendor = self.root / 'src/vendor/bin'
        vendor.mkdir(parents=True)
        (vendor / 'phpstan').write_text('<?php echo "fake green"; ?>')
        (vendor / 'phpunit').write_text('<?php echo "tests"; ?>')
        self.git('add', '.')
        self.commit()
        report = self.start()
        checks = {c['name']: c for c in report['checks']}
        self.assertEqual(checks['php-analyse']['status'], 'unavailable')
        self.assertIn('autoload', ' '.join(report['reasons']))
        self.assertNotEqual(checks['php-analyse']['tool_receipt'], 'bound')

    def test_composer_script_precedes_nonportable_ci_wrapper(self):
        self._mirror_ci_fixture()
        manifest = json.loads((self.root / 'composer.json').read_text())
        manifest['scripts'] = {'analyse': 'phpstan analyse src/app', 'lint': 'phpcs --standard=PSR12 src/app'}
        (self.root / 'composer.json').write_text(json.dumps(manifest))
        self.git('add', '.')
        self.commit()
        checks = {c['name']: c for c in self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']['checks']}
        self.assertEqual(checks['php-analyse']['argv'], ['composer', 'run-script', 'analyse'])
        self.assertEqual(checks['php-lint']['argv'], ['composer', 'run-script', 'lint'])

    def test_ignored_tool_change_invalidates_passed_check_receipt(self):
        path = self.root / 'src/vendor/bin/check.py'
        path.parent.mkdir(parents=True)
        (self.root / '.gitignore').write_text('/src/vendor/\n')
        path.write_text('print("first result")\n')
        self.configure([sys.executable, 'src/vendor/bin/check.py'])
        self.commit()
        first = self.start()
        self.assertEqual(first['checks'][0]['status'], 'passed')
        self.assertEqual(first['checks'][0]['tool_receipt'], 'bound')
        self.record_fixture_reviews()
        self.assertTrue(self.cli(LEDGER, 'gate', 'check', '--action', 'publish', expected=0)[1]['allowed'])
        path.write_text('print("changed runner")\n')
        old = self.cli(PR, 'check-only', '--resume', expected=2)[1]
        self.assertEqual(old['checks'][0]['tool_receipt'], 'stale')
        self.assertTrue(any('since verification' in r for r in old['reasons']))
        native = self.cli(LEDGER, 'gate', 'check', '--action', 'publish', expected=1)[1]
        self.assertFalse(native['allowed'])
        self.assertTrue(any('since verification' in s for s in native['reasons']))
        refreshed = self.cli(PR, 'check-only', '--resume', '--rerun-checks', expected=0)[1]
        self.assertEqual(refreshed['checks'][0]['status'], 'passed')
        self.assertEqual(refreshed['checks'][0]['tool_receipt'], 'bound')
        self.assertEqual(self.cli(PR, 'check-only', '--resume', expected=0)[1]['outcome'], 'PASS')

    def test_native_gate_rejects_correct_check_name_with_wrong_command(self):
        self.configure()
        self.commit()
        self.start()
        self.record_fixture_reviews()
        self.assertTrue(self.cli(LEDGER, 'gate', 'check', '--action', 'publish', expected=0)[1]['allowed'])
        self.cli(LEDGER, 'check', 'run', 'node-test', '--', sys.executable, '-c', 'print("not the agreed check")', expected=0)
        native = self.cli(LEDGER, 'gate', 'check', '--action', 'publish', expected=1)[1]
        self.assertFalse(native['allowed'])
        self.assertTrue(any('differs from the required' in s for s in native['reasons']))
        preflight = self.cli(PR, 'check-only', '--resume', expected=2)[1]
        self.assertTrue(any('differs from the required' in s for s in preflight['reasons']))

    def test_raw_check_output_log_is_private(self):
        self.configure()
        self.commit()
        data = self.start()
        logfile = Path(data['checks'][0]['log'])
        self.assertEqual(logfile.stat().st_mode & 0o077, 0)

    def test_optional_failed_check_is_advisory_not_gate_failure(self):
        self.configure()
        policy = self.root / '.agentic-dev-team/pr-checks.json'
        rules = json.loads(policy.read_text())
        rules['checks'].append({'name': 'advisory', 'argv': [sys.executable, '-c', 'raise SystemExit(2)'], 'required': False})
        policy.write_text(json.dumps(rules))
        self.git('add', '.')
        self.commit()
        data = self.start(expected=2)
        self.assertEqual(data['outcome'], 'INCOMPLETE')  # reviewers, not the optional failure
        self.assertIn('Optional check advisory did not pass', ' '.join(data['notes']))
        self.assertTrue(any(c['name'] == 'advisory' and c['status'] == 'failed' for c in data['checks']))

    def test_policy_refuses_shell_string_and_unjustified_na(self):
        self.configure()
        policy = self.root / '.agentic-dev-team/pr-checks.json'
        policy.write_text(json.dumps({'schema_version': 1, 'checks': [{'name': 'node-test', 'argv': 'sh -c dangerous'}]}))
        self.git('add', '.')
        self.commit()
        data = self.cli(PR, 'discover', '--base', 'master', expected=2)[1]
        self.assertIn('argument strings', data['reasons'][0])

    def test_resume_reruns_missing_check_when_tool_becomes_available(self):
        self.configure(['adt-fixture-tool', '--test'])
        self.commit()
        self.start()
        fixturebin = self.root / 'fixturebin'
        fixturebin.mkdir()
        command = fixturebin / 'adt-fixture-tool'
        command.write_text('#!/bin/sh\necho checked\n')
        command.chmod(0o755)
        # External fixturebin is a new untracked repo path; ignore it as a
        # local tool installation to preserve the source verification digest.
        import shutil
        install = Path(self.tmp.name).parent / ('adt-tool-' + self.root.name)
        install.mkdir()
        try:
            (install / 'adt-fixture-tool').write_text(command.read_text())
            (install / 'adt-fixture-tool').chmod(0o755)
            # Delete untracked fixture source before the resumed verification.
            command.unlink(); fixturebin.rmdir()
            self.env['PATH'] = str(install) + os.pathsep + self.env.get('PATH', '')
            resumed = self.cli(PR, 'check-only', '--resume', '--rerun-checks', expected=2)[1]
            self.assertEqual(resumed['checks'][0]['status'], 'passed')
            self.assertEqual(resumed['outcome'], 'INCOMPLETE')  # Reviews still needed.
        finally:
            shutil.rmtree(install)

    def test_direct_publication_policy_command_is_refused(self):
        self.configure(['gh', 'pr', 'create', '--title', 'unexpected'])
        self.commit()
        data = self.cli(PR, 'check-only', '--base', 'master', expected=2)[1]
        self.assertEqual(data['outcome'], 'INCOMPLETE')
        self.assertIn('cannot be a read-only check', data['reasons'][0])
        self.assertFalse((self.root / '.git/agentic-dev-team').exists())

    def test_suspicious_package_script_is_not_executed(self):
        (self.root / 'package.json').write_text(json.dumps({'scripts': {'test': 'gh pr create --title surprise'}}))
        self.git('add', '.')
        self.commit()
        report = self.cli(PR, 'discover', '--base', 'master', expected=0)[1]['discovery']
        result = next(c for c in report['checks'] if c['name'] == 'node-test')
        self.assertIsNone(result['argv'])
        self.assertIn('mutating/publishing', result['reason'])

    def test_test_that_mutates_tracked_file_is_not_a_success(self):
        self.configure([sys.executable, '-c', "from pathlib import Path; Path('README.md').write_text('bad change\\n')"])
        self.commit()
        result = self.start(expected=1)
        self.assertEqual(result['outcome'], 'FAIL')
        self.assertEqual(result['checks'][0]['status'], 'changed_snapshot')


if __name__ == '__main__':
    unittest.main()
