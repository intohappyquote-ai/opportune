"""Generate non-authoritative classification candidates without modifying source records."""
import argparse, json, collections, os, tempfile
from pathlib import Path

def map_record(record, taxonomy):
    source=record['source']['key']
    mapping=taxonomy['sourceMappings'].get(source,{})
    evidence=[]; unmapped=[]
    for category in record.get('categories',[]):
        tags=mapping.get(category,[])
        if not tags: unmapped.append(category)
        for tag in tags:
            if tag not in taxonomy['purpose']: raise ValueError('Unknown taxonomy tag: '+tag)
            evidence.append({'tag':tag,'source':source,'category':category,'method':'source_category_mapping'})
    return {'id':record['id'],'purposeCandidates':sorted({e['tag'] for e in evidence}), 'purposeConfirmed':[], 'supportCandidates':[], 'targetCandidates':[], 'evidence':evidence,'unmappedCategories':unmapped}

def run(dataset,taxonomy):
    rows=dataset['data']; ids=set(); out=[]
    if dataset.get('totalCount',len(rows))!=len(rows): raise ValueError('Count mismatch')
    for row in rows:
        if row['id'] in ids: raise ValueError('Duplicate ID')
        ids.add(row['id']); out.append(map_record(row,taxonomy))
    counts=collections.Counter(t for r in out for t in r['purposeCandidates'])
    return {'taxonomyVersion':taxonomy['version'],'totalCount':len(out),'withCandidates':sum(bool(r['purposeCandidates']) for r in out),'candidateCounts':dict(counts),'unmappedCategories':dict(collections.Counter(c for r in out for c in r['unmappedCategories'])),'data':out}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='normalized/merged.json');p.add_argument('--taxonomy',default='schemas/taxonomy-v2.json');p.add_argument('--output',default='normalized/source-category-preview.json');a=p.parse_args()
    result=run(json.loads(Path(a.input).read_text()),json.loads(Path(a.taxonomy).read_text())); dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=dest.parent,delete=False) as f:
        json.dump(result,f,ensure_ascii=False); tmp=f.name
    os.replace(tmp,dest);print(json.dumps({k:v for k,v in result.items() if k!='data'},ensure_ascii=False))
if __name__=='__main__': main()
