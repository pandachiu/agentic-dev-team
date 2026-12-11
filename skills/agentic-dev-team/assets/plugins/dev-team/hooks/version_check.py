#!/usr/bin/env python3
"""Explicit native plugin inventory check; never fetch the shared skill repository.

Automatic catalogue refresh is a separate opt-in SessionStart handler using
skills/upgrade/scripts/enable_autoupdate.py --refresh-if-enabled.
"""
from pathlib import Path
import subprocess,sys

def main():
    helper=Path(__file__).resolve().parents[1]/'skills/upgrade/scripts/check_version_drift.py'
    try:
        completed=subprocess.run([sys.executable,str(helper)],capture_output=True,text=True,timeout=35)
    except (OSError,subprocess.SubprocessError) as exc:
        print('Native inventory check failed: '+str(exc),file=sys.stderr);return 1
    if completed.stdout:print(completed.stdout,end='')
    if completed.stderr:print(completed.stderr,end='',file=sys.stderr)
    return completed.returncode

if __name__=='__main__':raise SystemExit(main())
