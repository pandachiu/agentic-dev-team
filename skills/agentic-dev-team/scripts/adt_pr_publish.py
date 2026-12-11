"""Explicit, fail-closed local PR publication for an approved ADT preflight.

This module is imported by adt_pr.py. It performs no network writes unless
create() has validated an active PASS gate and explicit user-supplied title/body.
It deliberately does not push, merge, enable auto-merge, deploy or change CI.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlparse

from adt_runtime import Store, WorkflowError, gate_reasons, snapshot, now

MAX_BODY_BYTES = 256 * 1024
MAX_TITLE_CHARS = 120


def _read_body(path):
    file = Path(path)
    if file.is_symlink() or not file.is_file():
        raise WorkflowError('PR body file must be a regular, non-symlinked file.')
    before = file.stat()
    if before.st_size == 0 or before.st_size > MAX_BODY_BYTES:
        raise WorkflowError('PR body must be 1 byte to 256 KiB long.')
    body = file.read_bytes()
    after = file.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise WorkflowError('PR body changed during inspection.')
    try:
        text = body.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise WorkflowError('PR body must be UTF-8.') from exc
    if not text.strip() or '\x00' in text:
        raise WorkflowError('PR body must contain non-empty UTF-8 text without NUL.')
    # Warn on accidental issue closing syntax; never fabricate intent to close.
    return body, hashlib.sha256(body).hexdigest()


def _branch(repo, value):
    if not value or value.startswith('-') or '\x00' in value or value == 'HEAD':
        raise WorkflowError('Provide an explicit, valid PR target branch name.')
    cmd = ['git', '-c', 'core.fsmonitor=false', '-C', str(repo.root), 'check-ref-format', '--branch', value]
    result = subprocess.run(cmd, env=repo.env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=15)
    if result.returncode != 0:
        raise WorkflowError('Invalid PR target branch: ' + result.stderr.decode(errors='replace').strip()[:300])
    return value


def _network_git_env(repo):
    # Repo.env disables all transport for local inspection. Remote HEAD
    # verification needs a narrowly limited read-only Git transport.
    return dict(repo.env, GIT_ALLOW_PROTOCOL='https:ssh:file')


def _remote_head(repo, remote, branch):
    """Read exact advertised remote head, without fetching or changing Git."""
    if not remote or remote.startswith('-') or '\x00' in remote or '/' in remote:
        raise WorkflowError('Remote must be a configured Git remote name.')
    if not repo.git('remote', 'get-url', remote, allow_failure=True).strip():
        raise WorkflowError(f'Git remote {remote!r} is not configured.')
    ref = 'refs/heads/' + branch
    cmd = ['git', '-c', 'core.fsmonitor=false', '-C', str(repo.root), 'ls-remote', '--heads', remote, ref]
    try:
        proc = subprocess.run(cmd, env=_network_git_env(repo), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35)
    except subprocess.TimeoutExpired as exc:
        raise WorkflowError('Timed out inspecting remote branch heads. No PR was created.') from exc
    if proc.returncode != 0:
        raise WorkflowError(f'Cannot inspect {remote}/{branch}: ' + proc.stderr.decode(errors='replace').strip()[:350])
    rows = proc.stdout.decode(errors='replace').splitlines()
    refs = [row.split('\t', 1)[0] for row in rows if row.endswith('\t' + ref)]
    if len(refs) != 1 or not re.fullmatch('[0-9a-fA-F]{40}', refs[0]):
        raise WorkflowError(f'Expected one remote branch {remote}/{branch}; found {len(refs)}. No implicit push/fetch.')
    return refs[0].lower()


def _github_repo(repo, remote):
    """Bind PR operations to the GitHub repository in the literal remote URL.

    Git's `remote get-url` expands `insteadOf` rewrites, so read its configured
    URL to avoid accidentally selecting a different gh repository/host.
    """
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', remote):
        raise WorkflowError('Invalid remote name for PR publication.')
    raw = repo.git('config', '--get', 'remote.' + remote + '.url', allow_failure=True).decode().strip()
    if not raw:
        raise WorkflowError(f'Missing literal URL for remote {remote!r}.')
    host, path = None, None
    if re.match(r'^(?:git|ssh)@[^:]+:', raw):
        left, path = raw.split(':', 1)
        host = left.split('@', 1)[1]
    else:
        parsed = urlparse(raw)
        if parsed.scheme not in {'https', 'ssh'} or not parsed.hostname or parsed.query or parsed.fragment:
            raise WorkflowError('PR publication requires an HTTPS or SSH GitHub remote URL with an unambiguous owner/repository.')
        host, path = parsed.hostname, parsed.path.lstrip('/')
    host = host.lower()
    path = path.removesuffix('.git').strip('/')
    parts = path.split('/')
    if len(parts) != 2 or any(not re.fullmatch(r'[A-Za-z0-9_.-]+', part) or part in {'.', '..'} for part in parts):
        raise WorkflowError('Git remote URL must identify a single owner/repository.')
    name = '/'.join(parts)
    return (name if host == 'github.com' else host + '/' + name), host, name


def _gh(args, repo, gh_path):
    cmd = [gh_path, *args]
    env = dict(_network_git_env(repo), GH_PROMPT_DISABLED='1')
    try:
        p = subprocess.run(cmd, cwd=repo.root, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
    except subprocess.TimeoutExpired as exc:
        raise WorkflowError('GitHub CLI timed out; inspect GitHub for a possible PR before retrying.') from exc
    if p.returncode != 0:
        raise WorkflowError(f'GitHub CLI {" ".join(args[:2])} failed: ' + p.stderr.decode(errors='replace').strip()[:350])
    return p.stdout.decode(errors='replace').strip()


def _checked_json(text, context):
    try:
        value = json.loads(text)
    except ValueError as exc:
        raise WorkflowError(f'{context} returned invalid JSON; inspect GitHub before retrying.') from exc
    return value


def _gate(store, state, render):
    store.require_active(state)
    report = render(store, state)
    if report['outcome'] != 'PASS':
        raise WorkflowError('Preflight gate is ' + report['outcome'] + ': ' + '; '.join(report['reasons'][:8]))
    reasons = gate_reasons(state, store.repo, 'publish')
    if reasons:
        raise WorkflowError('Native publication gate denied: ' + '; '.join(reasons[:8]))
    return report


def create(args, render):
    """Create a PR, and return an exact verified result or a qualified failure.

    Caller must explicitly authorise publication before executing this command.
    The create subcommand itself is the programmatic opt-in; no auto-push.
    """
    from adt_pr import validate_existing_preflight

    from adt_runtime import Repo
    repo = Repo(args.repo)
    store = Store(repo)
    state = store.load(args.run)
    report = _gate(store, state, render)
    scope, _ = validate_existing_preflight(store, state)
    if not scope['branch'] or scope['branch'] in {'master', 'main'}:
        raise WorkflowError('PR candidate must be checked out on a named non-mainline branch.')
    if state['preflight'].get('publication', {}).get('status') == 'created':
        record = state['preflight']['publication']
        raise WorkflowError(f'PR already created by this preflight: {record.get("url", "unknown URL")}. No duplicate creation.')
    if not args.title.strip() or len(args.title) > MAX_TITLE_CHARS or '\n' in args.title or '\x00' in args.title:
        raise WorkflowError('PR title must be a single non-empty line of at most 120 characters.')
    if args.expected_head != scope['head_sha']:
        raise WorkflowError('Explicit expected PR head does not match the reviewed candidate commit.')
    target = _branch(repo, args.target_base)
    if target == scope['branch']:
        raise WorkflowError('PR target must differ from candidate branch.')
    body, body_sha = _read_body(args.body_file)
    remote_base_sha = _remote_head(repo, args.remote, target)
    remote_head_sha = _remote_head(repo, args.remote, scope['branch'])
    if remote_base_sha != scope['base_sha']:
        raise WorkflowError(f'Target branch {args.remote}/{target} is {remote_base_sha}; reviewed base was {scope["base_sha"]}. Refresh/reconcile the candidate and rerun preflight against the current PR target.')
    if remote_head_sha != scope['head_sha']:
        raise WorkflowError(f'Remote head {args.remote}/{scope["branch"]} is {remote_head_sha}; reviewed candidate was {scope["head_sha"]}. Push explicitly after a valid gate and retry; no automatic push.')
    gh_repo, gh_host, gh_repo_path = _github_repo(repo, args.remote)
    gh_path = shutil.which('gh')
    if not gh_path:
        raise WorkflowError('gh CLI unavailable. No PR created. Install/configure and authenticate it separately.')
    # The user-supplied repository must match the checked-out Git remote; no
    # implicit forks, retargeting, force pushes or other network mutations.
    existing = _checked_json(_gh(['pr', 'list', '--head', scope['branch'], '--base', target,
                                  '--state', 'open', '--repo', gh_repo, '--json', 'url,headRefOid,baseRefName,headRefName'], repo, gh_path), 'gh pr list')
    if not isinstance(existing, list):
        raise WorkflowError('gh pr list must return a JSON array; no PR created.')
    if existing:
        urls = [str(p.get('url')) for p in existing if isinstance(p, dict)]
        raise WorkflowError('An open PR already exists for this branch/base: ' + ', '.join(urls[:3]) + '. Refusing duplicate.')
    # Final local validation immediately before invoking the publishing call.
    state = store.load(state['run_id'])
    _gate(store, state, render)
    validate_existing_preflight(store, state)
    if hashlib.sha256(_read_body(args.body_file)[0]).hexdigest() != body_sha:
        raise WorkflowError('PR body changed before publication.')
    # Remote state may move after this check; the post-create inspection
    # distinguishes PR creation from verified readiness.
    if _remote_head(repo, args.remote, target) != scope['base_sha'] or _remote_head(repo, args.remote, scope['branch']) != scope['head_sha']:
        raise WorkflowError('Remote branch changed during PR preparation. No PR created.')
    if args.verify_only:
        return {'outcome': 'PASS', 'published': False, 'mode': 'verify-only', 'run_id': state['run_id'],
                'head_sha': scope['head_sha'], 'target_base': target,
                'target_base_sha': scope['base_sha'], 'remote': args.remote, 'github_repo': gh_repo,
                'note': 'Local preflight, remote refs and existing PR check passed. No GitHub PR was created. Revalidation is mandatory for later actual creation.'}
    commands = ['pr', 'create', '--base', target, '--head', scope['branch'], '--title', args.title,
                '--body-file', str(Path(args.body_file).resolve()), '--repo', gh_repo]
    if args.draft:
        commands.append('--draft')
    try:
        created_out = _gh(commands, repo, gh_path)
    except WorkflowError as exc:
        # It may have been created remotely before the subprocess failed or
        # timed out. Caller must reconcile GitHub state before retrying.
        return {'outcome': 'INCOMPLETE', 'published': 'unknown', 'run_id': state['run_id'],
                'reasons': [str(exc)], 'note': 'Check GitHub for a created PR before retrying; no automatic retry.'}
    urls = re.findall(r'https?://[^\s<>]+/pull/\d+(?:\S*)?', created_out)
    if len(urls) != 1:
        return {'outcome': 'INCOMPLETE', 'published': 'unknown', 'run_id': state['run_id'],
                'reasons': ['gh pr create returned success but did not provide one verifiable PR URL. Check GitHub before retrying.'],
                'raw_output_excerpt': created_out[:250]}
    url = urls[0].rstrip(').,')
    expected_prefix = f'https://{gh_host}/{gh_repo_path}/pull/'
    if not url.lower().startswith(expected_prefix.lower()) or not url[len(expected_prefix):].isdigit():
        return {'outcome': 'INCOMPLETE', 'published': 'unknown', 'url': url, 'run_id': state['run_id'],
                'reasons': ['gh pr create returned a URL outside the verified Git remote repository. Reconcile GitHub state before retrying.']}
    try:
        detail = _checked_json(_gh(['pr', 'view', url, '--repo', gh_repo, '--json', 'url,headRefOid,baseRefName,headRefName,state,isDraft,autoMergeRequest'], repo, gh_path), 'gh pr view')
        if not isinstance(detail, dict):
            raise WorkflowError('PR inspection did not return a JSON object.')
        actual_url = detail.get('url')
        if actual_url != url or detail.get('headRefOid') != scope['head_sha'] or detail.get('headRefName') != scope['branch'] or detail.get('baseRefName') != target:
            raise WorkflowError('Created PR metadata does not match reviewed candidate HEAD/branch or target base.')
        if detail.get('isDraft') != bool(args.draft):
            raise WorkflowError('Created PR draft status differs from the requested status.')
        if detail.get('state') != 'OPEN':
            raise WorkflowError('Created PR is not open. Its state must be reviewed.')
        if detail.get('autoMergeRequest') is not None:
            raise WorkflowError('Created PR unexpectedly has auto-merge enabled; investigate and disable before claiming gate success.')
        # After successful creation, source changes cannot retroactively make
        # a published PR match the old review. Surface such drift explicitly.
        current = snapshot(repo)
        if current['head'] != scope['head_sha']:
            raise WorkflowError('Local HEAD changed while PR was being created. Recheck the PR before treating it as ready.')
        fresh = store.load(state['run_id'])
        _gate(store, fresh, render)
        if _remote_head(repo, args.remote, target) != scope['base_sha'] or _remote_head(repo, args.remote, scope['branch']) != scope['head_sha']:
            raise WorkflowError('Remote target/head moved during PR creation; re-verify PR readiness.')
    except (WorkflowError, OSError, ValueError) as exc:
        return {'outcome': 'INCOMPLETE', 'published': True, 'url': url, 'run_id': state['run_id'],
                'reasons': [str(exc)], 'note': 'PR exists, but post-create verification is incomplete; do not claim readiness or auto-close it.'}
    # Record successful publication outside the source checkout (Git metadata).
    try:
        with store.lock():
            latest = store.load(state['run_id'])
            store.require_active(latest)
            latest['preflight']['publication'] = {'status': 'created', 'url': url, 'target_base': target,
                                                  'base_sha': scope['base_sha'], 'head_sha': scope['head_sha'],
                                                  'body_sha256': body_sha, 'draft': bool(args.draft), 'created_at': now()}
            store.save(latest, 'PR created and remotely inspected')
    except (WorkflowError, OSError, ValueError, KeyError) as exc:
        return {'outcome': 'INCOMPLETE', 'published': True, 'url': url, 'run_id': state['run_id'],
                'reasons': ['PR created but local evidence recording failed: ' + str(exc)]}
    return {'outcome': 'PASS', 'published': True, 'url': url, 'run_id': state['run_id'],
            'head_sha': scope['head_sha'], 'target_base': target, 'target_base_sha': scope['base_sha'],
            'draft': bool(args.draft), 'auto_merge': False,
            'evidence': 'current native preflight gate, matching remote refs and inspected PR metadata',
            'limitations': 'no CI integration or branch protection; local cooperative enforcement only'}
