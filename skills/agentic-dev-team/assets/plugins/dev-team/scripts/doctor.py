#!/usr/bin/env python3
"""Diagnose the portable Codex component; --fix creates only runtime directories."""
from __future__ import annotations
import argparse,json,os,shutil,subprocess,sys
from pathlib import Path
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--json',action='store_true'); p.add_argument('--fix',action='store_true')
    p.add_argument('--project',type=Path,default=Path.cwd()); p.add_argument('--probe',action='store_true')
    a=p.parse_args(argv)
    if a.probe:
        print(f'{sys.executable} {sys.version.split()[0]}'); return 0
    checks=[]
    def add(name,status,detail): checks.append({'id':name,'status':status,'detail':detail})
    add('python','ok' if sys.version_info>=(3,10) else 'fail',sys.version.split()[0])
    for binary in ['git','codex','adt-agent','jq','gh']:
        present=shutil.which(binary)
        add(binary,'ok' if present else ('fail' if binary=='git' else 'warn'),present or 'not available')
    cfg=a.project/'.codex/config.toml'
    if cfg.exists():
        try:
            import tomllib
            tomllib.loads(cfg.read_text()); add('config','ok',str(cfg))
        except (ImportError,ValueError,OSError) as exc: add('config','warn',str(exc))
    else: add('config','ok','No project override; host configuration is inherited.')
    for name in ['memory','metrics']:
        target=a.project/'.codex'/name
        if a.fix: target.mkdir(parents=True,exist_ok=True)
        add(name,'ok' if target.exists() else 'warn',str(target))
    add('hook_enforcement','warn','Native hooks require separate trusted local plugin installation; a saved skill alone does not install them.')
    report={'status':'fail' if any(x['status']=='fail' for x in checks) else 'warn' if any(x['status']=='warn' for x in checks) else 'ok','checks':checks}
    print(json.dumps(report,indent=2) if a.json else '\n'.join(f"{x['status']}: {x['id']}: {x['detail']}" for x in checks))
    return 1 if report['status']=='fail' else 0
if __name__=='__main__': raise SystemExit(main())
