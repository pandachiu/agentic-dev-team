#!/usr/bin/env python3
"""Evidence-bound legacy plan -> build -> review coordinator (schema v2).

This coordinator never launches an agent, authenticates an approval, edits source,
creates a PR or deploys. Pre-v2 evidence is intentionally not promotable to PASS.
For new engineering work prefer adt_flow.py; this path remains supported for
previous adt_delivery.py users and is subject to the same fail-closed principles.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import uuid

from adt_runtime import Repo, Store, WorkflowError, digest, now, snapshot, tool_identity, validate_id

SCHEMA = 2
BAD = re.compile(r'(?i)(?:^|[/\\])(?:gh|git|aws|kubectl|terraform|helm|docker|npm|composer)$')
REVIEW_ROLES = ('correctness', 'quality')
PLAN_ROLES = ('acceptance', 'design')
REVIEW_TOKEN_PREFIX = 'ADT-Review-Token: '


def evidence(path):
    """Fingerprint a bounded, non-symlinked, single-linked regular file."""
    file = Path(path).expanduser().absolute()
    before = file.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 2_000_000:
        raise WorkflowError('Evidence must be a regular, non-symlinked, single-linked file of at most 2 MiB.')
    content = file.read_bytes()
    after = file.lstat()
    if (before.st_ino, before.st_mtime_ns, before.st_size) != (after.st_ino, after.st_mtime_ns, after.st_size):
        raise WorkflowError('Evidence changed during hashing; retry.')
    return {'path': str(file), 'sha256': hashlib.sha256(content).hexdigest(), 'mtime_ns': after.st_mtime_ns}


def sha(path):
    return evidence(path)['sha256']


def root(store):
    return store.base / 'delivery'


def load(store):
    path = root(store) / 'active.json'
    if not path.is_file() or path.is_symlink():
        raise WorkflowError('No active delivery workflow. Use start.')
    d = json.loads(path.read_text())
    if d.get('schema') != SCHEMA:
        raise WorkflowError('Legacy delivery evidence uses an unsafe receipt schema. Start a fresh v0.7.2 delivery run; v0.7.0/0.7.1 receipts cannot be promoted to PASS.')
    if d.get('repo') != str(store.repo.root) or d.get('git_dir') != str(store.repo.git_dir):
        raise WorkflowError('Delivery state identity does not match this worktree.')
    return d


def persist(store, d):
    directory = root(store)
    if directory.is_symlink():
        raise WorkflowError('Unsafe delivery state path.')
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    store.atomic(directory / 'active.json', d)


def check_scope(store, d, *, build=False):
    current = snapshot(store.repo)
    expected = d.get('build') if build else d['start']
    if not expected or current['head'] != expected['head'] or current['sha256'] != expected['snapshot']:
        context = 'Built' if build else 'Planning'
        raise WorkflowError(context + ' source HEAD/index/files changed; record fresh evidence.')
    return current


def contract_hash(d):
    return digest(d['required_checks'])


def review_bundle_hash(d):
    return digest({role: {k: r.get(k) for k in ('agent_id', 'verdict', 'sha256', 'plan_sha256', 'contracts_sha256', 'snapshot')}
                   for role, r in sorted(d['plan_reviews'].items())})


def planning_reasons(d):
    """Revalidate approval, plan and both plan-review reports even AFTER PASS."""
    gaps, failures = [], []
    plan = d.get('plan')
    if not plan:
        return ['Plan evidence is missing.'], failures
    try:
        if sha(plan['path']) != plan['sha256']:
            gaps.append('Approved plan changed or was replaced after review.')
    except (OSError, WorkflowError):
        gaps.append('Approved plan evidence missing or unsafe.')
    contracts = d.get('required_checks', {})
    if not contracts:
        gaps.append('No required check commands were declared before approval.')
    expected_contracts = contract_hash(d)
    seen_ids = set()
    for role in PLAN_ROLES:
        r = d.get('plan_reviews', {}).get(role)
        if not r:
            gaps.append('Missing ' + role + ' independent plan review.')
            continue
        if r.get('agent_id') in seen_ids or not r.get('agent_id'):
            gaps.append('Plan reviewer identities are not distinct and nonempty.')
        seen_ids.add(r.get('agent_id'))
        if r.get('plan_sha256') != plan['sha256'] or r.get('contracts_sha256') != expected_contracts or r.get('snapshot') != d['start']['snapshot']:
            gaps.append('Stale plan-review scope or check contract: ' + role)
        try:
            if sha(r['report']) != r['sha256']:
                gaps.append('Plan review report changed after acceptance: ' + role)
        except (OSError, WorkflowError, KeyError):
            gaps.append('Plan review report missing or unsafe: ' + role)
        if r.get('verdict') == 'changes':
            failures.append(role + ' plan reviewer requested changes.')
        elif r.get('verdict') != 'pass':
            gaps.append(role + ' plan review incomplete.')
    approval = d.get('approval')
    if not approval:
        gaps.append('Explicit plan approval has not been recorded.')
    else:
        if approval.get('plan_sha256') != plan['sha256']:
            gaps.append('Approved plan fingerprint differs from the recorded plan.')
        if approval.get('contracts_sha256') != expected_contracts:
            gaps.append('Required check contract changed after plan approval.')
        if approval.get('reviews_sha256') != review_bundle_hash(d):
            gaps.append('Planning review evidence changed after plan approval.')
    return gaps, failures


def report(store, d):
    gaps, failures = planning_reasons(d)
    phase = d['phase']
    if phase == 'review':
        build = d.get('build')
        if not build or build.get('cycle') != d.get('cycle') or not build.get('review_token'):
            gaps.append('Build revision or review token missing.')
        try:
            check_scope(store, d, build=True)
        except WorkflowError as exc:
            gaps.append(str(exc))
        for name, required_argv in d['required_checks'].items():
            c = d['checks'].get(name)
            if not c:
                gaps.append('Required check has no executed receipt: ' + name)
                continue
            if c.get('argv') != required_argv or c.get('contract_sha256') != contract_hash(d) or c.get('cycle') != d['cycle'] or not build or c.get('snapshot') != build['snapshot']:
                gaps.append('Check receipt mismatches the approved command, cycle or source: ' + name)
            if c.get('exit') != 0 or c.get('source_changed'):
                failures.append('Check failed or modified source: ' + name)
            if c.get('tool_error') or c.get('tool_before') != c.get('tool_after'):
                gaps.append('Check tool receipt missing or changed during execution: ' + name)
            else:
                try:
                    if tool_identity(store.repo, required_argv) != c.get('tool_after'):
                        gaps.append('Check launcher/script changed after verification: ' + name)
                except (OSError, WorkflowError) as exc:
                    gaps.append('Check tool is unavailable: ' + name + ' (' + str(exc) + ')')
        if not d['required_checks']:
            gaps.append('At least one required check contract is mandatory.')
        used = set()
        for role in REVIEW_ROLES:
            r = d['reviews'].get(role)
            if not r:
                gaps.append('Missing independent ' + role + ' build review.')
                continue
            if r.get('agent_id') in used or not r.get('agent_id') or r.get('agent_id') == d['owner']:
                gaps.append('Build review identities overlap with another reviewer or the writer.')
            used.add(r.get('agent_id'))
            if not build or r.get('snapshot') != build['snapshot'] or r.get('cycle') != d['cycle'] or r.get('review_token') != build['review_token']:
                gaps.append('Review belongs to a different build revision: ' + role)
            try:
                record = evidence(r['report'])
                if record['sha256'] != r['sha256']:
                    gaps.append('Build review report changed after review: ' + role)
                elif not build or REVIEW_TOKEN_PREFIX + build['review_token'] not in Path(r['report']).read_text().splitlines():
                    gaps.append('Review report missing this build revision token: ' + role)
            except (OSError, WorkflowError, UnicodeError, KeyError):
                gaps.append('Build review report unavailable: ' + role)
            if r.get('verdict') == 'changes':
                failures.append(role + ' reviewer requested changes.')
            elif r.get('verdict') != 'pass':
                gaps.append(role + ' review incomplete.')
    else:
        gaps.append('Workflow phase ' + phase + ' has not reached post-build review.')
    result = 'FAIL' if failures else 'INCOMPLETE' if gaps else 'PASS'
    return {'outcome': result, 'phase': phase, 'run_id': d['run_id'], 'failures': failures, 'gaps': gaps,
            'plan': d['plan'], 'plan_reviews': d['plan_reviews'], 'approval': d['approval'], 'cycle': d['cycle'], 'build': d['build'],
            'required_checks': d['required_checks'], 'checks': d['checks'], 'check_attempts': d['check_attempts'], 'reviews': d['reviews'],
            'limitations': 'Source and check receipts are locally bound. Agent IDs and approval are caller-attested, not host-authenticated; no PR/CI/hook enforcement.'}


def _checked_argv(argv):
    argv = list(argv[1:] if argv and argv[0] == '--' else argv)
    if not argv or BAD.search(Path(argv[0]).name):
        raise WorkflowError('Specify a safe inspected, non-publishing check command after --.')
    return argv


def run_command(args):
    repo = Repo(args.repo)
    store = Store(repo)
    with store.lock():
        if args.command == 'archive-legacy':
            if args.confirm != 'ARCHIVE-LEGACY':
                raise WorkflowError('Explicit --confirm ARCHIVE-LEGACY is required; evidence will be preserved, not promoted.')
            source = root(store) / 'active.json'
            if not source.is_file() or source.is_symlink():
                raise WorkflowError('No regular legacy delivery state to archive.')
            raw = source.read_bytes()
            prior = json.loads(raw)
            if prior.get('schema') != 1 or prior.get('repo') != str(repo.root) or prior.get('git_dir') != str(repo.git_dir):
                raise WorkflowError('Only an existing v0.7.0/0.7.1 delivery state in this worktree can be archived.')
            fingerprint = hashlib.sha256(raw).hexdigest()
            dest = root(store) / ('legacy-' + fingerprint[:16] + '.json')
            if dest.exists() or dest.is_symlink():
                raise WorkflowError('Archive collision; inspect existing legacy state before proceeding.')
            source.rename(dest)
            return {'outcome': 'INCOMPLETE', 'archived': str(dest), 'sha256': fingerprint,
                    'next': 'Start a new v0.7.2 delivery run; no old checks or reviews carry over.'}, 0
        if args.command == 'start':
            if (root(store) / 'active.json').exists():
                old = load(store)
                if old['phase'] != 'closed':
                    raise WorkflowError('An active delivery run exists. Close it explicitly before starting another.')
            base = repo.git('rev-parse', '--verify', args.base + '^{commit}').decode().strip()
            if not base or not args.goal.strip():
                raise WorkflowError('Explicit base and goal are required.')
            s = snapshot(repo)
            d = {'schema': SCHEMA, 'repo': str(repo.root), 'git_dir': str(repo.git_dir),
                 'run_id': uuid.uuid4().hex, 'phase': 'planning', 'goal': args.goal.strip(), 'base_sha': base,
                 'start': {'head': s['head'], 'snapshot': s['sha256']}, 'plan': None, 'plan_reviews': {},
                 'approval': None, 'owner': None, 'build': None, 'cycle': 0, 'last_build_snapshot': None,
                 'required_checks': {}, 'checks': {}, 'check_attempts': {}, 'reviews': {},
                 'retired_reviews': {role: [] for role in REVIEW_ROLES}, 'created': now()}
        else:
            d = load(store)
            if args.command == 'status':
                return report(store, d), 0
            if args.command == 'close':
                d['phase'] = 'closed'
                persist(store, d)
                return {'closed': True, 'run_id': d['run_id']}, 0
            if args.command == 'plan':
                if d['phase'] != 'planning':
                    raise WorkflowError('Plan only allowed during planning.')
                check_scope(store, d)
                d['plan'] = {'sha256': sha(args.file), 'path': str(Path(args.file).expanduser().absolute())}
                d['plan_reviews'] = {}
                d['required_checks'] = {}
                d['phase'] = 'plan-review'
            elif args.command == 'define-check':
                if d['phase'] != 'plan-review' or d['plan_reviews']:
                    raise WorkflowError('Define required checks before independent plan reviews; changes need a new plan review.')
                check_scope(store, d)
                validate_id(args.name)
                argv = _checked_argv(args.argv)
                d['required_checks'][args.name] = argv
            elif args.command == 'review-plan':
                if d['phase'] != 'plan-review' or args.role not in PLAN_ROLES:
                    raise WorkflowError('Plan reviews must occur in the plan-review stage.')
                check_scope(store, d)
                if args.role in d['plan_reviews']:
                    raise WorkflowError('Plan reviewer report already recorded; re-submit plan to re-review.')
                if not d['required_checks']:
                    raise WorkflowError('Declare at least one mandatory check before plan review.')
                if not d['plan'] or sha(d['plan']['path']) != d['plan']['sha256']:
                    raise WorkflowError('Plan file changed after recording.')
                if not args.agent_id.strip() or any(x['agent_id'] == args.agent_id for x in d['plan_reviews'].values()):
                    raise WorkflowError('Plan reviewers must have distinct observed native IDs.')
                d['plan_reviews'][args.role] = {
                    'agent_id': args.agent_id, 'verdict': args.verdict,
                    'report': str(Path(args.file).expanduser().absolute()), 'sha256': sha(args.file),
                    'plan_sha256': d['plan']['sha256'], 'contracts_sha256': contract_hash(d),
                    'snapshot': d['start']['snapshot']}
            elif args.command == 'approve':
                if d['phase'] != 'plan-review':
                    raise WorkflowError('Approval requires the plan-review stage.')
                check_scope(store, d)
                gaps, failures = planning_reasons({**d, 'approval': {'plan_sha256': d['plan']['sha256'], 'contracts_sha256': contract_hash(d), 'reviews_sha256': review_bundle_hash(d)}})
                if gaps or failures:
                    raise WorkflowError('Plan review/contract evidence invalid: ' + '; '.join(gaps + failures))
                if not args.note.strip():
                    raise WorkflowError('An explicit human approval note is required.')
                d['approval'] = {'note': args.note, 'plan_sha256': d['plan']['sha256'],
                                 'contracts_sha256': contract_hash(d), 'reviews_sha256': review_bundle_hash(d),
                                 'recorded_at': now(), 'caller_attested': True}
                d['phase'] = 'approved'
            elif args.command == 'begin-build':
                if d['phase'] != 'approved':
                    raise WorkflowError('Only approved plans enter build.')
                check_scope(store, d)
                gaps, failures = planning_reasons(d)
                if gaps or failures:
                    raise WorkflowError('Planning evidence stale: ' + '; '.join(gaps + failures))
                if args.owner in {v['agent_id'] for v in d['plan_reviews'].values()}:
                    raise WorkflowError('Writer cannot be an independent plan reviewer.')
                if not args.owner.strip():
                    raise WorkflowError('A named implementation owner is required.')
                d['owner'] = args.owner
                d['phase'] = 'building'
            elif args.command == 'complete-build':
                if d['phase'] != 'building' or args.owner != d['owner']:
                    raise WorkflowError('Build completion requires its named writer.')
                gaps, failures = planning_reasons(d)
                if gaps or failures:
                    raise WorkflowError('Planning evidence stale: ' + '; '.join(gaps + failures))
                s = snapshot(repo)
                if s['sha256'] == d['start']['snapshot'] or (d['last_build_snapshot'] and s['sha256'] == d['last_build_snapshot']):
                    raise WorkflowError('Build/revision produced no changed source snapshot; cannot certify.')
                d['cycle'] += 1
                d['build'] = {'head': s['head'], 'snapshot': s['sha256'], 'owner': args.owner,
                              'at': now(), 'review_token': uuid.uuid4().hex, 'cycle': d['cycle']}
                d['checks'] = {}
                d['check_attempts'] = {}
                d['reviews'] = {}
                d['phase'] = 'review'
            elif args.command == 'check':
                if d['phase'] != 'review':
                    raise WorkflowError('Checks only allowed after build.')
                check_scope(store, d, build=True)
                gaps, failures = planning_reasons(d)
                if gaps or failures:
                    raise WorkflowError('Approved planning evidence is stale: ' + '; '.join(gaps + failures))
                if args.name not in d['required_checks']:
                    raise WorkflowError('Check is not in the pre-approved required check contract: ' + args.name)
                argv = _checked_argv(args.argv)
                if argv != d['required_checks'][args.name]:
                    raise WorkflowError('Check command differs from the approved check contract for ' + args.name)
                before = snapshot(repo)
                tool_error = None
                tool_before = tool_after = None
                try:
                    tool_before = tool_identity(repo, argv)
                except (WorkflowError, OSError) as exc:
                    tool_error = str(exc)
                try:
                    proc = subprocess.run(argv, cwd=repo.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        timeout=args.timeout, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', GIT_TERMINAL_PROMPT='0')) if tool_before else None
                    exitcode = proc.returncode if proc else 125
                except (OSError, subprocess.TimeoutExpired):
                    exitcode = 125
                    proc = None
                after = snapshot(repo)
                changed = before['sha256'] != after['sha256']
                if tool_before:
                    try:
                        tool_after = tool_identity(repo, argv)
                    except (WorkflowError, OSError) as exc:
                        tool_error = str(exc)
                entry = {'name': args.name, 'argv': argv, 'exit': exitcode, 'source_changed': changed,
                         'output_sha256': hashlib.sha256(proc.stdout if proc else b'').hexdigest(),
                         'snapshot': before['sha256'], 'cycle': d['cycle'], 'contract_sha256': contract_hash(d),
                         'tool_error': tool_error, 'tool_before': tool_before, 'tool_after': tool_after,
                         'at': now(), 'attempt_id': uuid.uuid4().hex}
                d['check_attempts'].setdefault(args.name, []).append(entry)
                d['checks'][args.name] = entry
                if changed:
                    d['reviews'] = {}
            elif args.command == 'review-build':
                if d['phase'] != 'review' or args.role not in REVIEW_ROLES:
                    raise WorkflowError('Post-build review only allowed during review.')
                check_scope(store, d, build=True)
                gaps, failures = planning_reasons(d)
                if gaps or failures:
                    raise WorkflowError('Approved planning evidence is stale: ' + '; '.join(gaps + failures))
                if args.role in d['reviews']:
                    raise WorkflowError('Review already recorded for this role/cycle; revise before replacing it.')
                if not args.agent_id.strip() or args.agent_id == d['owner'] or any(r['agent_id'] == args.agent_id for r in d['reviews'].values()):
                    raise WorkflowError('Independent reviewer identities must be distinct from the writer and each other.')
                item = evidence(args.file)
                if item['sha256'] in d['retired_reviews'][args.role]:
                    raise WorkflowError('Historical review report reused after revision; dispatch fresh reviewers.')
                token = d['build']['review_token']
                try:
                    lines = Path(args.file).read_text().splitlines()
                except UnicodeError as exc:
                    raise WorkflowError('Review report is not readable text.') from exc
                if REVIEW_TOKEN_PREFIX + token not in lines:
                    raise WorkflowError('Review report is not bound to this build revision token.')
                d['reviews'][args.role] = {'agent_id': args.agent_id, 'verdict': args.verdict,
                    'report': item['path'], 'sha256': item['sha256'], 'snapshot': d['build']['snapshot'],
                    'cycle': d['cycle'], 'review_token': token}
            elif args.command == 'revise':
                if d['phase'] != 'review':
                    raise WorkflowError('Revisions only allowed after build review.')
                gaps, failures = planning_reasons(d)
                if gaps or failures:
                    raise WorkflowError('Approved planning evidence is stale: ' + '; '.join(gaps + failures))
                d['last_build_snapshot'] = d['build']['snapshot']
                for role, r in d['reviews'].items():
                    d['retired_reviews'][role].append(r['sha256'])
                d['phase'] = 'building'
                d['checks'] = {}
                d['check_attempts'] = {}
                d['reviews'] = {}
                d['build'] = None
            else:
                raise WorkflowError('Unknown command.')
        persist(store, d)
        result = report(store, d)
        if args.command == 'check':
            c = d['checks'][args.name]
            return result, 1 if c['exit'] or c['source_changed'] or c['tool_error'] or c['tool_before'] != c['tool_after'] else 0
        return result, 0


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', default='.')
    c = p.add_subparsers(dest='command', required=True)
    x = c.add_parser('start'); x.add_argument('--base', required=True); x.add_argument('--goal', required=True)
    x = c.add_parser('archive-legacy'); x.add_argument('--confirm', required=True, help='Exactly ARCHIVE-LEGACY; moves old state to a preserved Git-metadata archive.')
    x = c.add_parser('plan'); x.add_argument('--file', required=True)
    x = c.add_parser('define-check'); x.add_argument('--name', required=True); x.add_argument('argv', nargs=argparse.REMAINDER)
    x = c.add_parser('review-plan'); x.add_argument('--role', choices=list(PLAN_ROLES), required=True)
    x.add_argument('--agent-id', required=True); x.add_argument('--file', required=True); x.add_argument('--verdict', choices=['pass', 'changes', 'incomplete'], required=True)
    x = c.add_parser('approve'); x.add_argument('--note', required=True)
    x = c.add_parser('begin-build'); x.add_argument('--owner', required=True)
    x = c.add_parser('complete-build'); x.add_argument('--owner', required=True)
    x = c.add_parser('check'); x.add_argument('--name', required=True); x.add_argument('--timeout', type=int, default=90); x.add_argument('argv', nargs=argparse.REMAINDER)
    x = c.add_parser('review-build'); x.add_argument('--role', choices=list(REVIEW_ROLES), required=True)
    x.add_argument('--agent-id', required=True); x.add_argument('--file', required=True); x.add_argument('--verdict', choices=['pass', 'changes', 'incomplete'], required=True)
    c.add_parser('revise'); c.add_parser('status'); c.add_parser('close')
    return p


def main():
    try:
        out, code = run_command(parser().parse_args())
        print(json.dumps(out, indent=2))
        return code
    except (WorkflowError, ValueError, FileNotFoundError, UnicodeError) as exc:
        print(json.dumps({'outcome': 'INCOMPLETE', 'error': str(exc)}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
