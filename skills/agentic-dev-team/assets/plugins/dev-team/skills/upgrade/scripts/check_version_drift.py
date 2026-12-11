#!/usr/bin/env python3
"""Report native Codex plugin inventory; compare only explicitly observed versions."""
import argparse,json,subprocess,sys
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--session-start',action='store_true');a=p.parse_args(argv)
    try:
        run=subprocess.run(['codex','plugin','list','--json'],capture_output=True,text=True,timeout=30)
        if run.returncode:
            print(run.stderr,file=sys.stderr);return run.returncode
        payload=json.loads(run.stdout)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        print(json.dumps({'status':'unavailable','error':str(exc)}));return 1
    result={'status':'inventory-observed','inventory':payload,'note':'Compare installed and catalogue versions where supplied; missing versions do not establish currentness.'}
    if a.session_start:
        print(json.dumps({'hookSpecificOutput':{'hookEventName':'SessionStart','additionalContext':json.dumps(result)}}))
    else:print(json.dumps(result,indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
