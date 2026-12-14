import os, json, sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

URL = 'https://www.youthcenter.go.kr/go/ythip/getPlcy'
def parse(data):
    result = data.get('result')
    if not isinstance(result, dict):
        raise ValueError('Missing result')
    rows = result.get('youthPolicyList')
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ValueError('Missing policy list')
    return rows, result.get('pagging')

def main():
    key = os.environ.get('YOUTH_API_KEY', '').strip()
    if not key:
        sys.exit('Missing YOUTH_API_KEY')
    params = dict(apiKeyNm=key, pageNum=1, pageSize=10, rtnType='json', pageType=1)
    try:
        with urlopen(Request(URL+'?'+urlencode(params), headers={'Accept':'application/json'}), timeout=45) as res:
            raw = res.read(5_000_001)
        if len(raw)>5_000_000: raise ValueError('Response too large')
        if key.encode() in raw: raise ValueError('Credential echoed in response')
        data = json.loads(raw)
        rows, paging = parse(data)
        out = Path('youth-api-test'); out.mkdir(exist_ok=True)
        report = dict(received=len(rows), pagination=paging, fields=sorted(set().union(*(r.keys() for r in rows))), resultCode=data.get('resultCode'))
        for name, obj in [('response.json',data),('report.json',report)]:
            (out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Received policies:',len(rows))
    except Exception as e:
        sys.exit('API test failed: '+type(e).__name__ + (f' HTTP {e.code}' if hasattr(e,'code') else ''))
if __name__=='__main__': main()
