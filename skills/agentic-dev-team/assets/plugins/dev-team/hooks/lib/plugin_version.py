#!/usr/bin/env python3
"""Report the version of the bundled component without inventing an install record.

shipped_version() is retained for source-compatibility and reads the component
manifest. Native installation inventory belongs check_version_drift.py, which
queries the actual Codex CLI. No Claude install database is read.
"""
from __future__ import annotations
import json,os,sys
from pathlib import Path
PLUGIN='agentic-dev-team'

def shipped_version():
    manifest=Path(__file__).resolve().parents[2]/'component-source.json'
    try:
        value=json.loads(manifest.read_text()).get('version')
        return value if isinstance(value,str) and value else 'unknown'
    except (OSError,ValueError):return 'unknown'

def config_dir():
    return os.environ.get('ADT_CONFIG_DIR') or os.environ.get('CODEX_HOME') or str(Path.home()/'.codex')

def resolve(cfg,cwd):
    version=shipped_version()
    if version=='unknown':return None,2
    return f'agentic-dev-team component dev-team v{version} (bundled source version; native installation is not asserted)',0

def main(argv=None):
    line,code=resolve(config_dir(),os.getcwd())
    if code:print('Cannot read the bundled component version.',file=sys.stderr)
    else:print(line)
    return code

if __name__=='__main__':raise SystemExit(main())
