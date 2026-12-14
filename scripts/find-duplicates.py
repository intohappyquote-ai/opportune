"""Conservative cross-source candidate discovery. Never deletes or merges records."""
import argparse, json, re, unicodedata
from collections import defaultdict, Counter
from itertools import combinations
from pathlib import Path

def norm(s):
    return re.sub(r'[^\w]', '', unicodedata.normalize('NFKC', s or '').casefold()).replace('_','')

def discover(doc):
    rows=doc['data']; ids=[r['id'] for r in rows]
    if len(ids)!=len(set(ids)) or doc['totalCount']!=len(rows): raise ValueError('Invalid input count or IDs')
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
            x,y=a['eligibility'].get('regions'),b['eligibility'].get('regions')
            if x and y and x!=y: conflicts.append('region_different')
            x,y=norm(a['eligibility'].get('text')),norm(b['eligibility'].get('text'))
            if x and y and x==y: evidence.append('eligibility_text_equal')
            candidates.append({'ids':sorted([a['id'],b['id']]),'titles':[a['title'],b['title']],'providers':[a['provider']['name'],b['provider']['name']],'evidence':evidence,'conflicts':conflicts,'status':'review_required'})
    return {'inputCount':len(rows),'candidatePairs':len(candidates),'pairsWithConflicts':sum(bool(c['conflicts']) for c in candidates),'removedCount':0,'candidates':candidates}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='integration-preview/merged.json');p.add_argument('--output',default='integration-preview/duplicate-candidates.json');a=p.parse_args()
    result=discover(json.loads(Path(a.input).read_text(encoding='utf-8'))); out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print({k:v for k,v in result.items() if k!='candidates'})
if __name__=='__main__':main()
