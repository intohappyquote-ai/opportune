"""Build reversible compact datasets; run from repository root."""
import json, hashlib, argparse, pathlib, os
p=argparse.ArgumentParser();p.add_argument('--opportunities',default='opportunities.json');p.add_argument('--conditions',default='conditions.json');p.add_argument('--output',default='lite');a=p.parse_args()
def read(path): return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
def encode(obj): return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def require(ok,msg):
    if not ok: raise ValueError(msg)
o,c=read(a.opportunities),read(a.conditions); rows=o['data']; cond=c['data']; ids=[r['서비스ID'] for r in rows]
require(len(ids)==len(set(ids))==o['totalCount'],'Invalid opportunity count or duplicate ID')
require(len(cond)==c['totalCount'] and set(ids)==set(cond),'Condition IDs differ from opportunity IDs')
keys=['서비스ID','서비스명','서비스목적요약','서비스분야','소관기관명','사용자구분','지원대상','신청기한','신청기한유형','수정일시','등록일시','조회수','상세조회URL','소관기관유형','소관기관코드']
# Preserve every original field in either index or detail shards.
index=[]; shards={}; packed={}; codes=sorted(set().union(*(set(r) for r in cond.values()))-{'서비스ID','서비스명'})
for r in rows:
    sid=r['서비스ID']; bucket=hashlib.sha256(sid.encode()).hexdigest()[:2]; core={k:r[k] for k in keys if k in r}; detail={k:v for k,v in r.items() if k not in core}; index.append(core); shards.setdefault(bucket,{})[sid]=detail
    require({**core,**detail}==r,'Opportunity round-trip failed')
    t=cond[sid]; require(t.get('서비스ID')==sid,'Condition ID mismatch'); require(set(t)==set(codes)|{'서비스ID','서비스명'},'Condition schema changed'); require(t['서비스명']==r['서비스명'],'Condition name mismatch')
    values=[t[k] for k in codes]; packed[sid]=values; require(dict(zip(codes,values))|{'서비스ID':sid,'서비스명':r['서비스명']}==t,'Condition round-trip failed')
# Content-addressed shards prevent old index/new detail mismatches.
out=pathlib.Path(a.output); files={}; mapping={}
for bucket,records in shards.items():
    blob=encode(records); name='details/'+bucket+'-'+hashlib.sha256(blob).hexdigest()[:24]+'.json'; files[name]=blob; mapping[bucket]=name
files['index.json']=encode({**{k:v for k,v in o.items() if k!='data'},'schemaVersion':1,'detailShards':mapping,'data':index})
files['conditions-lite.json']=encode({**{k:v for k,v in c.items() if k!='data'},'schemaVersion':1,'codes':codes,'data':packed})
for name,blob in files.items():
    path=out/name; path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp'); tmp.write_bytes(blob); os.replace(tmp,path)
print('Validated records:',len(ids)); print('Index bytes:',len(files['index.json'])); print('Conditions bytes:',len(files['conditions-lite.json'])); print('Detail shards:',len(shards)); print('Detail bytes:',sum(len(v) for k,v in files.items() if k.startswith('details/'))); print('Original bytes:',pathlib.Path(a.opportunities).stat().st_size+pathlib.Path(a.conditions).stat().st_size)
