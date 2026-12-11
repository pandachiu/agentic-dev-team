#!/usr/bin/env python3
"""Compatibility entrypoint for structural review of a Codex skill/plugin setup."""
from __future__ import annotations
import argparse,json,re,sys
from pathlib import Path

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plugin-root',type=Path,default=Path.cwd())
    p.add_argument('--skip-llm',action='store_true')
    a=p.parse_args(argv);root=a.plugin_root.resolve();errors=[];warnings=[]
    def issue(level,path,message):
        (errors if level=='error' else warnings).append({'severity':level,'path':str(path),'message':message})
    manifests=[root/'plugin.json',root/'.codex-plugin/plugin.json']
    found=[x for x in manifests if x.is_file()]
    if not found and not (root/'SKILL.md').exists():issue('error',root,'No portable plugin manifest or standalone SKILL.md')
    for file in found:
        try:
            data=json.loads(file.read_text())
            if not data.get('name'):issue('error',file,'Manifest lacks name')
            if not data.get('version'):issue('warning',file,'Manifest lacks version')
        except (OSError,ValueError) as exc:issue('error',file,str(exc))
    skills=list((root/'skills').glob('*/SKILL.md'))
    if (root/'SKILL.md').exists():skills.append(root/'SKILL.md')
    names={}
    for file in skills:
        text=file.read_text()
        if not text.startswith('---\n') or len(text.split('---',2))<3:
            issue('error',file,'Invalid skill frontmatter');continue
        head=text.split('---',2)[1]
        match=re.search(r'(?m)^name:\s*([a-z0-9-]+)\s*$',head)
        if not match:issue('error',file,'Missing or invalid skill name');continue
        if match[1] in names:issue('warning',file,'Duplicate skill name '+match[1])
        names[match[1]]=file
        if not re.search(r'(?m)^description:',head):issue('error',file,'Missing description')
        for target in re.findall(r'\]\(([^)]+)\)',text):
            if '://' in target or target.startswith('#'):continue
            if not (file.parent/target.split('#')[0]).exists():issue('error',file,'Missing resource '+target)
    cfg=root/'.codex/config.toml'
    if cfg.exists():
        try:
            import tomllib
            tomllib.loads(cfg.read_text())
        except (OSError,ValueError,ImportError) as exc:issue('error',cfg,str(exc))
    warnings.append({'severity':'warning','message':'Structural validation only; runtime role dispatch and installed hook enforcement require a live host check.'})
    result={'status':'fail' if errors else 'warn' if warnings else 'pass','errors':errors,'warnings':warnings}
    print(json.dumps(result,indent=2));return 1 if errors else 0
if __name__=='__main__':raise SystemExit(main())
