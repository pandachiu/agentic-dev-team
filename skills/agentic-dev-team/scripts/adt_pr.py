#!/usr/bin/env python3
"""Evidence-based PR preflight and explicitly authorised local PR creation.

check-only records executed checks and native reviewer attestations; create
requires a current PASS and matching remote candidate/target-base heads, then
verifies the resulting PR. It never pushes, merges, deploys or enables auto-merge.

This is cooperative local enforcement, not CI or branch protection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import stat
import sys
from types import SimpleNamespace

from adt_runtime import (
    Repo, Store, WorkflowError, brief_snapshot, create_run, execute_check,
    gate_reasons, now, preflight_check_problem, snapshot, tool_identity, validate_id,
)

POLICY_FILE = Path('.agentic-dev-team/pr-checks.json')
DEFAULT_ROLES = ('correctness', 'delivery')
NAME_RE = re.compile(r'^[a-z][a-z0-9-]{0,63}$')
# Minimal fail-closed screen, not a shell parser or sandbox. Project scripts
# must still be inspected and executed in isolated environments.
RISKY_SCRIPT = re.compile(r'(?i)\b(?:gh\s+pr\s+(?:create|merge)|git\s+(?:push|commit|reset|clean)|aws\b|kubectl\b|terraform\s+(?:apply|destroy)|helm\s+(?:install|upgrade)|docker\s+(?:push|compose\s+up)|npm\s+(?:install|ci|publish)|composer\s+(?:install|update|require))\b')


def risky_command(argv):
    if not argv:
        return None
    name = Path(argv[0]).name.lower()
    args = [a.lower() for a in argv[1:]]
    if name in {'gh', 'aws', 'kubectl', 'helm', 'terraform', 'pulumi', 'az', 'gcloud', 'doctl'}:
        return f'Direct cloud, PR or infrastructure command {name!r} cannot be a read-only check.'
    if name in {'docker', 'podman'}:
        return f'Container command {name!r} needs a separately reviewed isolated check policy.'
    if name == 'git' and args[:1] not in [['diff'], ['status'], ['rev-parse'], ['ls-files'], ['show']]:
        return 'Only read-only Git inspection commands can be used as checks.'
    if name in {'npm', 'pnpm', 'yarn', 'bun'} and args[:1] in [['publish'], ['install'], ['add'], ['ci'], ['remove'], ['upgrade'], ['update']]:
        return f'Package mutation through {name!r} is prohibited in check-only mode.'
    if name == 'composer' and args[:1] in [['install'], ['update'], ['require'], ['remove'], ['self-update']]:
        return 'Composer dependency mutations are prohibited in check-only mode.'
    return None


def checked_script(scripts, name, spec_name, argv):
    value = scripts.get(name)
    if RISKY_SCRIPT.search(json.dumps(value, ensure_ascii=True)):
        return check(spec_name, reason=f'Configured script {name!r} appears to call a mutating/publishing command; inspect it and supply a safe repository policy override.')
    return check(spec_name, argv)


def read_json(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, UnicodeError) as exc:
        raise WorkflowError(f'Cannot parse {path}: {exc}') from exc
    if not isinstance(value, dict):
        raise WorkflowError(f'{path} must contain a JSON object.')
    return value


def local_ref(repo, ref):
    if not ref or ref.startswith('-') or '\0' in ref:
        raise WorkflowError('Supply a non-empty Git ref or commit SHA for the comparison base.')
    value = repo.git('rev-parse', '--verify', ref + '^{commit}', allow_failure=True).decode().strip()
    if not value:
        raise WorkflowError(f'Comparison ref {ref!r} is unavailable locally. Fetch it separately and retry; no implicit fetch is performed.')
    return value


def repo_context(repo, base_ref, expected_head=None):
    head = repo.head()
    if head == 'UNBORN':
        raise WorkflowError('Repository has no committed HEAD.')
    if expected_head:
        expected = local_ref(repo, expected_head)
        if head != expected:
            raise WorkflowError(f'Current HEAD {head} does not match the pinned candidate {expected}. Review in an isolated worktree at the intended commit.')
    base = local_ref(repo, base_ref)
    if base == head:
        raise WorkflowError('Candidate HEAD equals the comparison baseline; no PR delta to verify.')
    ancestry = _git_status(repo, 'merge-base', '--is-ancestor', base, head)
    if ancestry != 0:
        raise WorkflowError(f'Comparison base {base} is not an ancestor of HEAD {head}. Select the recorded original baseline; do not silently substitute a merge base.')
    if repo.git('status', '--porcelain', '--untracked-files=normal').strip():
        raise WorkflowError('Working tree is not clean. Use an isolated clean worktree for PR preflight; no files were staged or changed.')
    branch = repo.git('symbolic-ref', '--quiet', '--short', 'HEAD', allow_failure=True).decode().strip()
    delta = repo.git('diff', '--binary', '--no-ext-diff', '--no-textconv', base, head)
    count = len(repo.git('diff', '--name-only', '-z', base, head).split(b'\0')) - 1
    if count <= 0:
        raise WorkflowError('No changed files between the requested base and candidate HEAD.')
    return {'base_ref': base_ref, 'base_sha': base, 'head_sha': head, 'branch': branch or None,
            'diff_sha256': hashlib.sha256(delta).hexdigest(), 'changed_files': count}


def _git_status(repo, *args):
    import subprocess
    p = subprocess.run(['git', '-c', 'core.fsmonitor=false', '-C', str(repo.root), *args],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=repo.env)
    return p.returncode


def check(name, argv=None, source='discovery', required=True, reason=None):
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise WorkflowError(f'Invalid check name {name!r}; use lowercase letters, numbers and hyphens.')
    if argv is not None and (not isinstance(argv, list) or not argv or any(not isinstance(s, str) or not s or '\0' in s for s in argv)):
        raise WorkflowError(f'Check {name} must use a non-empty array of argument strings, not a shell command.')
    prohibited = risky_command(argv)
    if prohibited:
        raise WorkflowError(f'Check {name}: {prohibited}')
    return {'name': name, 'argv': argv, 'required': required, 'source': source, 'reason': reason}


def first_script(scripts, names):
    for name in names:
        value = scripts.get(name)
        if isinstance(value, (str, list)) and value:
            return name
    return None


def composer_vendor_bin(repo, manifest, tool):
    """Resolve Composer's configured vendor-dir, not an assumed vendor/bin.

    Composer paths are relative to the directory containing composer.json.
    The current preflight discovers a root composer.json only; nested
    applications need a declared check policy until workdir support exists.
    """
    config = manifest.get('config') or {}
    if not isinstance(config, dict):
        raise WorkflowError('composer.json config must be an object.')
    vendor = config.get('vendor-dir', 'vendor')
    if not isinstance(vendor, str) or not vendor.strip() or '${' in vendor or '{' in vendor or '\0' in vendor:
        raise WorkflowError('Cannot safely resolve composer.json config.vendor-dir. Use a literal in-repository path.')
    invocation_path = repo.root / vendor / 'bin' / tool
    if not invocation_path.resolve().is_relative_to(repo.root):
        raise WorkflowError('Composer vendor-dir resolves outside this repository. Supply a reviewed, isolated policy check.')
    # Preserve the Composer bin proxy path: an installed proxy may be a symlink
    # to a different internal file, and directly invoking that target can
    # change its bootstrap semantics.
    return Path(os.path.relpath(invocation_path, repo.root)).as_posix()


def ci_shell_lines(repo):
    """Read CI recipes as evidence, never execute them as shell commands.

    The scanner is intentionally conservative: only a standalone, literal
    tool invocation can become a coordinator command. For non-portable CI
    wrappers we return an unavailable check rather than claiming equivalence.
    """
    ci = repo.root / '.github' / 'workflows'
    paths = []
    if ci.is_dir() and not ci.is_symlink():
        paths.extend(p for p in sorted(ci.iterdir()) if p.suffix in {'.yml', '.yaml'} and p.is_file() and not p.is_symlink())
    gitlab = repo.root / '.gitlab-ci.yml'
    if gitlab.is_file() and not gitlab.is_symlink():
        paths.append(gitlab)
    for path in paths:
        # Avoid parsing generated or unbounded CI artefacts.
        if path.stat().st_size > 1024 * 1024:
            continue
        for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
            value = line.strip()
            if value.startswith('- run:'):
                value = value[6:].strip()
            elif value.startswith('run:'):
                value = value[4:].strip()
            elif value.startswith('- script:'):
                value = value[9:].strip()
            elif value.startswith('- '):
                value = value[2:].strip()
            if not value or value.startswith('#'):
                continue
            yield path.relative_to(repo.root).as_posix(), value


def _ci_inner_command(line, tool, vendor_bin):
    """Extract only a literal tool argv, including from Docker CI wrappers.

    Never run Docker or the surrounding CI shell. This extraction is valid for
    tools available in the local check environment; container equivalence is
    a separate reviewer concern.
    """
    if re.search(r'[;&|`<>$\\]', line) or '\x00' in line:
        return None
    try:
        words = shlex.split(line, comments=True)
    except ValueError:
        return None
    if not words:
        return None
    if words[0] not in {'php', 'docker', 'podman'} and Path(words[0]).name not in {tool, tool + '.phar'}:
        return None
    for i, word in enumerate(words):
        if word in {'php', 'php8', 'php8.5'} and i + 1 < len(words) and Path(words[i + 1]).name in {tool, tool + '.phar'}:
            prefix = words[:i]
            if prefix and (prefix[0] not in {'docker', 'podman'} or 'run' not in prefix):
                continue
            if tool == 'phpstan' and 'analyse' not in words[i + 2: i + 5]:
                continue
            if words[i + 1].lstrip('./') != vendor_bin.lstrip('./'):
                continue
            candidate = ['php', vendor_bin, *words[i + 2:]]
            if not any(s in {'--generate-baseline', '--fix', '--watch', '--init'} for s in candidate):
                return candidate
        if Path(word).name == tool and word.lstrip('./') == vendor_bin.lstrip('./'):
            prefix = words[:i]
            if prefix and (prefix[0] not in {'docker', 'podman'} or 'run' not in prefix):
                continue
            if tool == 'phpstan' and 'analyse' not in words[i + 1: i + 4]:
                continue
            candidate = ['php', vendor_bin, *words[i + 1:]]
            if not any(s in {'--generate-baseline', '--fix', '--watch', '--init'} for s in candidate):
                return candidate
    return None


def ci_tool_check(repo, tool, vendor_bin, name):
    """Return a unique safe CI-equivalent local check, or an explicit gap."""
    matches, wrapped = {}, []
    for path, line in ci_shell_lines(repo):
        if tool == 'phpcs' and re.search(r'(?i)\b(?:test[-_]code[-_]style|phpcs|codesniffer)\b', line):
            wrapped.append((path, line))
        if not re.search(r'(?i)\b' + re.escape(tool) + r'\b', line):
            continue
        command = _ci_inner_command(line, tool, vendor_bin)
        if command:
            matches.setdefault(tuple(command), []).append(path)
        elif tool == 'phpstan':
            wrapped.append((path, line))
    if len(matches) > 1:
        return check(name, source='ci-ambiguous', reason=f'CI defines multiple distinct {tool} invocations. Declare the intended complete command in a reviewed check policy.'), []
    if len(matches) == 1:
        command, sources = next(iter(matches.items()))
        return check(name, list(command), source='ci:' + ','.join(sorted(set(sources)))), [f'{name}: extracted literal inner command from CI; this does not reproduce its container runtime.']
    if wrapped:
        files = ', '.join(sorted({path for path, _ in wrapped}))
        return check(name, source='ci-wrapper', reason=f'CI specifies a {tool}/code-style wrapper in {files} that cannot safely be executed as a local read-only check. Use the reviewed wrapper in an isolated environment and configure an equivalent explicit policy command, or leave this gate INCOMPLETE.'), []
    return None, []


def phpstan_analysis_paths(repo, manifest):
    """Resolve source paths explicitly; never call PHPStan with no analysis target."""
    configured = []
    for config in ('phpstan.neon', 'phpstan.neon.dist', 'phpstan.dist.neon'):
        path = repo.root / config
        if not path.is_file() or path.is_symlink() or path.stat().st_size > 1024 * 1024:
            continue
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
        for index, line in enumerate(lines):
            match = re.match(r'^(\s*)paths\s*:\s*(?:#.*)?$', line)
            if not match:
                continue
            base_indent = len(match.group(1))
            for nested in lines[index + 1:]:
                if not nested.strip() or nested.lstrip().startswith('#'):
                    continue
                indent = len(nested) - len(nested.lstrip())
                if indent <= base_indent:
                    break
                entry = re.match(r'^\s*-\s+([\w./-]+)\s*(?:#.*)?$', nested)
                if entry:
                    configured.append(entry.group(1))
    if configured:
        candidates = configured
    else:
        candidates = []
    autoload = manifest.get('autoload') or {}
    if not isinstance(autoload, dict):
        raise WorkflowError('composer.json autoload must be an object.')
    psr4 = autoload.get('psr-4') or {}
    if isinstance(psr4, dict) and not configured:
        for path in psr4.values():
            candidates.extend(path if isinstance(path, list) else [path])
    if not configured:
        for key in ('classmap', 'files'):
            paths = autoload.get(key) or []
            if isinstance(paths, list):
                candidates.extend(paths)
    # With no Composer source mapping, try conventional source directories.
    # A directory containing only vendor dependencies is not an analysis path.
    if not candidates:
        candidates = ['src/app', 'app', 'src', 'lib']
    found = []
    for value in candidates:
        if not isinstance(value, str) or not value.strip() or any(c in value for c in ('$','%','\0')):
            continue
        path = (repo.root / value).resolve()
        if not path.is_relative_to(repo.root) or not path.exists():
            continue
        # Never recursively scan third-party dependencies as first-party code.
        if any(s in {'vendor', 'node_modules'} for s in path.relative_to(repo.root).parts):
            continue
        rel = path.relative_to(repo.root).as_posix()
        if rel not in found:
            found.append(rel)
    return found


def phpstan_fallback(repo, manifest):
    """Assemble a validated, complete PHPStan argv from local config and source maps."""
    runner = ['php', composer_vendor_bin(repo, manifest, 'phpstan')]
    configs = [n for n in ('phpstan.neon', 'phpstan.neon.dist', 'phpstan.dist.neon') if (repo.root / n).is_file()]
    paths = phpstan_analysis_paths(repo, manifest)
    if not paths:
        return check('php-analyse', source='fallback', reason='PHPStan has no discoverable first-party analysis paths. Define a Composer script or an explicit reviewed check policy; no pathless PHPStan invocation will be run.')
    command = runner + ['analyse', '--no-progress']
    if configs:
        command.extend(['-c', configs[0]])
    vendor_bin = composer_vendor_bin(repo, manifest, 'phpstan')
    autoload = (repo.root / vendor_bin).parent.parent / 'autoload.php'
    if autoload.is_file():
        command.extend(['-a', os.path.relpath(autoload, repo.root)])
    return check('php-analyse', command + paths, source='composer-autoload/config-fallback')


def composer_checks(repo):
    path = repo.root / 'composer.json'
    if not path.is_file():
        return [], []
    manifest = read_json(path)
    scripts = manifest.get('scripts') or {}
    if not isinstance(scripts, dict):
        raise WorkflowError('composer.json scripts must be an object.')
    dependencies = dict(manifest.get('require') or {}, **(manifest.get('require-dev') or {}))
    def runner(name):
        return ['php', composer_vendor_bin(repo, manifest, name)]
    found = [check('composer-validate', ['composer', 'validate', '--no-check-publish'])]
    notes = []
    tests = first_script(scripts, ('test', 'tests', 'test:unit', 'phpunit', 'pest'))
    if tests:
        found.append(checked_script(scripts, tests, 'php-test', ['composer', 'run-script', tests]))
    elif 'phpunit/phpunit' in dependencies or (repo.root / 'phpunit.xml').exists() or (repo.root / 'phpunit.xml.dist').exists():
        found.append(check('php-test', runner('phpunit')))
    elif 'pestphp/pest' in dependencies or (repo.root / composer_vendor_bin(repo, manifest, 'pest')).exists():
        found.append(check('php-test', runner('pest')))
    else:
        found.append(check('php-test', reason='No PHP test command configured or runner detected.'))
    analyse = first_script(scripts, ('analyse', 'analyze', 'static-analysis', 'phpstan', 'psalm'))
    if analyse:
        found.append(checked_script(scripts, analyse, 'php-analyse', ['composer', 'run-script', analyse]))
    elif 'phpstan/phpstan' in dependencies or any((repo.root / n).exists() for n in ('phpstan.neon', 'phpstan.neon.dist')):
        ci_spec, ci_notes = ci_tool_check(repo, 'phpstan', composer_vendor_bin(repo, manifest, 'phpstan'), 'php-analyse')
        found.append(ci_spec if ci_spec is not None else phpstan_fallback(repo, manifest))
        notes.extend(ci_notes)
    elif 'vimeo/psalm' in dependencies or (repo.root / 'psalm.xml').exists():
        found.append(check('php-analyse', runner('psalm') + ['--no-progress']))
    else:
        notes.append('PHP static analysis is not configured/detected; coverage is unverified, not clean.')
    lint = first_script(scripts, ('lint', 'lint:php', 'phpcs', 'format:check', 'pint:check'))
    if lint:
        found.append(checked_script(scripts, lint, 'php-lint', ['composer', 'run-script', lint]))
    else:
        ci_spec, ci_notes = ci_tool_check(repo, 'phpcs', composer_vendor_bin(repo, manifest, 'phpcs'), 'php-lint')
        notes.extend(ci_notes)
        if ci_spec is not None:
            found.append(ci_spec)
        elif 'laravel/pint' in dependencies or (repo.root / 'pint.json').exists():
            found.append(check('php-lint', runner('pint') + ['--test'], source='pint-config-fallback'))
        elif 'squizlabs/php_codesniffer' in dependencies and any((repo.root / n).exists() for n in ('phpcs.xml', 'phpcs.xml.dist', '.phpcs.xml', '.phpcs.xml.dist')):
            found.append(check('php-lint', runner('phpcs'), source='phpcs-config-fallback'))
        else:
            notes.append('No local PHP formatting/lint check discovered, and no CI wrapper was identified. Check the repository CI manually.')
    notes.append('PHP runtime/FPM/workers, extensions and no-dev container checks require repository-specific verification; CLI checks alone do not establish them.')
    return found, notes


def node_checks(repo):
    path = repo.root / 'package.json'
    if not path.is_file():
        return [], []
    manifest = read_json(path)
    scripts = manifest.get('scripts') or {}
    if not isinstance(scripts, dict):
        raise WorkflowError('package.json scripts must be an object.')
    pm = str(manifest.get('packageManager') or '').split('@')[0]
    if pm not in {'npm', 'pnpm', 'yarn', 'bun'}:
        if (repo.root / 'pnpm-lock.yaml').is_file():
            pm = 'pnpm'
        elif (repo.root / 'yarn.lock').is_file():
            pm = 'yarn'
        elif (repo.root / 'bun.lockb').is_file() or (repo.root / 'bun.lock').is_file():
            pm = 'bun'
        else:
            pm = 'npm'
    def script(name):
        return [pm, 'run', name]
    found, notes = [], []
    selected = first_script(scripts, ('test', 'test:unit', 'test:ci', 'test:all'))
    if selected:
        found.append(checked_script(scripts, selected, 'node-test', script(selected)))
    else:
        found.append(check('node-test', reason='No Node test script configured.'))
    for name, options in [('node-typecheck', ('typecheck', 'type-check', 'check:types', 'check-types')),
                          ('node-lint', ('lint', 'lint:ci', 'lint:check')),
                          ('node-build', ('build', 'build:ci', 'compile'))]:
        selected = first_script(scripts, options)
        if selected:
            found.append(checked_script(scripts, selected, name, script(selected)))
        else:
            notes.append(f'{name}: not configured or not discoverable.')
    notes.append('Node runtime, native modules and deployed image versions must be checked against the target environment independently.')
    return found, notes


def policy(repo, external_policy=None):
    # Optional operator-reviewed policy outside the checkout, bound to its
    # content hash throughout preflight and before PR publication. No copied
    # CI evidence is credited; the coordinator still executes every check.
    path = Path(external_policy).expanduser().absolute() if external_policy else repo.root / POLICY_FILE
    if not path.exists():
        if external_policy:
            raise WorkflowError('Explicit external PR policy does not exist.')
        return {'schema_version': 1}, None
    if path.is_symlink() or (not external_policy and not path.resolve().is_relative_to(repo.root)):
        raise WorkflowError('Refusing a symlinked/outside tracked PR policy file.')
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 65536:
        raise WorkflowError('PR policy must be a regular non-hardlinked file of at most 64 KiB.')
    value = read_json(path)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
        raise WorkflowError('PR policy changed during inspection.')
    if value.get('schema_version') != 1:
        raise WorkflowError('Unsupported PR policy schema_version. Expected 1.')
    extra = set(value) - {'schema_version', 'checks', 'not_applicable', 'required_review_roles', 'timeout_seconds', 'bound_inputs'}
    if extra:
        raise WorkflowError('Unrecognised PR policy keys: ' + ', '.join(sorted(extra)))
    if external_policy and 'not_applicable' in value:
        raise WorkflowError('External PR policy cannot suppress discovered checks as not applicable.')
    bindings = value.get('bound_inputs', [])
    if not isinstance(bindings, list) or len(bindings) > 32:
        raise WorkflowError('PR bound_inputs must be a list of at most 32 file/digest pairs.')
    for binding in bindings:
        if not isinstance(binding, dict) or set(binding) != {'path', 'sha256'}:
            raise WorkflowError('PR bound_inputs entries require exactly path and sha256.')
        file_name, expected = binding['path'], binding['sha256']
        if (not isinstance(file_name, str) or not Path(file_name).is_absolute() or
                not isinstance(expected, str) or not re.fullmatch(r'[a-f0-9]{64}', expected)):
            raise WorkflowError('PR bound_inputs require absolute file paths and SHA256 digests.')
        file = Path(file_name)
        if file.is_symlink() or not file.is_file() or file.stat().st_nlink != 1 or file.stat().st_size > 1048576:
            raise WorkflowError('PR bound input missing/unsafe or exceeds 1 MiB: ' + file_name)
        if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise WorkflowError('PR bound input content no longer matches: ' + file_name)
    return value, hashlib.sha256(path.read_bytes()).hexdigest()


def discover(repo, external_policy=None):
    found, notes = [], []
    for gather in (composer_checks, node_checks):
        part, warnings = gather(repo)
        found.extend(part)
        notes.extend(warnings)
    if not found:
        found.append(check('project-tests', reason='Unknown project toolchain. Supply project check definitions in .agentic-dev-team/pr-checks.json.'))
    rules, policy_sha = policy(repo, external_policy=external_policy)
    if 'checks' in rules:
        overrides = rules['checks']
        if not isinstance(overrides, list):
            raise WorkflowError('Policy checks must be an array.')
        for entry in overrides:
            if not isinstance(entry, dict) or set(entry) - {'name', 'argv', 'required'}:
                raise WorkflowError('Policy checks require name, argv and optional required; extra keys are not supported.')
            if not isinstance(entry.get('required', True), bool):
                raise WorkflowError('Policy check required must be a boolean.')
            new = check(entry.get('name'), entry.get('argv'), 'external-policy' if external_policy else 'policy', entry.get('required', True))
            if external_policy and not new['required'] and any(c['name'] == new['name'] and c['required'] for c in found):
                raise WorkflowError('External PR policy cannot downgrade a previously required check: ' + new['name'])
            found = [old for old in found if old['name'] != new['name']] + [new]
    explicit_na = rules.get('not_applicable', {})
    if not isinstance(explicit_na, dict):
        raise WorkflowError('Policy not_applicable must be a mapping from check name to justification.')
    for name, reason in explicit_na.items():
        if not NAME_RE.fullmatch(name) or not isinstance(reason, str) or len(reason.strip()) < 10:
            raise WorkflowError('Not-applicable entries need a valid check name and a justification of at least 10 characters.')
        found = [old for old in found if old['name'] != name]
        notes.append(f'{name}: explicitly not applicable: {reason}')
    roles = rules.get('required_review_roles', list(DEFAULT_ROLES))
    if not isinstance(roles, list) or len(roles) < 2 or len(set(roles)) != len(roles) or not all(isinstance(x, str) and NAME_RE.fullmatch(x) for x in roles):
        raise WorkflowError('PR policy requires at least two distinct independent review roles.')
    timeout = rules.get('timeout_seconds', 300)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= 3600:
        raise WorkflowError('timeout_seconds must be an integer from 1 to 3600.')
    result = sorted(found, key=lambda c: c['name'])
    if not any(c['required'] for c in result):
        raise WorkflowError('At least one required executable check must remain; explicit exceptions cannot disable the entire gate.')
    discovery = {'checks': result, 'notes': notes, 'review_roles': roles,
                 'timeout_seconds': timeout, 'policy_sha256': policy_sha}
    # Preserve v0.8.0 discovery fingerprints for existing tracked-policy runs.
    if external_policy:
        discovery['external_policy'] = str(Path(external_policy).resolve())
    return discovery


def verify_binary(repo, argv):
    binary = argv[0]
    if Path(binary).is_absolute():
        if not Path(binary).is_file() or not os.access(binary, os.X_OK):
            return f'Absolute executable {binary!r} is unavailable or not executable.'
    elif '/' in binary:
        path = (repo.root / binary).resolve()
        if not path.is_relative_to(repo.root) or not path.is_file():
            return f'Executable {binary!r} is missing inside the repository.'
    elif not shutil.which(binary):
        return f'Executable {binary!r} is unavailable in PATH. No dependencies were installed.'
    if len(argv) >= 2 and Path(binary).name == 'php' and '/' in argv[1] and not argv[1].startswith('-'):
        target = (repo.root / argv[1]).resolve()
        if not target.is_relative_to(repo.root) or not target.is_file():
            return f'PHP tool {argv[1]!r} is missing or outside this repository. Prepare dependencies outside this read-only workflow.'
        if Path(argv[1]).name == 'phpstan':
            for flag in ('-c', '--configuration', '-a', '--autoload-file'):
                if flag not in argv:
                    continue
                position = argv.index(flag)
                if position + 1 == len(argv):
                    return f'PHPStan {flag} is missing its file argument.'
                path = (repo.root / argv[position + 1]).resolve()
                if not path.is_relative_to(repo.root) or not path.is_file():
                    return f'PHPStan {flag} file {argv[position + 1]!r} is missing or outside this repository.'
    return None


def run_tracked_check(store, run_id, spec, timeout):
    before = tool_identity(store.repo, spec['argv'])
    result = execute_check(store, SimpleNamespace(run=run_id, name=spec['name'], command=spec['argv'], timeout=timeout))
    try:
        after = tool_identity(store.repo, spec['argv'])
        error = None
    except WorkflowError as exc:
        after, error = None, str(exc)
    with store.lock():
        state = store.load(run_id)
        state['preflight'].setdefault('tool_receipts', {})[spec['name']] = {
            'attempt_id': result['attempt_id'], 'before': before, 'after': after, 'error': error,
        }
        store.save(state, f"tool receipt {spec['name']} recorded")
    return result


def validate_existing_preflight(store, state):
    metadata = state.get('preflight')
    if not isinstance(metadata, dict):
        raise WorkflowError('Active run is not a PR preflight. Do not modify or replace an unrelated run automatically.')
    if metadata.get('receipt_version') != 2:
        raise WorkflowError('This preflight predates tool-bound receipts. Stop it and create a fresh check-only run; old results cannot be promoted to PASS.')
    current = repo_context(store.repo, metadata['base_ref'], metadata['head_sha'])
    for key in ('base_sha', 'head_sha', 'branch', 'diff_sha256'):
        if current[key] != metadata['scope'][key]:
            raise WorkflowError(f'Preflight scope {key} has changed. Start a fresh run; old review evidence is invalid.')
    discovered = discover(store.repo, external_policy=metadata.get('external_policy'))
    if hashlib.sha256(json.dumps(discovered, sort_keys=True).encode()).hexdigest() != metadata['discovery_sha256']:
        raise WorkflowError('Preflight policy or discovered checks changed; old evidence is invalid.')
    return current, discovered


def render(store, state, extra=None):
    errors = []
    try:
        scope, discovered = validate_existing_preflight(store, state)
    except WorkflowError as exc:
        errors.append(str(exc))
        scope, discovered = state.get('preflight', {}).get('scope', {}), state.get('preflight', {}).get('discovery', {})
    result_checks = []
    failed = False
    advisory = []
    for spec in discovered.get('checks', []):
        observed = state['checks'].get(spec['name'])
        if spec['argv'] is None:
            status, why = 'unavailable', spec['reason'] or 'Required command missing.'
        elif observed:
            status, why = observed.get('status', 'not_executed'), observed.get('error')
            if status in {'failed', 'timed_out', 'changed_snapshot'}:
                if spec['required']:
                    failed = True
                else:
                    advisory.append(f"Optional check {spec['name']} did not pass: {status}.")
        else:
            unavailable = verify_binary(store.repo, spec['argv'])
            status, why = ('unavailable', unavailable) if unavailable else ('not_executed', 'Required command was not run.')
        receipt_error = preflight_check_problem(store.repo, state, spec)
        if receipt_error:
            errors.append(f"Check {spec['name']} tool evidence is stale or missing: {receipt_error}")
        result_checks.append({'name': spec['name'], 'required': spec['required'], 'argv': spec['argv'], 'status': status, 'reason': why,
                              'tool_receipt': 'stale' if receipt_error else 'bound' if observed and observed.get('status') == 'passed' else 'not_applicable',
                              'exit_code': observed.get('exit_code') if observed else None,
                              'log': observed.get('log') if observed else None})
    gate = gate_reasons(state, store.repo, 'publish')
    errors.extend(gate)
    # A completed independent reviewer asking for changes is a genuine
    # negative verdict, not merely missing verification. Keep this FAIL even
    # when another mandatory check is unavailable (INCOMPLETE on its own).
    required_roles = state['policies']['required_review_roles']
    if any(state['reviews'].get(role, {}).get('verdict') == 'changes' for role in required_roles):
        failed = True
    if extra:
        errors.extend(extra)
    required_missing = [c['name'] for c in result_checks if c['required'] and c['status'] != 'passed']
    errors.extend(f'Required check {name} did not pass.' for name in required_missing)
    errors = list(dict.fromkeys(errors))
    outcome = 'FAIL' if failed else 'INCOMPLETE' if errors else 'PASS'
    return {'outcome': outcome, 'run_id': state['run_id'], 'scope': scope, 'checks': result_checks,
            'review_roles': state['policies']['required_review_roles'], 'reviews': state['reviews'],
            'notes': discovered.get('notes', []) + advisory, 'reasons': errors, 'run_status': state['status'],
            'enforcement': 'local workflow evidence; NOT CI/branch-protection enforcement',
            'side_effects': 'no PR creation, push, merge, deployment or dependency installation'}


def start(args):
    repo = Repo(args.repo)
    scope = repo_context(repo, args.base, args.expected_head)
    discovery = discover(repo, external_policy=args.policy_file)
    store = Store(repo)
    if store.active_id():
        try:
            existing = store.load()
            if existing['status'] == 'active':
                raise WorkflowError('An active workflow run exists. Resume/stop that run explicitly before starting PR preflight.')
        except WorkflowError as exc:
            raise WorkflowError('Cannot create preflight because an active run exists: ' + str(exc)) from exc
    required = [c['name'] for c in discovery['checks'] if c['required']]
    policy = create_run(store, SimpleNamespace(goal='Read-only PR preflight', require_check=required, require_review=discovery['review_roles'], gate_action=['publish']))
    fingerprint = hashlib.sha256(json.dumps(discovery, sort_keys=True).encode()).hexdigest()
    with store.lock():
        state = store.load(policy['run_id'])
        state['preflight'] = {'scope': scope, 'base_ref': args.base, 'head_sha': scope['head_sha'],
                              'discovery': discovery, 'discovery_sha256': fingerprint, 'created_at': now(),
                              'receipt_version': 2, 'tool_receipts': {}, 'mode': 'check-only',
                              'external_policy': discovery.get('external_policy')}
        store.save(state, 'preflight scope and required checks bound')
    for spec in discovery['checks']:
        if spec['argv'] is None:
            continue
        unavailable = verify_binary(repo, spec['argv'])
        if unavailable:
            continue
        run_tracked_check(store, policy['run_id'], spec, discovery['timeout_seconds'])
    state = store.load(policy['run_id'])
    missing = [f"{c['name']}: {verify_binary(repo, c['argv'])}" for c in discovery['checks'] if c['argv'] and verify_binary(repo, c['argv'])]
    return render(store, state, extra=missing)


def resume(args):
    repo = Repo(args.repo)
    store = Store(repo)
    state = store.load(args.run)
    if args.rerun_checks:
        _, discovery = validate_existing_preflight(store, state)
        store.require_active(state)
        for spec in discovery['checks']:
            if spec['argv'] is None:
                continue
            previous = state['checks'].get(spec['name'])
            if previous and previous.get('status') == 'passed' and not preflight_check_problem(repo, state, spec):
                continue
            if verify_binary(repo, spec['argv']):
                continue
            run_tracked_check(store, state['run_id'], spec, discovery['timeout_seconds'])
            state = store.load(state['run_id'])
    return render(store, state)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', default='.')
    command = p.add_subparsers(dest='action', required=True)
    view = command.add_parser('discover', help='Show planned checks without running them or modifying the repository.')
    view.add_argument('--base', required=True)
    view.add_argument('--expected-head')
    view.add_argument('--policy-file', help='Explicit reviewed external PR check policy (content-bound; no repository mutation).')
    run = command.add_parser('check-only', help='Create and run an explicit, read-only PR preflight. Never publishes.')
    run.add_argument('--base', help='Recorded local comparison ref; required unless --resume.')
    run.add_argument('--expected-head', help='Pinned expected candidate SHA or ref.')
    run.add_argument('--policy-file', help='Explicit reviewed external PR policy for a new check-only run; on resume the original binding is used.')
    run.add_argument('--resume', action='store_true', help='Assess previous results after real reviewers record evidence; normally does not rerun checks.')
    run.add_argument('--rerun-checks', action='store_true', help='With --resume, execute only missing/failed checks against the same scope.')
    run.add_argument('--run', help='Use a specific prior run ID with --resume.')
    pub = command.add_parser('create', help='Create one PR only after a valid, current preflight PASS and matching remote heads.')
    pub.add_argument('--run', help='Explicit recorded preflight run ID; defaults to active run.')
    pub.add_argument('--target-base', required=True, help='PR target branch name, distinct from the reviewed candidate branch.')
    pub.add_argument('--expected-head', required=True, help='Exact 40-character candidate HEAD SHA, approved for PR creation.')
    pub.add_argument('--remote', default='origin', help='Existing Git remote for candidate and target, default origin.')
    pub.add_argument('--title', required=True, help='Approved PR title, single line, maximum 120 characters.')
    pub.add_argument('--body-file', required=True, help='Existing UTF-8 PR body file; preferably outside the source worktree.')
    pub.add_argument('--draft', action='store_true', help='Create a draft PR; never auto-merge.')
    pub.add_argument('--verify-only', action='store_true', help='Check creation prerequisites and remote GitHub state without creating a PR.')
    args = p.parse_args(argv)
    try:
        if args.action == 'discover':
            repo = Repo(args.repo)
            output = {'scope': repo_context(repo, args.base, args.expected_head), 'discovery': discover(repo, external_policy=args.policy_file), 'mode': 'no execution'}
            code = 0
        elif args.action == 'create':
            from adt_pr_publish import create
            output = create(args, render)
            code = {'PASS': 0, 'FAIL': 1, 'INCOMPLETE': 2}[output['outcome']]
        else:
            if args.rerun_checks and not args.resume:
                raise WorkflowError('--rerun-checks requires --resume.')
            if args.run and not args.resume:
                raise WorkflowError('--run requires --resume.')
            if args.resume:
                if args.policy_file:
                    raise WorkflowError('Resume uses the immutable policy path recorded at preflight start; do not pass --policy-file again.')
                output = resume(args)
            else:
                if not args.base:
                    raise WorkflowError('--base is required to start a check-only PR preflight; do not silently substitute main or master.')
                output = start(args)
            code = {'PASS': 0, 'FAIL': 1, 'INCOMPLETE': 2}[output['outcome']]
        print(json.dumps(output, indent=2, sort_keys=True))
        return code
    except (WorkflowError, OSError, ValueError, KeyError) as exc:
        print(json.dumps({'outcome': 'INCOMPLETE', 'reasons': [str(exc)], 'mode': args.action, 'published': False}, indent=2), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
