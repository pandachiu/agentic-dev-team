#!/usr/bin/env python3
"""Opt-in bounded session-learning proposal generation using native Codex records.

No background permission bypass and no automatic application of proposals.
Enable DEV_TEAM_AUTO_REVIEW=on with existing telemetry consent to use this hook.
"""
from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path

_ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(_ROOT/'hooks/lib'))
import artifact_paths, telemetry_consent
from atomic_state import locked_state, atomic_write, append_line_locked

def main():
    if os.environ.get('DEV_TEAM_AUTO_REVIEW') != 'on' or not telemetry_consent.is_enabled():return 0
    try:
        payload=json.load(sys.stdin)
        cwd=Path(payload.get('cwd') or os.environ.get('ADT_PROJECT_ROOT') or Path.cwd())
        metrics=artifact_paths.metrics_dir(cwd)
        metrics.mkdir(parents=True,exist_ok=True)
        state=metrics/'learning-loop-state.json'
        threshold=int(os.environ.get('DEV_TEAM_AUTO_REVIEW_THRESHOLD','5'))
        if not 1<=threshold<=10000:raise ValueError('threshold must be 1..10000')
        with locked_state(state,strict=True):
            current=json.loads(state.read_text()).get('counter',0) if state.exists() else 0
            count=int(current)+1
            atomic_write(state,json.dumps({'counter':count}),fail_open=False)
        if count<threshold:return 0
        report=subprocess.run([sys.executable,str(_ROOT/'scripts/session_report.py'),'--profile','maintainer','--cwd',str(cwd)],cwd=cwd,capture_output=True,text=True,timeout=30)
        if report.returncode:raise RuntimeError('Native session metrics extraction failed: '+report.stderr[-500:])
        summary=json.loads(report.stdout)
        prompt=('Review these observed, metrics-only engineering-session records. Return JSON with findings:[{lever,evidence,target_artifact,proposed_change,route}]. '
                'Propose only justified improvements, allow an empty list, and do not edit or publish anything. Costs marked unavailable are unknown.\n'+json.dumps(summary))
        proc=subprocess.run([os.environ.get('ADT_AGENT_BIN','adt-agent'),'--print','--sandbox','read-only'],input=prompt,cwd=cwd,capture_output=True,text=True,timeout=120)
        if proc.returncode:raise RuntimeError('Learning dispatch failed: '+proc.stderr[-500:])
        proposal=json.loads(proc.stdout)
        if not isinstance(proposal,dict) or not isinstance(proposal.get('findings'),list):raise ValueError('Learning response lacks findings array')
        proposal.update(source='codex-session-learning',session_id=payload.get('session_id'),applied=False)
        append_line_locked(metrics/'pending-config-improvements.jsonl',json.dumps(proposal)+'\n',fail_open=False)
        with locked_state(state,strict=True):atomic_write(state,json.dumps({'counter':0}),fail_open=False)
        print(json.dumps({'systemMessage':'Session improvement proposals recorded for review; no changes applied.'}))
        return 0
    except (OSError,ValueError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
        print('session-learning: '+str(exc),file=sys.stderr)
        return 1

if __name__=='__main__':raise SystemExit(main())
