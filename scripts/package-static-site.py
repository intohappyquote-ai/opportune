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
import subprocess
import tarfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FILES=['index.html','opportunities.json','conditions.json','median-income.json',
       'lite/index.json','lite/conditions-lite.json',
       'web/unified-search.mjs','web/external-feed.mjs',
       'web/interest-recommendations.mjs','web/opportunity-tracker.mjs',
       'web/account.mjs','web/saved-sync.mjs','web/account-interests.mjs','web/account-profile.mjs','web/auth-config.json']

def read(p):
    return json.loads(p.read_text(encoding='utf-8'))

AUTH_SDK_VERSION='2.120.1'
AUTH_ORIGIN='https://opportune.handong0928.workers.dev'

def validate_auth(config):
    if set(config)!={'enabled','projectUrl','publishableKey','siteOrigin'} or config.get('siteOrigin')!=AUTH_ORIGIN:
        raise ValueError('Invalid account configuration')
    if config.get('enabled') is False and config['projectUrl']==config['publishableKey']=='':
        return False
    if config.get('enabled') is not True:
        raise ValueError('Disabled account config must not contain credentials')
    if not re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co',config.get('projectUrl','')) or not re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+',config.get('publishableKey','')):
        raise ValueError('Only a public Supabase project URL and publishable key are allowed')
    return True

def install_auth_sdk(dest):
    # Use the official, version-pinned, prebuilt browser distribution; no npm lifecycle scripts.
    with tempfile.TemporaryDirectory(prefix='opportune-sdk-') as work:
        result=subprocess.run(['npm','pack','@supabase/supabase-js@'+AUTH_SDK_VERSION,
            '--ignore-scripts','--json','--pack-destination',work],
            check=True,capture_output=True,text=True,timeout=120)
        info=json.loads(result.stdout)[0]
        if info.get('name')!='@supabase/supabase-js' or info.get('version')!=AUTH_SDK_VERSION:
            raise ValueError('Unexpected SDK package')
        archive=Path(work)/Path(info['filename']).name
        with tarfile.open(archive,'r:gz') as tar:
            for name,target in [('package/dist/umd/supabase.js','supabase.js'),('package/LICENSE','LICENSE')]:
                member=tar.getmember(name)
                if not member.isfile() or not 0<member.size<=4*1024*1024:
                    raise ValueError('Invalid SDK asset')
                data=tar.extractfile(member).read()
                if len(data)!=member.size:
                    raise ValueError('Incomplete SDK asset')
                dest.mkdir(parents=True,exist_ok=True)
                (dest/target).write_bytes(data)

def package(root,dest):
    root=root.resolve()
    dest=dest.resolve()
    if dest.exists():
        raise ValueError('Destination already exists; use a new empty path')
    if dest==root or dest in root.parents:
        raise ValueError('Destination must not replace source repository')
    # Explicit hold on the isolated integration branch; absence is not approval.
    if (root/'tests/open-signup-lab/DO_NOT_PACKAGE').exists():
        raise ValueError('Isolated signup candidate is not approved for release')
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
    enabled=validate_auth(auth)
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
        # Inspect the copied public code before any SDK download or publishable output.
        # Defense in depth for an accidentally cherry-picked fixture dependency.
        blocked = ('fixture saved quota reached', 'fixture_accept_policy',
                   'fixture_policy_current', 'open-signup-lab/', 'beta-invite-lab/',
                   'Browser-side retry guard only.',
                   'mountHeldExport', 'mountHeldPolicy', 'opportune:held-write-blocked',
                   'fixture_export_own_app_data', 'heldMemberExport', 'heldMemberPolicy',
                   'member-export-mount.mjs', 'member-policy-mount.mjs',
                   'mountHeldPreLogin', 'pre-login-mount.mjs', 'heldLegalFooter')
        for name in files:
            if name.endswith(('.mjs','.html')):
                source=(temp/name).read_text(encoding='utf-8')
                if any(marker in source for marker in blocked):
                    raise ValueError('Unreviewed signup fixture code in public asset: '+name)
        if enabled:
            install_auth_sdk(temp/'web/vendor')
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
