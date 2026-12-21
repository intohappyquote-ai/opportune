"""Run a bounded classification cycle using private local state.

No source collection, public cache upload, or production publication is performed.
Input must already be normalized and permitted for processing.
"""
import argparse
import importlib.util
import json
from pathlib import Path

def load_module(name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(name+'.py'))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

semantic=load_module('classify-semantic')
source=load_module('map-source-categories')
rules=load_module('classify-rules')
hybrid=load_module('classify-hybrid')
checker=load_module('check-hybrid')
REVISION='e8f8c211226b894fcb81acc59f3b34ba3efd5f42'

def cycle(data,tax,cache,model,limit,revision=REVISION):
    src=source.run(data,tax)
    rule=rules.run(data,tax)
    sem,next_cache=semantic.run(data,tax,model,limit,cache,revision)
    combined=hybrid.combine(src,rule,sem)
    checker.check(combined,src,rule,sem)
    summary={'totalCount':len(data['data']),
             'semanticAnalyzedCount':sem['totalCount'],
             'newlyAnalyzedCount':sem['newlyAnalyzedCount'],
             'cacheHitCount':sem['cacheHitCount'],
             'pendingCount':sem['pendingCount'],
             'statusCounts':combined['statusCounts'],
             'model':sem['model'],'modelRevision':revision}
    return summary,next_cache,combined

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',required=True)
    p.add_argument('--private-state',required=True,help='Private writable directory outside the repository')
    p.add_argument('--taxonomy',default='schemas/taxonomy-v2.json')
    p.add_argument('--limit',type=int,default=90)
    a=p.parse_args()
    state=Path(a.private_state).resolve()
    repo=Path(__file__).resolve().parents[1]
    if state==repo or repo in state.parents:
        p.error('State must be outside repository; never commit or publish source-derived caches')
    state.mkdir(parents=True,exist_ok=True)
    path=state/'semantic-cache.json'
    cache=read(path) if path.exists() else {}
    def factory():
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(semantic.MODEL,revision=REVISION,device='cpu',trust_remote_code=False)
    try:
        summary,next_cache,combined=cycle(read(a.input),read(a.taxonomy),cache,factory,a.limit)
        # Only commit cache after integrity checks succeed.
        semantic.write_json(state/'hybrid.json',combined)
        semantic.write_json(path,next_cache)
        semantic.write_json(state/'summary.json',summary)
        print(json.dumps(summary,ensure_ascii=False))
    except Exception:
        raise SystemExit('Classification cycle failed; no raw records logged')

if __name__=='__main__':
    main()
