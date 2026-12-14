"""Offline GOV24 adapter. Does not modify existing datasets. Requires jsonschema."""
import argparse, json, pathlib, re, os
from datetime import date
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator, FormatChecker

def read(p): return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))
def text(v): return str(v).strip() if v is not None and str(v).strip() else None
def url(v):
    v=text(v)
    if not v: return None
    try:
        u=urlsplit(v)
        return v if u.scheme in ('http','https') and u.hostname and not u.username and not u.password else None
    except ValueError: return None
def day(v):
    v=text(v) or ''
    m=re.fullmatch(r'(\d{4})(\d{2})(\d{2})(?:\d{6})?',v) or re.match(r'^(\d{4})[-./](\d{1,2})[-./](\d{1,2})(?=$|[ T.])',v)
    try: return date(*map(int,m.groups())).isoformat() if m else None
    except ValueError: return None

def period(r):
    t=text(r.get('신청기한')); a=b=None; status='unknown'
    if t and re.fullmatch(r'신청\s*불필요',t): status='not_required'
    elif (t and re.fullmatch(r'상시\s*신청|상시|연중\s*신청',t)) or (not t and r.get('신청기한유형')=='상시신청'): status='always'
    elif t:
        m=re.fullmatch(r'(\d{4}[-./]\s*\d{1,2}[-./]\s*\d{1,2})\.?\s*[~～–]\s*(\d{4}[-./]\s*\d{1,2}[-./]\s*\d{1,2})\.?',t)
        if m:
            a,b=(day(re.sub(r'\s+','',s)) for s in m.groups())
            if a and b and a<=b: status='dated'
            else: a=b=None
    return dict(url=url(r.get('상세조회URL')),periodText=t,start=a,end=b,status=status)

def normalize(r,c,stamp):
    sid=r['서비스ID']; title=text(r.get('서비스명')); lo,hi=c.get('JA0110'),c.get('JA0111')
    age=dict(min=lo,max=hi,basis='source_classification') if type(lo) is int and type(hi) is int and 0<=lo<=hi<=120 else None
    kinds={'시군구':'local_government','광역시도':'local_government','중앙행정기관':'government','공공기관':'public','지방출자_출연기관':'public','지방공기업':'public','교육청':'government'}
    cat=text(r.get('서비스분야'))
    return dict(schemaVersion=1,id='gov24:'+sid,legacyId=sid,title=title,summary=text(r.get('서비스목적요약')),type='benefit',categories=[cat] if cat else [],provider=dict(name=text(r.get('소관기관명')) or '기관 확인 필요',kind=kinds.get(r.get('소관기관유형'),'unknown')),source=dict(key='gov24',recordId=sid,url=url(r.get('상세조회URL')),collectedAt=stamp,reuseStatus='unverified',licenseUrl=None),eligibility=dict(text=text(r.get('지원대상')),age=age,regions=None,classification={k:v for k,v in c.items() if k.startswith('JA')}),application=period(r),dates=dict(registered=day(r.get('등록일시')),modified=day(r.get('수정일시'))),searchTerms=[],sourceDetails={k:r.get(k) for k in ('선정기준','지원내용','신청방법','접수기관','전화문의','지원유형','사용자구분')})

def main():
    p=argparse.ArgumentParser();p.add_argument('--opportunities',default='opportunities.json');p.add_argument('--conditions',default='conditions.json');p.add_argument('--schema',default='schemas/opportunity-schema.json');p.add_argument('--output',default='normalized/gov24.json');a=p.parse_args()
    o,c,s=read(a.opportunities),read(a.conditions),read(a.schema); Draft202012Validator.check_schema(s); validator=Draft202012Validator(s,format_checker=FormatChecker()); rows=o['data']; conditions=c['data']; ids=[r['서비스ID'] for r in rows]
    if not ids or len(ids)!=len(set(ids)) or len(ids)!=o['totalCount'] or len(ids)!=c['totalCount'] or set(ids)!=set(conditions): raise ValueError('Dataset IDs/count mismatch')
    result=[]
    for r in rows:
        sid=r['서비스ID']; cond=conditions[sid]
        if cond.get('서비스ID')!=sid or cond.get('서비스명')!=r.get('서비스명'): raise ValueError('Condition identity mismatch: '+sid)
        n=normalize(r,cond,o['updatedAt']); validator.validate(n); result.append(n)
    out=pathlib.Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps(dict(schemaVersion=1,source='gov24',updatedAt=o['updatedAt'],conditionsUpdatedAt=c['updatedAt'],totalCount=len(result),data=result),ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8');os.replace(tmp,out)
    print('Validated normalized records:',len(result)); print('Output:',out)
if __name__=='__main__': main()
