#!/usr/bin/env python3
"""Configure an explicit Codex token compaction limit without a fixed context-window assumption."""
import argparse,json,os,re,sys,tempfile
from pathlib import Path
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project-dir',type=Path,default=Path.cwd())
    p.add_argument('--token-limit',type=int); p.add_argument('--context-tokens',type=int)
    p.add_argument('--autocompact-pct',type=int); p.add_argument('--yes',action='store_true')
    p.add_argument('--no-autocompact',action='store_true')
    a=p.parse_args(argv)
    if a.no_autocompact:
        f=a.project_dir/'.codex/memory/autocompact-nudge-off'; f.parent.mkdir(parents=True,exist_ok=True); f.touch()
        print('Compaction setup nudge disabled; host compaction settings unchanged.'); return 0
    limit=a.token_limit
    if a.autocompact_pct is not None:
        if not 1<=a.autocompact_pct<=100 or not a.context_tokens or a.context_tokens<=0:
            p.error('--autocompact-pct requires --context-tokens for the actual model window and a percentage from 1 to 100')
        limit=a.context_tokens*a.autocompact_pct//100
    if not limit or limit<=0: p.error('supply --token-limit, or --autocompact-pct and --context-tokens')
    f=a.project_dir/'.codex/config.toml'
    if f.is_symlink(): p.error('refusing to overwrite symlinked configuration')
    old=f.read_text() if f.exists() else ''
    # Only modify the top-level key, preserving all tables and other settings.
    first_table=re.search(r'(?m)^\s*\[',old)
    pos=first_table.start() if first_table else len(old)
    top,rest=old[:pos],old[pos:]
    line=f'model_auto_compact_token_limit = {limit}\n'
    if re.search(r'(?m)^\s*model_auto_compact_token_limit\s*=',top):
        top=re.sub(r'(?m)^\s*model_auto_compact_token_limit\s*=.*\n?',line,top)
    else: top=line+top
    new=top+rest
    if not a.yes:
        print(json.dumps({'status':'preview','path':str(f),'token_limit':limit,'instruction':'Apply with --yes once this setting is authorised.'})); return 0
    try:
        import tomllib
        tomllib.loads(new)
    except ImportError: p.error('Python 3.11+ is required to validate TOML before configuration writes')
    f.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=f.parent,prefix='.adt-config-')
    try:
        with os.fdopen(fd,'w') as h:h.write(new)
        if f.exists():os.chmod(tmp,f.stat().st_mode&0o777)
        os.replace(tmp,f)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    print(json.dumps({'status':'updated','path':str(f),'token_limit':limit}));return 0
if __name__=='__main__': raise SystemExit(main())
