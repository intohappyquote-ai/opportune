import argparse,json,os,tempfile
from pathlib import Path
MODEL='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
DESCRIPTIONS={'employment':'채용 취업 일자리 인턴 실무 경험 구직 지원','startup':'창업 사업화 스타트업 사업 성장 지원','education':'교육 강의 직업훈련 자격증 역량 개발','academic':'장학금 학비 학자금 학업 연구 지원','housing':'주거 임대주택 월세 전세 주택 지원','finance':'자산 형성 대출 융자 채무 금융 지원','living':'생활비 교통비 에너지 일상생활 지원','health':'의료 치료 건강검진 심리 상담','culture':'문화 예술 여행 관광 체육 여가','participation':'공모전 봉사 대외활동 참여 경험','welfare':'돌봄 육아 가족 사회복지 지원','agriculture':'농업 어업 축산 영농 귀농 지원'}
def document(r):
 d=r.get('sourceDetails') or {}; parts=[r.get('title'),r.get('summary')]+[d.get(k) for k in ('지원내용','support_ctnt','plcySprtCn')];return ' '.join(x.strip() for x in parts if isinstance(x,str) and x.strip())
def rank(scores,tags):
 return [{'tag':tags[i],'similarity':round(float(scores[i]),5)} for i in sorted(range(len(tags)),key=lambda i:(-scores[i],tags[i]))[:3]]
def run(data,tax,model,limit):
 rows=data['data'];ids=[r['id'] for r in rows];assert len(ids)==len(set(ids))==data.get('totalCount',len(ids));assert set(DESCRIPTIONS)<=set(tax['purpose'])
 # deterministic source-stratified sample
 groups={}
 for r in rows:groups.setdefault(r['id'].split(':',1)[0],[]).append(r)
 import random
 rng=random.Random(42)
 for g in groups.values():rng.shuffle(g)
 selected=[]
 while len(selected)<min(limit,len(rows)):
  for k in sorted(groups):
   if groups[k] and len(selected)<limit:selected.append(groups[k].pop())
 tags=list(DESCRIPTIONS); labels=model.encode(list(DESCRIPTIONS.values()),normalize_embeddings=True);out=[]
 for r in selected:
  s=document(r); candidates=[]
  if s:
   # Split long descriptions to avoid relying only on truncated opening text.
   chunks=[s[i:i+350] for i in range(0,min(len(s),2100),350)]
   vectors=model.encode(chunks,normalize_embeddings=True);scores=(vectors@labels.T).mean(axis=0);candidates=rank(scores,tags)
  out.append({'id':r['id'],'purposeCandidates':candidates})
 return {'model':MODEL,'taxonomyVersion':tax['version'],'totalCount':len(out),'scoreMeaning':'cosine similarity, not probability or verified classification','data':out}
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',default='normalized/merged.json');p.add_argument('--taxonomy',default='schemas/taxonomy-v2.json');p.add_argument('--output',default='semantic-preview.json');p.add_argument('--limit',type=int,default=90);a=p.parse_args();
 if a.limit<1:raise ValueError('limit must be positive')
 from sentence_transformers import SentenceTransformer
 result=run(json.loads(Path(a.input).read_text()),json.loads(Path(a.taxonomy).read_text()),SentenceTransformer(MODEL,device='cpu'),a.limit);dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=dest.parent,delete=False) as f:json.dump(result,f,ensure_ascii=False);tmp=f.name
 os.replace(tmp,dest);print('Analyzed',result['totalCount'])
if __name__=='__main__':main()
