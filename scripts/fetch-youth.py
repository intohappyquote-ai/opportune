import os, json, sys, time
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
URL='https://www.youthcenter.go.kr/go/ythip/getPlcy'

def collect(fetch):
    rows=[]; ids=set(); total=None; size=100; page=1
    while True:
        if page>1000: raise ValueError('Page limit exceeded')
        data=fetch(page,size)
        if str(data.get('resultCode'))!='200': raise ValueError('API result code')
        result=data['result']; p=result['pagging']; batch=result['youthPolicyList']
        t=int(p['totCount']); s=int(p['pageSize'])
        if t<0 or s<1 or int(p['pageNum'])!=page: raise ValueError('Invalid pagination')
        if total is None: total=t; size=s
        if t!=total or s!=size: raise ValueError('Pagination changed')
        if not isinstance(batch,list) or len(batch)!=min(size,total-len(rows)): raise ValueError('Unexpected page length')
        for r in batch:
            ident=r.get('plcyNo')
            if not isinstance(ident,str) or not ident.strip() or ident in ids: raise ValueError('Missing or duplicate policy ID')
            ids.add(ident); rows.append(r)
        print(f'Page {page}: {len(rows)}/{total}',flush=True)
        if len(rows)==total: return rows,dict(total=total,pages=page,pageSize=size,duplicates=0,collectedAt=datetime.now(timezone.utc).isoformat())
        page+=1

def main():
    key=os.environ.get('YOUTH_API_KEY','').strip()
    if not key: sys.exit('Missing YOUTH_API_KEY')
    def fetch(page,size):
        params=dict(apiKeyNm=key,pageNum=page,pageSize=size,rtnType='json',pageType=1)
        for attempt in range(3):
            try:
                with urlopen(Request(URL+'?'+urlencode(params),headers={'Accept':'application/json'}),timeout=45) as res: raw=res.read(20_000_001)
                if len(raw)>20_000_000 or key.encode() in raw: raise ValueError('Unsafe response')
                data=json.loads(raw); time.sleep(.3); return data
            except (OSError,TimeoutError):
                if attempt==2: raise
                time.sleep(2**attempt)
    try:
        rows,report=collect(fetch)
        out=Path('youth-collection'); out.mkdir(exist_ok=True)
        for name,obj in [('policies.json',{'metadata':report,'data':rows}),('report.json',report)]:
            (out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
    except Exception as e: sys.exit('Collection failed: '+type(e).__name__+(f' HTTP {e.code}' if hasattr(e,'code') else ''))
if __name__=='__main__': main()
