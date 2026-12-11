#!/usr/bin/env python3
"""Resolve or create a worktree from an explicit Git base, without host-specific settings."""
from __future__ import annotations
import argparse,json,subprocess
from pathlib import Path
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['detect','resolve','create'])
    p.add_argument('--base',default='HEAD');p.add_argument('--repo',type=Path,default=Path.cwd())
    p.add_argument('--path',type=Path);p.add_argument('--branch')
    a=p.parse_args(argv)
    if a.base.startswith('-'):p.error('base must be a ref, not an option')
    def git(*args):return subprocess.run(['git','-C',str(a.repo),*args],capture_output=True,text=True,check=True,timeout=30).stdout.strip()
    try:
        sha=git('rev-parse','--verify','--end-of-options',a.base+'^{commit}')
        if a.action=='detect':print('head' if sha==git('rev-parse','HEAD') else 'explicit');return 0
        if a.action=='resolve':print(json.dumps({'base':a.base,'sha':sha}));return 0
        if not a.path or not a.branch:p.error('create requires --path and --branch')
        if a.branch.startswith('-'):p.error('branch must be a branch name, not an option')
        git('check-ref-format','--branch',a.branch)
        git('worktree','add','-b',a.branch,str(a.path.resolve()),sha)
        print(json.dumps({'path':str(a.path.resolve()),'branch':a.branch,'base_sha':sha}));return 0
    except subprocess.SubprocessError as exc:
        print(json.dumps({'error':str(exc)}));return 1
if __name__=='__main__':raise SystemExit(main())
