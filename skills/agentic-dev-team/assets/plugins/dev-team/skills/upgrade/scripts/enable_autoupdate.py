#!/usr/bin/env python3
"""Explicit opt-in marketplace refresh policy for the Codex pack.

The separately installed SessionStart hook may run --refresh-if-enabled.
This refreshes a catalogue; it does not claim to install new plugin versions.
"""
from __future__ import annotations
import argparse,datetime,json,os,subprocess,tempfile
from pathlib import Path
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    for name in ('check','enable','disable','refresh','refresh-if-enabled'):g.add_argument('--'+name,action='store_true')
    p.add_argument('--marketplace',default=None)
    p.add_argument('--project',type=Path,default=Path.cwd())
    a=p.parse_args(argv)
    policy_file=a.project/'.codex/memory/update-policy.json'
    if policy_file.is_symlink():p.error('refusing symlinked policy')
    try:policy=json.loads(policy_file.read_text()) if policy_file.exists() else {'enabled':False,'marketplace':'agentic-dev-team-local'}
    except (OSError,ValueError) as exc:p.error('cannot read update policy: '+str(exc))
    if a.marketplace:policy['marketplace']=a.marketplace
    def save():
        policy_file.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=policy_file.parent,prefix='.adt-update-')
        try:
            with os.fdopen(fd,'w') as f:f.write(json.dumps(policy,indent=2)+'\n')
            os.replace(tmp,policy_file)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    if a.enable or a.disable:
        policy['enabled']=bool(a.enable);save()
        print(json.dumps({'status':'enabled' if policy['enabled'] else 'disabled','marketplace':policy['marketplace'],'requires':'trusted local SessionStart refresh hook'}));return 0
    if a.refresh_if_enabled and not policy.get('enabled'):return 0
    if a.refresh or a.refresh_if_enabled:
        try:
            result=subprocess.run(['codex','plugin','marketplace','upgrade',policy['marketplace']],cwd=a.project,capture_output=True,text=True,timeout=45)
        except (OSError,subprocess.SubprocessError) as exc:
            print(json.dumps({'status':'failed','error':str(exc)}));return 1
        policy['last_attempt']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        policy['last_succeeded']=result.returncode==0;save()
        print(json.dumps({'status':'refreshed' if result.returncode==0 else 'failed','marketplace':policy['marketplace'],'output':result.stdout,'error':result.stderr}));return result.returncode
    print(json.dumps({'status':'enabled' if policy.get('enabled') else 'disabled','marketplace':policy['marketplace'],'last_attempt':policy.get('last_attempt'),'last_succeeded':policy.get('last_succeeded')}));return 0
if __name__=='__main__':raise SystemExit(main())
