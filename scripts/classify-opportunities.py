#!/usr/bin/env python3
"""Experimental semantic multilabel classifier. Does not modify source data."""
import argparse, json, hashlib, re, os
from pathlib import Path
from collections import Counter
LABELS={
'benefit':('생활비 의료비 출산 양육 복지 지원금 감면 보조금','생활비|의료비|출산지원|양육수당|생계비|장려금|지원금|감면'),
'scholarship':('학생 장학금 등록금 학비 학업 지원','장학금|장학생|등록금|학비'),
'job':('구직자 채용 일자리 취업 알선 고용 모집','채용|일자리|취업알선|구직'),
'internship':('체험형 인턴 인턴십 직무 실습','인턴십|인턴|직무실습'),
 'training':('교육 과정 직업훈련 자격증 강좌 기술 교육','교육|훈련|강좌|자격증'),
 'startup':('창업자 사업화 예비창업 창업 자금 지원','창업|사업화'),
 'housing':('주거 월세 전세 임대주택 주택 구입 지원','주거|월세|전세|임대주택|주택'),
 'contest':('공모전 경진대회 작품 아이디어 경쟁 시상','공모전|경진대회|아이디어대회'),
 'activity':('서포터즈 봉사활동 대외활동 체험 프로그램','서포터즈|봉사활동|대외활동|체험활동')}
MODEL='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
VERSION='alpha5.1'
def rows(doc):
    return doc['data'] if isinstance(doc,dict) else doc

def adapt(r):
    if '서비스ID' in r:
        return 'gov24:'+str(r['서비스ID']), str(r.get('서비스명') or ''), ' '.join(str(r.get(k) or '') for k in ['서비스목적요약','서비스분야','지원대상','지원내용'])
    return r['id'],str(r['title']), ' '.join([str(r.get('summary') or ''), ' '.join(r.get('categories') or []),str((r.get('eligibility') or {}).get('text') or ''),str(r.get('sourceDetails') or '')])

def classify(items, model=None):
    sims=None
    if model is not None:
        prototypes=model.encode([v[0] for v in LABELS.values()],normalize_embeddings=True)
        vectors=model.encode([title+' '+body[:1200] for _,title,body in items],normalize_embeddings=True,batch_size=16,show_progress_bar=False)
        sims=vectors@prototypes.T
    for i,(sid,title,body) in enumerate(items):
        evidence={}
        for j,(k,(_,pattern)) in enumerate(LABELS.items()):
            hit=re.search(pattern,title)
            sim=float(sims[i,j]) if sims is not None else None
            # Experimental thresholds; not calibrated probabilities.
            if hit or (sim is not None and sim>=.48):
                evidence[k]={'titleMatch':hit.group() if hit else None,'similarity':round(sim,4) if sim is not None else None}
        types=list(evidence) or ['unknown']
        yield sid,{'types':types,'evidence':evidence,'reviewRequired':not evidence or any(not v['titleMatch'] for v in evidence.values()),'inputHash':hashlib.sha256((title+'\n'+body).encode()).hexdigest()}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input',default='opportunities.json');p.add_argument('--output',default='analysis/classification-preview.json');p.add_argument('--limit',type=int,default=0);p.add_argument('--rules-only',action='store_true');a=p.parse_args()
    doc=json.loads(Path(a.input).read_text());items=[adapt(r) for r in rows(doc)];items=items[:a.limit] if a.limit>0 else items
    if len({x[0] for x in items})!=len(items):raise ValueError('Duplicate IDs')
    model=None
    if not a.rules_only:
        from sentence_transformers import SentenceTransformer
        model=SentenceTransformer(MODEL,device='cpu',trust_remote_code=False)
    result={}
    for start in range(0,len(items),128):result.update(classify(items[start:start+128],model))
    counts=Counter(k for r in result.values() for k in r['types']);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps({'version':VERSION,'mode':'rules-only' if a.rules_only else 'semantic-hybrid','model':None if a.rules_only else MODEL,'totalCount':len(result),'counts':dict(counts),'data':result},ensure_ascii=False,indent=2));os.replace(tmp,out)
    print('Records:',len(result),'Types:',dict(counts),'Review:',sum(r['reviewRequired'] for r in result.values()))
if __name__=='__main__':main()
