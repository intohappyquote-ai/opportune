import json, re, os
from pathlib import Path
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

MOHW='https://www.mohw.go.kr/menu.es?mid=a10708010900'
INDEX='https://www.index.go.kr/unity/potal/eNara/sub/showStblGams3.do?freq=Y&idx_cd=2762&period=N&stts_cd=276201'
PATH=Path('median-income.json')
def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'OPPORTUNE data updater/1.0'}),timeout=60) as r:
        return BeautifulSoup(r.read(),'html.parser')
def rows(table):
    return [[re.sub(r'\s+','',c.get_text(strip=True)) for c in tr.find_all(['td','th'],recursive=False)] for tr in table.find_all('tr')]
def amount(s):
    if not re.fullmatch(r'[\d,]+',s): raise ValueError('Invalid amount')
    return int(s.replace(',',''))
def ministry(doc):
    candidates=[]
    for t in doc.find_all('table'):
        rr=rows(t)
        if not any(r[1:]==[f'{i}인' for i in range(1,8)] for r in rr): continue
        d={}
        for r in rr:
            if len(r)==8 and re.fullmatch(r'20\d{2}년',r[0]):
                y=r[0][:4]
                if y in d: raise ValueError('Duplicate year')
                d[y]=[amount(v) for v in r[1:]]
        if d: candidates.append(d)
    if len(candidates)!=1: raise ValueError('Ministry table not uniquely identified')
    return candidates[0]
def statistics(doc):
    candidates=[]
    for t in doc.find_all('table'):
        rr=rows(t)
        for h in rr:
            if len(h)<2 or not all(re.fullmatch(r'20\d{2}',v) for v in h[1:]): continue
            ys=h[1:]; groups={}
            if len(set(ys))!=len(ys): raise ValueError('Duplicate years')
            for r in rr:
                if len(r)==len(h) and re.fullmatch(r'[1-6]인가구',r[0]):
                    n=int(r[0][0]);
                    if n in groups: raise ValueError('Duplicate household')
                    groups[n]=[amount(v) for v in r[1:]]
            if len(groups)==6: candidates.append({y:[groups[n][i] for n in range(1,7)] for i,y in enumerate(ys)})
    if len(candidates)!=1: raise ValueError('Statistics table not uniquely identified')
    return candidates[0]
def merge(old,a,b,year):
    existing=old['years']; result=dict(existing)
    for y,v in existing.items():
        if a.get(y)!=v or b.get(y)!=v[:6]: raise ValueError(f'Existing year {y} differs or missing; manual review required')
    for y in sorted(a):
        if int(y)<=max(map(int,existing)): continue
        v=a[y]
        if int(y)>year+1 or int(y)!=max(map(int,result))+1 or len(v)!=7 or any(x<=0 for x in v) or any(x>=z for x,z in zip(v,v[1:])) or b.get(y)!=v[:6]: raise ValueError(f'Validation failed: {y}')
        result[y]=v
    if str(year) not in result: raise ValueError('Current year missing')
    return result

def main():
    old=json.loads(PATH.read_text()); now=datetime.now(timezone(timedelta(hours=9)))
    a= ministry(fetch(MOHW)); b=statistics(fetch(INDEX)); new=merge(old,a,b,now.year)
    if new==old['years']:
        print('No changes: existing years verified'); return
    old['years']=new; old['verifiedAt']=now.date().isoformat()
    tmp=PATH.with_suffix('.json.tmp'); tmp.write_text(json.dumps(old,ensure_ascii=False,indent=2)+'\n'); os.replace(tmp,PATH)
    print('Updated:', ', '.join(new))
if __name__=='__main__': main()
