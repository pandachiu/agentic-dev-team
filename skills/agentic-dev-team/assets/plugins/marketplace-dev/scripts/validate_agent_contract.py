#!/usr/bin/env python3
"""Validate Codex TOML agent definitions or portable Markdown role/skill resources."""
import argparse,json,re,sys
from pathlib import Path
def validate(path):
    issues=[]
    def issue(message):issues.append({'severity':'error','file':str(path),'message':message})
    try:
        text=path.read_text()
        if path.suffix=='.toml':
            import tomllib
            data=tomllib.loads(text)
            for key in ['name','description','developer_instructions']:
                if not isinstance(data.get(key),str) or not data[key].strip():issue(f'Missing {key}')
            if data.get('sandbox_mode') not in (None,'read-only','workspace-write','danger-full-access'):issue('Invalid sandbox_mode')
        else:
            if not text.startswith('---\n'):issue('Missing Markdown frontmatter');return issues
            header=text.split('---',2)[1]
            data={m.group(1):m.group(2).strip().strip('"\'') for m in re.finditer(r'(?m)^([\w-]+):\s*(.*)$',header)}
            for key in ['name','description']:
                if not data.get(key):issue(f'Missing {key}')
        if data.get('name') and not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}',data['name']):issue('Invalid name')
        if data.get('model') in ('opus','sonnet','haiku','fable'):issue('Claude model aliases are not Codex model IDs')
    except (OSError,ValueError,ImportError) as exc:issue(str(exc))
    return issues
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('files',nargs='+',type=Path);a=p.parse_args(argv)
    issues=[x for f in a.files for x in validate(f)]
    print(json.dumps({'status':'fail' if issues else 'pass','issues':issues},indent=2));return 1 if issues else 0
if __name__=='__main__':raise SystemExit(main())
