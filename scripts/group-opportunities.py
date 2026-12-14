"""Group only explicitly reviewed cross-source pairs; retain all original records."""
import argparse, json, os, tempfile
from pathlib import Path
from collections import Counter

def group(doc, candidates, approvals):
    rows=doc['data']; by={r['id']:r for r in rows}
    if len(by)!=len(rows) or doc['totalCount']!=len(rows) or candidates['inputCount']!=len(rows): raise ValueError('Input mismatch')
    pairs={tuple(sorted(c['ids'])):c for c in candidates['candidates']}
    if len(pairs)!=len(candidates['candidates']): raise ValueError('Duplicate candidate')
    used=set(); groups=[]
    for a in approvals:
        ids=tuple(sorted(a['ids']))
        if len(ids)!=2 or ids not in pairs or not a.get('reason','').strip(): raise ValueError('Invalid approval')
        if any(i not in by or i in used for i in ids): raise ValueError('Unknown or overlapping ID')
        if pairs[ids]['conflicts']: raise ValueError('Conflicting candidate requires separate investigation')
        if by[ids[0]]['source']['key']==by[ids[1]]['source']['key']: raise ValueError('Same source')
        used.update(ids); groups.append({'id':ids[0],'memberIds':list(ids),'reviewReason':a['reason']})
    groups.extend({'id':i,'memberIds':[i]} for i in sorted(by) if i not in used)
    assert Counter(i for g in groups for i in g['memberIds'])==Counter(by.keys())
    return {'schemaVersion':1,'recordCount':len(rows),'groupCount':len(groups),'approvedPairs':len(approvals),'pendingPairs':len(pairs)-len(approvals),'groups':groups}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='integration-preview/merged.json');p.add_argument('--candidates',default='integration-preview/duplicate-candidates.json');p.add_argument('--approvals');p.add_argument('--output',default='integration-preview/groups.json');a=p.parse_args()
    load=lambda x:json.loads(Path(x).read_text(encoding='utf-8'))
    result=group(load(a.input),load(a.candidates),load(a.approvals) if a.approvals else [])
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=out.parent,delete=False) as f:
        json.dump(result,f,ensure_ascii=False);name=f.name
    os.replace(name,out);print({k:v for k,v in result.items() if k!='groups'})
if __name__=='__main__':main()
