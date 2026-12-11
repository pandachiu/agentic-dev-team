#!/usr/bin/env python3
"""Run a fresh Codex CLI turn through the pack bridge using existing authentication.

No HOME replacement, credential copying, permission bypass or invented native IDs.
The bridge owns bounded execution and records actual native events and thread IDs.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

def new_session_id():
    """Local correlation ID only; not passed as a native session identity."""
    return str(uuid.uuid4())

def build_env(home=None, base=None):
    """Inherit the host environment. `home` is retained only for call compatibility."""
    return dict(os.environ if base is None else base)

def copy_auth_state(*args, **kwargs):
    raise ValueError('Credential copying is unsupported; use the existing Codex login.')

def build_cmd(prompt, session_id=None, model=None, cwd=None, skip_permissions=False, resume=False):
    if skip_permissions:
        raise ValueError('Permission bypass is not supported.')
    cmd = [os.environ.get('ADT_AGENT_BIN', 'adt-agent'), '-p', prompt, '--output-format', 'json']
    if model:
        cmd += ['--model', model]
    if resume:
        if not session_id:
            raise ValueError('Resume requires an actual native session ID.')
        cmd += ['--resume', session_id]
    return cmd

def _normalize_result(stdout):
    try:
        value = json.loads(stdout)
        if not isinstance(value, dict):
            raise ValueError('non-object result')
    except (ValueError, TypeError):
        return {'is_error': True, 'parsed': False, 'error': 'invalid bridge response'}
    usage = value.get('usage') if isinstance(value.get('usage'), dict) else {}
    inp, out = usage.get('input_tokens'), usage.get('output_tokens')
    return {'session_id': value.get('session_id'), 'cost_usd': value.get('total_cost_usd'),
            'input_tokens': inp, 'output_tokens': out,
            'tokens_total': inp + out if isinstance(inp, int) and isinstance(out, int) else None,
            'num_turns': value.get('num_turns'), 'duration_ms': value.get('duration_ms'),
            'is_error': value.get('is_error', True), 'parsed': True,
            'result': value.get('result'), 'usage': usage}

def run(prompt, cwd, model=None, timeout=900, preserve_auth=False):
    if preserve_auth:
        raise ValueError('--preserve-auth is unnecessary and not supported; native authentication is inherited.')
    try:
        proc = subprocess.run(build_cmd(prompt, model=model), cwd=cwd, env=build_env(),
                              capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        print(json.dumps({'is_error': True, 'error': 'timeout', 'session_id': None}))
        return 124
    result = _normalize_result(proc.stdout)
    print(json.dumps(result))
    if proc.returncode or not result.get('parsed'):
        print(proc.stderr.strip(), file=sys.stderr)
    return proc.returncode or (1 if result.get('is_error') else 0)

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prompt')
    parser.add_argument('--cwd', default='.')
    parser.add_argument('--model')
    parser.add_argument('--timeout', type=int, default=900)
    args = parser.parse_args(argv)
    return run(args.prompt, args.cwd, args.model, args.timeout)

if __name__ == '__main__':
    raise SystemExit(main())
