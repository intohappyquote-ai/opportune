import argparse, json, random, importlib.util, time
from pathlib import Path
from collections import defaultdict
spec=importlib.util.spec_from_file_location('baseline',Path(__file__).with_name('classify-opportunities.py'))
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
MODEL='MoritzLaurer/mDeBERTa-v3-base-mnli-xnli'
LABELS={'benefit':'금전, 물품, 융자, 감면 또는 복지 서비스를 직접 지원하는 사업','scholarship':'학생의 학비 또는 학업을 위한 장학금 지급 사업','job':'실제 채용, 일자리 제공 또는 취업 알선 사업','internship':'인턴 채용 또는 인턴십 참여 기회','training':'교육 과정, 강좌 또는 직업훈련 참여 기회','startup':'창업 준비 또는 창업 기업을 지원하는 사업','housing':'주거비, 주택 구입 또는 임대주택 지원 사업','contest':'작품이나 아이디어를 모집하여 심사하고 시상하는 공모전','activity':'봉사, 서포터즈 또는 대외활동 참여 기회'}
def sample(rows,n):
    groups=defaultdict(list);rng=random.Random(42)
    for r in rows:groups[r.get('서비스분야') or 'unknown'].append(r)
    for g in groups.values():rng.shuffle(g)
    out=[]
    while len(out)<min(n,len(rows)):
        for k in sorted(groups):
            if groups[k] and len(out)<n:out.append(groups[k].pop())
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='opportunities.json');p.add_argument('--output',default='/tmp/comparison.json');p.add_argument('--limit',type=int,default=100);p.add_argument('--sample-only',action='store_true');a=p.parse_args()
    selected=sample(base.rows(json.loads(Path(a.input).read_text())),a.limit);items=[base.adapt(r) for r in selected]
    assert len({i[0] for i in items})==len(items)
    result=[{'id':sid,'title':title,'source':{k:r.get(k) for k in ['서비스분야','서비스목적요약','지원내용','지원대상']},'goldTypes':None} for (sid,title,body),r in zip(items,selected)]
    timings={}
    if not a.sample_only:
        from sentence_transformers import SentenceTransformer
        from transformers import pipeline
        import torch
        torch.set_num_threads(2)
        print('Loading MiniLM',flush=True);t=time.monotonic();m=SentenceTransformer(base.MODEL,device='cpu',trust_remote_code=False);old=dict(base.classify(items,m));timings['baselineSeconds']=round(time.monotonic()-t,2);del m
        print('MiniLM complete:',timings,flush=True);print('Loading NLI model',flush=True);t=time.monotonic();clf=pipeline('zero-shot-classification',model=MODEL,device=-1,trust_remote_code=False)
        reverse={v:k for k,v in LABELS.items()}
        texts=[title+'\n'+body[:900] for _,title,body in items]
        print('NLI model ready; load seconds:',round(time.monotonic()-t,2),flush=True)
        for i,(row,txt) in enumerate(zip(result,texts),1):
            start=time.monotonic()
            pred=clf(txt,candidate_labels=list(reverse),hypothesis_template='이 사업은 {}이다.',multi_label=True,batch_size=4)
            scores={reverse[k]:round(float(v),5) for k,v in zip(pred['labels'],pred['scores'])};row['baseline']=old[row['id']];row['nliScores']=scores;row['nliTypes']=[k for k,v in scores.items() if v>=.8] or ['unknown']
            row['nliInferenceSeconds']=round(time.monotonic()-start,2)
            print(f'NLI {i}/{len(result)}: {row["nliInferenceSeconds"]}s',flush=True)
            dest=Path(a.output);tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps({'partial':True,'completed':i,'total':len(result),'data':result},ensure_ascii=False,indent=2));tmp.replace(dest)
        timings['nliSeconds']=round(time.monotonic()-t,2)
        assert all('nliScores' in r for r in result)
    Path(a.output).write_text(json.dumps({'partial':False,'sampleSeed':42,'model':MODEL,'threshold':.8,'timings':timings,'data':result},ensure_ascii=False,indent=2));print('Records:',len(result),'Timings:',timings)
if __name__=='__main__':main()
