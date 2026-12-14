"""Combine classification evidence without asserting verified labels."""
import argparse, json, zipfile
from collections import Counter
from pathlib import Path

def index(doc):
    rows=doc['data']; out={r['id']:r for r in rows}
    if len(out)!=len(rows): raise ValueError('Duplicate IDs')
    return out

def combine(source,rules,semantic):
    if any(str(d['taxonomyVersion'])!='2' for d in (source,rules,semantic)): raise ValueError('Taxonomy mismatch')
    s,r,a=map(index,(source,rules,semantic))
    if s.keys()!=r.keys() or not a.keys()<=s.keys(): raise ValueError('ID mismatch')
    result=[]
    for key, row in s.items():
        rule=r[key]; ai=a.get(key)
        official=set(row['purposeCandidates']); explicit=set(rule['purposeCandidates'])
        ranked=ai['purposeCandidates'] if ai else []
        top=ranked[0]['tag'] if ranked else None
        candidates=[]
        for tag in sorted(official|explicit|{x['tag'] for x in ranked}):
            methods=[m for m,yes in [('source',tag in official),('rule',tag in explicit),('semantic_top',tag==top),('semantic_alternative',tag!=top and any(x['tag']==tag for x in ranked))] if yes]
            status='priority_candidate' if tag in official and tag in explicit and tag==top else 'evidence_candidate' if tag in official and tag in explicit else 'review'
            candidates.append({'tag':tag,'status':status,'methods':methods})
        order={'priority_candidate':0,'evidence_candidate':1,'review':2}
        candidates.sort(key=lambda x:(order[x['status']],x['tag']))
        result.append({'id':key,'semanticAnalyzed':ai is not None,'purposeCandidates':candidates,'status':candidates[0]['status'] if candidates else 'unknown','supportCandidates':rule['supportCandidates'],'targetCandidates':rule['targetCandidates'],'evidence':{'source':row.get('evidence',[]),'rule':rule.get('evidence',[]),'semantic':ranked}})
    return {'taxonomyVersion':2,'hybridVersion':'0.1','totalCount':len(result),'statusCounts':dict(Counter(x['status'] for x in result)),'semanticAnalyzedCount':len(a),'data':result}

def main():
    p=argparse.ArgumentParser();p.add_argument('--zip');p.add_argument('--source',default='source.json');p.add_argument('--rules',default='rules.json');p.add_argument('--semantic',default='semantic.json');p.add_argument('--output',default='hybrid-preview.json');args=p.parse_args()
    if args.zip:
        with zipfile.ZipFile(args.zip) as z: docs=[json.loads(z.read(n)) for n in ('source.json','rules.json','semantic.json')]
    else: docs=[json.loads(Path(n).read_text(encoding='utf-8')) for n in (args.source,args.rules,args.semantic)]
    out=combine(*docs); dest=Path(args.output);dest.parent.mkdir(parents=True,exist_ok=True);tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8');tmp.replace(dest)
    print({k:v for k,v in out.items() if k!='data'})
if __name__=='__main__': main()
