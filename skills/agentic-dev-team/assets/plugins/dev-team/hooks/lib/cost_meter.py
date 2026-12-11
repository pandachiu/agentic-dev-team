#!/usr/bin/env python3
"""Observed Codex usage and optional explicitly priced estimates.

Reads native Codex events or adt.record.v1 envelopes. Never treats subscription
usage as a dollar bill. Without user-supplied model rates, cost_usd is null.
The record command stores cumulative snapshots; readers deduplicate by actual
session ID (or a labelled source fingerprint when no session ID was observed).
Phase markers measure observed output deltas. Codex exec events do not expose
resident context occupancy, so that measurement remains null.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

_PLUGIN_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_PLUGIN_ROOT / 'scripts/lib'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from session_log.records import iter_file_records, usage_of, USAGE_FIELDS
import artifact_paths
from atomic_state import append_line_locked, locked_state


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def _load_pricing(path):
    if path is None:
        return {}
    value = json.loads(Path(path).read_text())
    if not isinstance(value, dict) or not isinstance(value.get('models'), dict):
        raise ValueError('pricing must contain models keyed by actual native model ID')
    for model, rates in value['models'].items():
        if not isinstance(rates, dict) or any(not _number(rates.get(k)) for k in ('input', 'output', 'cache_read')):
            raise ValueError(f'{model}: require explicit input, output, cache_read USD per million tokens')
    return value


def _bucket():
    return {**{field: 0 for field in USAGE_FIELDS}, 'messages': 0, 'cost_usd': None, 'cost_status': 'unavailable'}


def parse_transcript(path: Path, pricing: dict | None = None) -> dict:
    if not path.is_file():
        raise ValueError(f'events file not found: {path}')
    pricing = pricing or {}
    totals = _bucket()
    by_model, by_thread, by_agent_type = {}, {}, {}
    session_ids, unpriced_models = set(), set()
    all_estimated, estimated_total = True, 0.0
    for rec in iter_file_records(path):
        session_id = rec.get('sessionId')
        if isinstance(session_id, str) and session_id:
            session_ids.add(session_id)
        usage = usage_of(rec)
        if not usage:
            continue
        model = rec.get('message', {}).get('model') or rec.get('model') or 'unattributed'
        role = rec.get('attributionAgent') or 'unattributed'
        thread = 'selected-role' if rec.get('attributionAgent') else 'unattributed'
        values = {k: usage.get(k, 0) or 0 for k in USAGE_FIELDS}
        if any(not _number(v) for v in values.values()):
            raise ValueError('native usage contains invalid token counts')
        rates = pricing.get('models', {}).get(model)
        estimate = None
        if rates is not None:
            estimate = (values['input_tokens'] * rates['input'] + values['output_tokens'] * rates['output'] + values['cache_read_input_tokens'] * rates['cache_read']) / 1_000_000
        else:
            all_estimated = False
            unpriced_models.add(model)
        for groups, key in ((by_model, model), (by_thread, thread), (by_agent_type, role)):
            b = groups.setdefault(key, _bucket())
            previous = b['messages']
            for k, v in values.items(): b[k] += v
            b['messages'] += 1
            if estimate is not None and (previous == 0 or b['cost_usd'] is not None):
                b['cost_usd'] = round((b['cost_usd'] or 0) + estimate, 8)
                b['cost_status'] = 'estimated_from_user_rates'
            else:
                b['cost_usd'] = None
                b['cost_status'] = 'unavailable'
        for k, v in values.items(): totals[k] += v
        totals['messages'] += 1
        if estimate is not None: estimated_total += estimate
    if totals['messages'] and all_estimated:
        totals['cost_usd'] = round(estimated_total, 8)
        totals['cost_status'] = 'estimated_from_user_rates'
    totals['usage_observed'] = totals['messages'] > 0
    return {'schema': 'adt-usage/v1', 'session_ids': sorted(session_ids), 'totals': totals,
            'by_model': by_model, 'by_thread': by_thread, 'by_agent_type': by_agent_type,
            'unpriced_models': sorted(unpriced_models), 'billing_cost_usd': None,
            'note': 'input_tokens excludes the cached subset; add cache_read_input_tokens for native total input. Dollar estimates require explicit user rates; native billing and resident context are unavailable.'}


def _summary_key(summary, path):
    ids = summary.get('session_ids', [])
    return 'session:' + ids[0] if len(ids) == 1 else 'source:' + hashlib.sha256(str(path.resolve()).encode()).hexdigest()


def _read_log(path):
    if not path.exists(): return []
    rows = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if line.strip():
            try: row = json.loads(line)
            except ValueError as exc: raise ValueError(f'{path.name}:{n}: invalid metrics JSON') from exc
            if not isinstance(row, dict): raise ValueError(f'{path.name}:{n}: metrics row must be an object')
            rows.append(row)
    return rows


def _latest_sessions(rows):
    values = {}
    for row in rows:
        key = row.get('source_key') or row.get('transcript')
        if not key: raise ValueError('metrics row has no session/source identity')
        values[key] = row
    return sorted(values.values(), key=lambda r: r.get('timestamp', ''))


def _now(): return datetime.now(timezone.utc).isoformat()


def cmd_report(args, pricing):
    summary = parse_transcript(Path(args.transcript), pricing)
    if args.json: print(json.dumps(summary, indent=2)); return 0
    t = summary['totals']
    print(f"Observed turns: {t['messages']}; uncached input: {t['input_tokens']}; cached input: {t['cache_read_input_tokens']}; output: {t['output_tokens']}")
    print('Billing cost: unavailable')
    if t['cost_usd'] is not None: print(f"User-rate estimate: ${t['cost_usd']:.6f}")
    print(summary['note']); return 0


def cmd_record(args, pricing):
    path, log = Path(args.transcript), Path(args.log)
    summary = parse_transcript(path, pricing)
    key = _summary_key(summary, path)
    digest = hashlib.sha256(json.dumps(summary, sort_keys=True).encode()).hexdigest()
    # Separate lock coordinates the read/check/append cycle. append_line_locked
    # owns the actual log lock, avoiding a nested acquisition of the same file.
    with locked_state(log.with_name(log.name + '.record'), strict=True):
        prior = [r for r in _read_log(log) if r.get('source_key') == key]
        if prior and prior[-1].get('summary_sha256') == digest: return 0
        row = {'timestamp': _now(), 'source_key': key, 'transcript': key,
               'session_ids': summary['session_ids'], 'summary_sha256': digest,
               'total': summary['totals'], 'by_model': summary['by_model'],
               'by_thread': summary['by_thread'], 'by_agent_type': summary['by_agent_type'],
               'unpriced_models': summary['unpriced_models'], 'provenance': 'codex-native-observed'}
        append_line_locked(log, json.dumps(row) + '\n', fail_open=False)
    return 0


def _costs(rows):
    result = []
    for row in rows:
        value = row.get('total', {}).get('cost_usd')
        if not _number(value): raise ValueError('Dollar comparison unavailable: one or more sessions have no explicit user-rate estimate. Use observed token totals instead.')
        result.append(value)
    return result


def cmd_regression(args, pricing):
    rows = _latest_sessions(_read_log(Path(args.log)))
    if len(rows) < 2: print(json.dumps({'status': 'insufficient_data', 'sessions': len(rows)})); return 0
    costs = _costs(rows)
    prior = costs[:-1][-args.window:] if args.window else costs[:-1]
    mean = sum(prior) / len(prior)
    limit = mean * (1 + args.tolerance)
    regressed = costs[-1] > limit and mean > 0
    print(json.dumps({'status': 'regression' if regressed else 'within_estimate_baseline', 'latest_estimate_usd': costs[-1], 'prior_mean_estimate_usd': mean, 'limit_estimate_usd': limit, 'billing_cost_usd': None}))
    return int(regressed)


def cmd_pace(args, pricing):
    now = datetime.now(timezone.utc)
    rows = [r for r in _latest_sessions(_read_log(Path(args.log))) if datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')) >= now - timedelta(days=args.window_days)]
    if not rows: print(json.dumps({'status': 'insufficient_data', 'sessions': 0})); return 0
    costs = _costs(rows)
    earliest = min(datetime.fromisoformat(r['timestamp'].replace('Z', '+00:00')) for r in rows)
    elapsed_days = max((now - earliest).total_seconds() / 86400, 1)
    projected = sum(costs) / elapsed_days * args.period_days
    print(json.dumps({'status': 'estimate', 'sessions': len(rows), 'window_estimate_usd': sum(costs), 'projected_estimate_usd': projected, 'budget_usd': args.budget, 'exceeds_budget': projected > args.budget if args.budget is not None else None, 'billing_cost_usd': None}))
    return 0


def cmd_phase_mark(args, pricing):
    path = Path(args.transcript)
    summary = parse_transcript(path, pricing)
    row = {'timestamp': _now(), 'source_key': _summary_key(summary, path), 'phase': args.phase or 'unlabelled',
           'resident_tokens': None, 'resident_status': 'not_exposed_by_codex_exec',
           'spent_output_cumulative': summary['totals']['output_tokens'], 'usage_observed': summary['totals']['usage_observed']}
    append_line_locked(Path(args.log), json.dumps(row) + '\n', fail_open=False)
    return 0


def _phase_rows(entries):
    rows, previous = [], {}
    for e in entries:
        key = e.get('source_key', 'unattributed')
        spent = e.get('spent_output_cumulative', 0)
        delta = max(spent - previous.get(key, 0), 0) if e.get('usage_observed') else None
        previous[key] = spent
        rows.append({'phase': e.get('phase'), 'source_key': key, 'resident_tokens': None,
                     'spent_tokens': delta, 'resident_to_spent_ratio': None, 'resident_status': 'not_exposed_by_codex_exec'})
    return rows


def cmd_phase_report(args, pricing):
    print(json.dumps({'by_phase': _phase_rows(_read_log(Path(args.log)))}, indent=2))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pricing', type=Path, help='Explicit user-owned model rates; no bundled default rates')
    sub = p.add_subparsers(dest='cmd', required=True)
    for command in ('report', 'record', 'regression', 'pace', 'phase-mark', 'phase-report'):
        parser = sub.add_parser(command)
        if command in ('report', 'record', 'phase-mark'): parser.add_argument('--transcript', required=True)
        if command in ('report', 'phase-report'): parser.add_argument('--json', action='store_true')
        if command != 'report': parser.add_argument('--log', default=str(artifact_paths.metrics_dir() / ('phase-markers.jsonl' if command.startswith('phase-') else 'cost-metering.jsonl')))
        if command == 'regression':
            parser.add_argument('--tolerance', type=float, default=0.5); parser.add_argument('--window', type=int, default=0)
        if command == 'pace':
            parser.add_argument('--budget', type=float); parser.add_argument('--period-days', type=int, default=30); parser.add_argument('--window-days', type=int, default=7)
        if command == 'phase-mark': parser.add_argument('--phase')
    args = p.parse_args(argv)
    try:
        if getattr(args, 'tolerance', 0) < 0 or getattr(args, 'window', 0) < 0: raise ValueError('tolerance and window must be non-negative')
        if getattr(args, 'window_days', 1) < 1 or getattr(args, 'period_days', 1) < 1: raise ValueError('period/window must be positive')
        return globals()['cmd_' + args.cmd.replace('-', '_')](args, _load_pricing(args.pricing))
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
        print(json.dumps({'status': 'unavailable', 'error': str(exc)}), file=sys.stderr)
        return 2


if __name__ == '__main__': raise SystemExit(main())
