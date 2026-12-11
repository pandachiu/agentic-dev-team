"""Migrate a machine-bound Repowise entry into ignored native project configuration.

This explicit setup command preserves other MCP servers, refuses tracked or
symlinked native configuration, and never registers an unrelated global server.
"""
from __future__ import annotations
import argparse,json,os,re,subprocess,sys,tempfile
from pathlib import Path

def is_tracked(path,cwd):
    try:return subprocess.run(['git','-C',str(cwd),'ls-files','--error-unmatch','--',str(path)],capture_output=True,timeout=5).returncode==0
    except (OSError,subprocess.SubprocessError):return False

def _load_json(path):
    return json.loads(path.read_text()) if path.is_file() else {}

def detect(cwd):
    path=Path(cwd)/'.mcp.json'
    if not is_tracked(path,Path(cwd)):return None
    servers=_load_json(path).get('mcpServers',{})
    return servers.get('repowise') if isinstance(servers,dict) else None

def _atomic(path,text):
    if path.is_symlink():raise ValueError('refusing symlinked file '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.adt-mcp-')
    try:
        with os.fdopen(fd,'w') as f:f.write(text)
        if path.exists():os.chmod(tmp,path.stat().st_mode&0o777)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def strip_entry(path):
    config=_load_json(path);servers=config.get('mcpServers',{})
    if not isinstance(servers,dict) or 'repowise' not in servers:return False
    del servers['repowise']
    _atomic(path,json.dumps(config,indent=2)+'\n');return True

def _register_local_scope(repo_root):
    """Register native project TOML only after making it a local ignored file."""
    import tomllib
    root=Path(repo_root).resolve();cfg=root/'.codex/config.toml'
    if cfg.is_symlink() or is_tracked(cfg,root):
        raise ValueError('Native project config is tracked or symlinked; choose a local configuration location explicitly.')
    old=cfg.read_text() if cfg.exists() else ''
    data=tomllib.loads(old)
    expected={'command':'repowise','args':['mcp',str(root),'--transport','stdio']}
    existing=data.get('mcp_servers',{}).get('repowise')
    if existing is not None:
        if existing!=expected:raise ValueError('A different native repowise configuration already exists; merge it explicitly.')
        return True
    block='\n[mcp_servers.repowise]\ncommand = "repowise"\nargs = '+json.dumps(expected['args'])+'\n'
    tomllib.loads(old+block)
    gitdir=subprocess.run(['git','-C',str(root),'rev-parse','--git-path','info/exclude'],capture_output=True,text=True,check=True,timeout=5).stdout.strip()
    exclude=Path(gitdir) if Path(gitdir).is_absolute() else root/gitdir
    ignored=exclude.read_text() if exclude.exists() else ''
    if '/.codex/config.toml' not in ignored.splitlines():
        _atomic(exclude,ignored+('\n' if ignored and not ignored.endswith('\n') else '')+'/.codex/config.toml\n')
    _atomic(cfg,old+block)
    return True

def relocate(cwd,*,register=_register_local_scope):
    cwd=Path(cwd)
    if detect(cwd) is None:return 'no-repowise-entry' if is_tracked(cwd/'.mcp.json',cwd) else 'not-tracked'
    if not register(cwd):return 'relocate-failed'
    strip_entry(cwd/'.mcp.json');return 'relocated'

def _main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['relocate']);p.add_argument('--cwd',default='.')
    a=p.parse_args()
    try:
        result=relocate(Path(a.cwd).resolve());print(result);return 1 if result=='relocate-failed' else 0
    except (OSError,ValueError,ImportError,subprocess.SubprocessError) as exc:
        print('MCP migration failed: '+str(exc),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(_main())
