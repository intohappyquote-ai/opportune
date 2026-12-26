"""Build the first external feed without needing AI or other source APIs.

The registry approves the minimal metadata scope. Production deployment is a
separate gate; the default command only emits an aggregate audit.
"""
import argparse
import importlib.util
import json
import os
import tempfile
from collections import Counter
from pathlib import Path

spec = importlib.util.spec_from_file_location('policy', Path(__file__).with_name('publication-policy.py'))
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

def build(doc, registry):
    if registry.get('schemaVersion') != 1:
        raise ValueError('Invalid source reuse registry')
    config = registry.get('sources', {}).get('kstartup', {})
    if config.get('status') != 'approved_metadata' or config.get('catalogUrl') != policy.KSTARTUP_CATALOG:
        raise ValueError('K-Startup metadata approval is required')
    rows = doc['data']
    meta = doc['metadata']
    if not isinstance(rows, list) or not rows or type(meta.get('count')) is not int or meta['count'] != len(rows):
        raise ValueError('Incomplete or empty source data; preserve prior feed')
    ids = set()
    results = []
    excluded = Counter()
    for row in rows:
        src = row['source']
        ident = row['id']
        if src['key'] != 'kstartup' or ident in ids or ident != 'kstartup:'+src['recordId']:
            raise ValueError('Source identity mismatch')
        ids.add(ident)
        status = src.get('reuseStatus')
        if status == 'restricted':
            excluded['restricted'] += 1
            continue
        # Only schema-defined states can enter the approved metadata projection.
        # Missing/unknown states must never be silently promoted to verified.
        if status not in ('unverified', 'verified'):
            excluded['invalid_reuse_status'] += 1
            continue
        if src.get('licenseUrl') != policy.KSTARTUP_CATALOG:
            excluded['license_mismatch'] += 1
            continue
        # This verification applies only to the projected metadata, not raw text.
        candidate = {**row, 'source':{**src, 'reuseStatus':'verified'}}
        projected = policy.public_record(candidate, registry)
        if projected is None:
            excluded['projection_failed'] += 1
            continue
        results.append(projected)
    results.sort(key=lambda x:x['id'])
    if not results:
        raise ValueError('No eligible metadata; preserve prior feed')
    return {'schemaVersion':1,'taxonomyVersion':2,'mode':'publication',
            'totalCount':len(results),'excludedCount':sum(excluded.values()),
            'data':results}, dict(excluded)

def atomic_write(path, value):
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=dest.parent, delete=False) as f:
            temp=f.name
            json.dump(value,f,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        os.replace(temp,dest)
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',default='normalized/kstartup.json')
    p.add_argument('--registry',default='schemas/source-reuse-registry.json')
    p.add_argument('--report',default='kstartup-feed-summary.json')
    p.add_argument('--publish',action='store_true',help='Requires separate production approval')
    p.add_argument('--output',default='publication/kstartup.json')
    a=p.parse_args()
    try:
        doc=json.loads(Path(a.input).read_text(encoding='utf-8'))
        registry=json.loads(Path(a.registry).read_text(encoding='utf-8'))
        if a.publish and registry['sources']['kstartup'].get('deploymentStatus')!='approved':
            raise ValueError('Production deployment not approved')
        feed, excluded=build(doc,registry)
        report={'scope':'metadata build; no full-text redistribution',
                'totalCount':feed['totalCount'],'excludedCount':feed['excludedCount'],
                'excludedReasons':excluded,
                'validDateRangeCount':sum(r['application']['status']=='dated' for r in feed['data']),
                'published':a.publish}
        if a.publish:
            atomic_write(a.output,feed)
        atomic_write(a.report,report)
        print(json.dumps(report,ensure_ascii=False))
    except Exception:
        raise SystemExit('Feed build blocked or failed; no raw data logged')

if __name__=='__main__':
    main()
