"""Conservative cross-source candidate discovery. Never deletes or merges records."""
import argparse, hashlib, json, re, unicodedata
from collections import defaultdict, Counter
from itertools import combinations
from pathlib import Path

def norm(s):
    return re.sub(r'[^\w]', '', unicodedata.normalize('NFKC', s or '').casefold()).replace('_','')

def region_set(values):
    if values is None:
        return set()
    if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError('Invalid region list')
    return {unicodedata.normalize('NFKC', v).strip() for v in values}

def known(value):
    return bool(value) and value != 'unknown'

def discover(doc):
    rows=doc['data']; ids=[r['id'] for r in rows]
    if (any(not isinstance(i, str) or not i for i in ids) or len(ids)!=len(set(ids))
            or type(doc['totalCount']) is not int or doc['totalCount']!=len(rows)):
        raise ValueError('Invalid input count or IDs')
    # Match ID order to display field order and bind the internal review to
    # the exact records (including changes that preserve equality evidence).
    rows=sorted(rows, key=lambda r:r['id'])
    fingerprint=hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True,
                            separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()
    buckets=defaultdict(list)
    for r in rows:
        key=norm(r['title'])
        if key: buckets[key].append(r)
    candidates=[]
    for group in buckets.values():
        for a,b in combinations(group,2):
            if a['source']['key']==b['source']['key']: continue
            evidence=['normalized_title_equal']; conflicts=[]
            for field in ('start','end'):
                x,y=a['application'].get(field),b['application'].get(field)
                if x and y:
                    (evidence if x==y else conflicts).append(field+('_equal' if x==y else '_different'))
            x,y=norm(a['provider']['name']),norm(b['provider']['name'])
            if x and y and x==y: evidence.append('provider_equal')
            elif x and y: conflicts.append('provider_different')
            x,y=region_set(a['eligibility'].get('regions')),region_set(b['eligibility'].get('regions'))
            if x and y:
                (evidence if x==y else conflicts).append('region_equal' if x==y else 'region_different')
            x,y=a.get('type'),b.get('type')
            if known(x) and known(y) and x!=y: conflicts.append('type_different')
            x,y=a['application'].get('status'),b['application'].get('status')
            if known(x) and known(y) and x!=y: conflicts.append('application_status_different')
            x,y=norm(a['eligibility'].get('text')),norm(b['eligibility'].get('text'))
            if x and y and x==y: evidence.append('eligibility_text_equal')
            candidates.append({'ids':sorted([a['id'],b['id']]),'titles':[a['title'],b['title']],'providers':[a['provider']['name'],b['provider']['name']],'evidence':evidence,'conflicts':conflicts,'status':'review_required'})
    candidates.sort(key=lambda c:tuple(c['ids']))
    return {'inputFingerprint':fingerprint,'inputCount':len(rows),'candidatePairs':len(candidates),'pairsWithConflicts':sum(bool(c['conflicts']) for c in candidates),'removedCount':0,'candidates':candidates}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='integration-preview/merged.json');p.add_argument('--output',default='integration-preview/duplicate-candidates.json');a=p.parse_args()
    result=discover(json.loads(Path(a.input).read_text(encoding='utf-8'))); out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print({k:v for k,v in result.items() if k!='candidates'})
if __name__=='__main__':main()
