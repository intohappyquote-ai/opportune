import argparse, json, os, tempfile
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator, FormatChecker

def clean(v):
    return str(v).strip() or None if v is not None else None

def url(v):
    v=clean(v)
    if v and urlsplit(v).scheme in ('https','http') and urlsplit(v).hostname and not any(c.isspace() for c in v): return v
    return None

def day(v):
    try: return datetime.strptime(str(v), '%Y%m%d').date()
    except (ValueError,TypeError): return None

def normalize(r, stamp, today):
    sid=clean(r.get('pbanc_sn')); title=clean(r.get('biz_pbanc_nm'))
    if not sid or not title: raise ValueError('Missing ID or title')
    start,end=day(r.get('pbanc_rcpt_bgng_dt')),day(r.get('pbanc_rcpt_end_dt'))
    valid=bool(start and end and start<=end)
    state=('closed' if today>end else 'upcoming' if today<start else 'open' if r.get('rcrt_prgs_yn')=='Y' else 'unknown') if valid else 'unknown'
    region=clean(r.get('supt_regin')); category=clean(r.get('supt_biz_clsfc'))
    return dict(schemaVersion=1,id='kstartup:'+sid,title=title,type='startup',summary=clean(r.get('pbanc_ctnt')),categories=[category] if category else [],provider={'name':clean(r.get('pbanc_ntrp_nm')) or '미확인','kind':'unknown'},source={'key':'kstartup','recordId':sid,'url':url(r.get('detl_pg_url')),'collectedAt':stamp,'reuseStatus':'unverified','licenseUrl':'https://www.data.go.kr/data/15125364/openapi.do'},eligibility={'text':clean(r.get('aply_trgt_ctnt')),'age':None,'regions':None,'classification':{k:r.get(k) for k in ('biz_trgt_age','biz_enyy','aply_trgt','supt_regin','aply_excl_trgt_ctnt')}},application={'url':url(r.get('biz_aply_url')) or url(r.get('aply_mthd_onli_rcpt_istc')),'periodText':f'{r.get("pbanc_rcpt_bgng_dt")} ~ {r.get("pbanc_rcpt_end_dt")}', 'start':start.isoformat() if start else None,'end':end.isoformat() if end else None,'status':'dated' if valid else 'unknown','observedState':state,'stateAsOf':today.isoformat()},dates={'registered':None,'modified':None},searchTerms=[v for v in (region,category) if v],sourceDetails=r)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='announcements.json'); p.add_argument('--schema',default='schemas/opportunity-schema.json'); p.add_argument('--output',default='normalized/kstartup.json'); a=p.parse_args()
    src=json.loads(Path(a.input).read_text()); stamp=src['metadata']['collectedAt']; today=datetime.fromisoformat(stamp).astimezone(ZoneInfo('Asia/Seoul')).date(); rows=src['data']; assert len(rows)==src['metadata']['count']
    result=[normalize(r,stamp,today) for r in rows]; ids=[r['id'] for r in result]
    if len(set(ids))!=len(ids): raise ValueError('Duplicate ID')
    validator=Draft202012Validator(json.loads(Path(a.schema).read_text()),format_checker=FormatChecker())
    for r in result: validator.validate(r)
    from collections import Counter
    counts=dict(Counter(r['application']['observedState'] for r in result)); out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=out.parent,delete=False) as f:
        json.dump({'metadata':{'schemaVersion':1,'count':len(result),'collectedAt':stamp,'observedStates':counts},'data':result},f,ensure_ascii=False,indent=2); temp=f.name
    os.replace(temp,out); print(len(result),counts)
if __name__=='__main__': main()
