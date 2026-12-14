import argparse,json,re,os,tempfile,collections,unicodedata
from pathlib import Path
VERSION='1.0'
RULES={
'purpose':{'employment':'채용|취업|일자리|인턴십|구직','startup':'창업|스타트업|사업화','education':'직업훈련|교육과정|역량강화|자격증|교육 프로그램','academic':'장학금|학자금|등록금|학비','housing':'월세|전세|임대주택|주거비|주택구입','finance':'자산형성|채무조정|대출|융자|신용보증','living':'생활비|교통비|에너지바우처|난방비','health':'의료비|건강검진|심리상담|치료비','culture':'문화예술|관광|여행|체육','participation':'공모전|경진대회|봉사활동|대외활동','welfare':'육아|돌봄|양육|사회복지','agriculture':'영농|어업|귀농|농업|축산'},
'support':{'cash':'현금 지급|지원금 지급|장학금 지급|수당 지급|보조금 지급','finance':'대출|융자|신용보증','discount':'비용 감면|요금 감면|할인|세액공제','goods':'물품 제공|장비 제공|현물 지원','space':'입주공간|사무공간|임대주택|공간 제공','education':'교육 제공|교육 실시|직업훈련|교육과정','professional':'컨설팅|멘토링|상담 제공','activity':'인턴십|공모전|봉사활동','employment':'직접 채용|근로계약 체결|직원 모집','voucher':'바우처|이용권|쿠폰'},
 'target':{'youth':'청년','student':'대학생|대학원생','employee':'직장인|재직자|근로자','jobseeker':'구직자|미취업자','entrepreneur':'예비창업자|창업자|창업기업','small_business':'소상공인','farmer_fisher':'농업인|어업인|농어업인','senior':'고령자|노인','general':'일반시민|전 국민'}}
def clean(v): return unicodedata.normalize('NFKC',v) if isinstance(v,str) else ''
def classify(r):
 d=r.get('sourceDetails',{}); support=next((clean(d.get(k)) for k in ('지원내용','support_ctnt','plcySprtCn') if d.get(k)), '')
 fields={'title':clean(r.get('title')),'summary':clean(r.get('summary')),'support':support,'eligibility':clean(r.get('eligibility',{}).get('text'))}
 out={'id':r['id'],'evidence':[]}
 for axis,rules in RULES.items():
  tags=[]
  allowed={'purpose':['title','summary'],'support':['support'],'target':['title','eligibility']}[axis]
  for tag,pattern in rules.items():
   for field in allowed:
    m=re.search(pattern,fields[field]);
    if m:
     tags.append(tag);out['evidence'].append({'axis':axis,'tag':tag,'field':field,'match':m.group(),'method':'keyword_candidate'});break
  out[axis+'Candidates']=sorted(tags)
 return out
def run(data,tax):
 for axis,rules in RULES.items():
  if not set(rules)<=set(tax[axis]):raise ValueError('Unknown tag')
 rows=data['data'];ids=[r['id'] for r in rows]
 if len(set(ids))!=len(ids) or data.get('totalCount',len(rows))!=len(rows):raise ValueError('Invalid IDs or count')
 result=[classify(r) for r in rows]
 return {'ruleVersion':VERSION,'taxonomyVersion':tax['version'],'totalCount':len(rows),'coverage':{a:sum(bool(r[a+'Candidates']) for r in result) for a in RULES},'data':result}
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',default='normalized/merged.json');p.add_argument('--taxonomy',default='schemas/taxonomy-v2.json');p.add_argument('--output',default='normalized/rule-preview.json');a=p.parse_args();result=run(json.loads(Path(a.input).read_text()),json.loads(Path(a.taxonomy).read_text()));dest=Path(a.output);dest.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=dest.parent,delete=False) as f:json.dump(result,f,ensure_ascii=False);tmp=f.name
 os.replace(tmp,dest);print({k:v for k,v in result.items() if k!='data'})
if __name__=='__main__':main()
