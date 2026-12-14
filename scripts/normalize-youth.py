"""Convert collected youth policies to OPPORTUNE v1, without inferring eligibility."""
import argparse, json, os, re, tempfile, zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
from jsonschema import Draft202012Validator, FormatChecker

def clean(v):
    return str(v).strip() or None if v is not None else None

def url(v):
    v=clean(v)
    try:
        if v and not any(c.isspace() for c in v) and urlsplit(v).scheme in ('http','https') and urlsplit(v).hostname: return v
    except ValueError: pass
    return None

def day(v):
    try: return datetime.strptime(v,'%Y%m%d').date()
    except (ValueError,TypeError): return None

def record_day(v):
    try: return datetime.fromisoformat(v).date().isoformat()
    except (ValueError,TypeError): return None

ALIASES={'교육･직업훈련':'교육','교육·직업훈련':'교육','금융･복지･문화':'금융·복지·문화','복지문화':'금융·복지·문화','참여･기반':'참여·권리','참여권리':'참여·권리'}

def categories(r):
    return list(dict.fromkeys(ALIASES.get(x.strip(),x.strip()) for x in (clean(r.get('lclsfNm')) or '').split(',') if x.strip()))

def normalize(r,stamp,today):
    sid,title=clean(r.get('plcyNo')),clean(r.get('plcyNm'))
    if not sid or not title: raise ValueError('Missing policy ID or title')
    cats=categories(r)
    # Only unambiguous housing source categories get a provisional type.
    kind='housing' if cats==['주거'] else 'unknown'
    period=clean(r.get('aplyYmd')); start=end=None
    m=re.fullmatch(r'(\d{8})\s*~\s*(\d{8})',period or '')
    if m:
        a,b=map(day,m.groups())
        if a and b and a<=b: start,end=a,b
    state=('closed' if today>end else 'upcoming' if today<start else 'open') if start and end else 'unknown'
    fields=('sprtTrgtMinAge','sprtTrgtMaxAge','sprtTrgtAgeLmtYn','earnCndSeCd','earnMinAmt','earnMaxAmt','earnEtcCn','schoolCd','jobCd','mrgSttsCd','zipCd','plcyMajorCd','addAplyQlfcCndCn','ptcpPrpTrgtCn')
    text='\n'.join(label+': '+v for k,label in [('addAplyQlfcCndCn','추가 신청 자격'),('ptcpPrpTrgtCn','참여 제한 대상'),('earnEtcCn','소득 기타 조건')] if (v:=clean(r.get(k)))) or None
    return dict(schemaVersion=1,id='youth:'+sid,title=title,type=kind,summary=clean(r.get('plcyExplnCn')) or clean(r.get('plcySprtCn')),categories=cats,provider={'name':clean(r.get('sprvsnInstCdNm')) or clean(r.get('operInstCdNm')) or '미확인','kind':'unknown'},source={'key':'youth','recordId':sid,'url':url(r.get('refUrlAddr1')) or url(r.get('refUrlAddr2')),'collectedAt':stamp,'reuseStatus':'unverified','licenseUrl':None},eligibility={'text':text,'age':None,'regions':None,'classification':{k:r.get(k) for k in fields}},application={'url':url(r.get('aplyUrlAddr')),'periodText':period,'start':start.isoformat() if start else None,'end':end.isoformat() if end else None,'status':'dated' if start else 'unknown','observedState':state,'stateAsOf':today.isoformat()},dates={'registered':record_day(r.get('frstRegDt')),'modified':record_day(r.get('lastMdfcnDt'))},searchTerms=list(dict.fromkeys(v for v in [clean(r.get('plcyKywdNm')),clean(r.get('mclsfNm'))] if v)),sourceDetails=r)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='policies.json'); p.add_argument('--schema',default='schemas/opportunity-schema.json'); p.add_argument('--output',default='normalized/youth.json'); a=p.parse_args()
    if a.input.endswith('.zip'):
        with zipfile.ZipFile(a.input) as z: src=json.loads(z.read('policies.json'))
    else: src=json.loads(Path(a.input).read_text(encoding='utf-8'))
    stamp=src['metadata']['collectedAt']; today=datetime.fromisoformat(stamp).astimezone(ZoneInfo('Asia/Seoul')).date(); rows=src['data']
    if len(rows)!=src['metadata']['total']: raise ValueError('Count mismatch')
    result=[normalize(r,stamp,today) for r in rows]
    if len({r['id'] for r in result})!=len(result): raise ValueError('Duplicate ID')
    validator=Draft202012Validator(json.loads(Path(a.schema).read_text()),format_checker=FormatChecker())
    for original,r in zip(rows,result):
        validator.validate(r)
        if r['sourceDetails']!=original: raise ValueError('Original data changed')
    states=dict(Counter(r['application']['observedState'] for r in result)); types=dict(Counter(r['type'] for r in result)); out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    meta={'schemaVersion':1,'count':len(result),'collectedAt':stamp,'observedStates':states,'types':types}
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=out.parent,delete=False) as f:
        json.dump({'metadata':meta,'data':result},f,ensure_ascii=False,indent=2); temp=f.name
    os.replace(temp,out); print(json.dumps(meta,ensure_ascii=False))
if __name__=='__main__': main()
