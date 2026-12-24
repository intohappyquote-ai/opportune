"""Group only explicitly reviewed cross-source pairs; retain all original records."""
import argparse, importlib.util, json, os, tempfile
from pathlib import Path
from collections import Counter

_spec=importlib.util.spec_from_file_location('duplicate_discovery',Path(__file__).with_name('find-duplicates.py'))
_discovery=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_discovery)

def group(doc, candidates, approvals):
    # Recompute from current records; old previews or edited evidence cannot
    # authorize a group. A fresh report is required after any record change.
    expected=_discovery.discover(doc)
    if candidates!=expected:
        raise ValueError('Stale or inconsistent candidate report; regenerate and review')
    rows=doc['data']; by={r['id']:r for r in rows}
    pairs={tuple(c['ids']):c for c in expected['candidates']}
    if not isinstance(approvals, list): raise ValueError('Invalid approvals')
    used=set(); groups=[]
    for a in approvals:
        if (not isinstance(a, dict) or not isinstance(a.get('ids'), list)
                or len(a['ids'])!=2 or any(not isinstance(i, str) for i in a['ids'])
                or not isinstance(a.get('reason'), str) or not a['reason'].strip()):
            raise ValueError('Invalid approval')
        ids=tuple(sorted(a['ids']))
        if ids not in pairs: raise ValueError('Invalid approval')
        if any(i not in by or i in used for i in ids): raise ValueError('Unknown or overlapping ID')
        if pairs[ids]['conflicts']: raise ValueError('Conflicting candidate requires separate investigation')
        if by[ids[0]]['source']['key']==by[ids[1]]['source']['key']: raise ValueError('Same source')
        used.update(ids); groups.append({'id':ids[0],'memberIds':list(ids),'reviewReason':a['reason']})
    groups.extend({'id':i,'memberIds':[i]} for i in sorted(by) if i not in used)
    if Counter(i for g in groups for i in g['memberIds'])!=Counter(by.keys()):
        raise ValueError('Record preservation check failed')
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
