"""Package the existing static MVP for a commercial-capable hosting provider.

Only existing government data and browser assets are copied. External feeds,
API keys, test output, repository internals and AI caches are excluded.
This is packaging, not approval to redistribute data or a deployment.
"""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FILES=['index.html','opportunities.json','conditions.json','median-income.json',
       'lite/index.json','lite/conditions-lite.json',
       'web/unified-search.mjs','web/external-feed.mjs',
       'web/interest-recommendations.mjs','web/opportunity-tracker.mjs',
       'web/account.mjs','web/auth-config.json']

def read(p):
    return json.loads(p.read_text(encoding='utf-8'))

def package(root,dest):
    root=root.resolve()
    dest=dest.resolve()
    if dest.exists():
        raise ValueError('Destination already exists; use a new empty path')
    if dest==root or dest in root.parents:
        raise ValueError('Destination must not replace source repository')
    idx=read(root/'lite/index.json')
    cond=read(root/'lite/conditions-lite.json')
    legacy=read(root/'opportunities.json')
    full_cond=read(root/'conditions.json')
    ids={str(r['서비스ID']) for r in idx['data']}
    if not ids or len(ids)!=len(idx['data']) or len(ids)!=idx['totalCount']:
        raise ValueError('Invalid index')
    if ids!=set(cond['data']) or ids!=set(full_cond['data']) or ids!={str(r['서비스ID']) for r in legacy['data']}:
        raise ValueError('Snapshot identity mismatch')
    if idx['updatedAt']!=legacy['updatedAt'] or cond['updatedAt']!=full_cond['updatedAt']:
        raise ValueError('Snapshot timestamp mismatch')
    files=list(FILES)
    auth=read(root/'web/auth-config.json')
    if auth.get('enabled') is True:
        raise ValueError('Account SDK and production configuration must be validated before enabling authentication')
    seen=set()
    for bucket,path in idx['detailShards'].items():
        if not re.fullmatch(r'[a-f0-9]{2}',bucket) or not re.fullmatch(r'details/'+bucket+r'-[a-f0-9]{24}\.json',path):
            raise ValueError('Invalid detail path')
        p=root/'lite'/path
        if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()[:24]!=path[-29:-5]:
            raise ValueError('Detail checksum mismatch')
        shard_ids=set(read(p))
        if seen&shard_ids:
            raise ValueError('Duplicate shard record')
        seen.update(shard_ids)
        files.append('lite/'+path)
    if seen!=ids:
        raise ValueError('Incomplete detail shards')
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='opportune-build-',dir=dest.parent))
    try:
        for name in files:
            src=root/name
            if not src.is_file() or not src.resolve().is_relative_to(root) or src.is_symlink():
                raise ValueError('Invalid source file')
            out=temp/name
            out.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,out)
        # The app requests this optional feed. Leave it absent until approved.
        (temp/'.nojekyll').write_text('',encoding='utf-8')
        sizes=[p.stat().st_size for p in temp.rglob('*') if p.is_file()]
        if len(sizes)>20000 or max(sizes,default=0)>25*1024*1024:
            raise ValueError('Cloudflare Free static asset limit exceeded')
        total=sum(sizes)
        temp.rename(dest)
        return {'records':len(ids),'files':len(sizes),'bytes':total,
                'maxFileBytes':max(sizes,default=0),'externalFeedIncluded':False}
    finally:
        if temp.exists():
            shutil.rmtree(temp)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',required=True)
    a=p.parse_args()
    print(json.dumps(package(ROOT,Path(a.output)),ensure_ascii=False))
