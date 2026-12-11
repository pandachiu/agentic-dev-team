"""Discover explicit native Codex event records without Claude layout assumptions."""
from __future__ import annotations
import json
import re
from pathlib import Path
AGENT_TRANSCRIPT_RE = re.compile(r'^agent-[0-9A-Za-z_-]{1,64}\.jsonl$')
def relative_parts(root, path):
    try: return Path(path).relative_to(root).parts
    except ValueError: return Path(path).parts
def is_transcript_path(root, path):
    path = Path(path)
    if path.suffix != '.jsonl' or path.is_symlink(): return False
    if path.name == 'events.jsonl' and (path.parent/'records.jsonl').exists(): return False
    if path.name in ('records.jsonl','events.jsonl') or path.name.startswith('rollout-'): return True
    return False
def is_subagent_transcript(root, path):
    try:
        with Path(path).open() as f:
            for _, line in zip(range(20), f):
                row=json.loads(line)
                if row.get('type')=='adt.record.v1' and row.get('role') and row.get('agent_id'):
                    return True
    except (OSError,ValueError,TypeError): pass
    return False
def sorted_paths(paths): return sorted(paths,key=str)
def all_transcripts(root):
    return sorted_paths(p for p in Path(root).rglob('*.jsonl') if p.is_file() and is_transcript_path(root,p))
