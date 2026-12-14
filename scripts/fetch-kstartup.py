import json, os, sys, time
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlencode, quote, quote_plus
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError

URL = 'https://apis.data.go.kr/B552735/kisedKstartupService02/getAnnouncementInformation02'
SIZE = 100

def fetch(key, page):
    params = urlencode({'serviceKey':key,'page':page,'perPage':SIZE,'returnType':'json','cond[rcrt_prgs_yn::EQ]':'Y'})
    for attempt in range(3):
        try:
            with urlopen(Request(URL+'?'+params,headers={'Accept':'application/json'}),timeout=60) as r:
                payload=json.load(r)
            raw=json.dumps(payload,ensure_ascii=False)
            if any(s in raw for s in {key,quote(key,safe=''),quote_plus(key)}):
                raise ValueError('Credential detected in response')
            return payload
        except HTTPError as e:
            if e.code not in (429,500,502,503,504) or attempt==2:
                raise ValueError(f'HTTP error {e.code}') from None
        except (URLError,TimeoutError):
            if attempt==2: raise ValueError('Connection failed') from None
        time.sleep(2**attempt)

def collect(get):
    rows=[]; ids=set(); expected=None; page=1
    while True:
        p=get(page)
        if not isinstance(p,dict): raise ValueError('Invalid response')
        n=int(p['matchCount']); size=int(p['perPage'])
        if n<0 or size<1 or size>SIZE or int(p['page'])!=page: raise ValueError('Invalid pagination')
        if expected is None: expected=n; first_size=size
        if n!=expected or size!=first_size: raise ValueError('Dataset changed during collection')
        data=p.get('data'); data=data.get('item') if isinstance(data,dict) else data
        if not isinstance(data,list) or int(p['currentCount'])!=len(data) or len(data)!=min(size,max(0,expected-len(rows))): raise ValueError('Incomplete page')
        for r in data:
            if not isinstance(r,dict) or not r.get('pbanc_sn') or not r.get('biz_pbanc_nm') or r.get('rcrt_prgs_yn')!='Y': raise ValueError('Invalid or non-active record')
            sid=str(r['pbanc_sn'])
            if sid in ids: raise ValueError('Duplicate announcement ID')
            ids.add(sid); rows.append(r)
        print(f'Page {page}: {len(rows)}/{expected}',flush=True)
        if len(rows)==expected: return rows,page
        page+=1
        if page>1000: raise ValueError('Page limit exceeded')

def main():
    key=os.environ.get('DATA_GO_KR_API_KEY','').strip()
    if not key: sys.exit('Missing API key')
    try: rows,pages=collect(lambda page:fetch(key,page))
    except (ValueError,KeyError,TypeError,OverflowError): sys.exit('Collection failed validation; no output published')
    out=Path('kstartup-collection-output'); out.mkdir(exist_ok=True)
    meta={'collectedAt':datetime.now(timezone.utc).isoformat(),'count':len(rows),'pages':pages,'filter':'rcrt_prgs_yn=Y','uniqueIds':len(rows),'fields':sorted(set().union(*(r.keys() for r in rows)))}
    for name,obj in [('announcements.json',{'metadata':meta,'data':rows}),('report.json',meta)]:
        tmp=out/(name+'.tmp'); tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(out/name)

if __name__=='__main__': main()
