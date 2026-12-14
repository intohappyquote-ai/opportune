"""Offline integration; no publishing or cross-source deduplication."""
import argparse,json,os,tempfile
from pathlib import Path
from collections import Counter
from jsonschema import Draft202012Validator,FormatChecker

def read(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def merge(inputs,schema):
    Draft202012Validator.check_schema(schema)
    validator=Draft202012Validator(schema,format_checker=FormatChecker())
    rows=[]; seen=set(); sources={}
    for key,doc in inputs.items():
        data=doc['data']; count=doc.get('totalCount',doc.get('metadata',{}).get('count'))
        if type(count) is not int or count!=len(data) or not data: raise ValueError(f'{key}: count mismatch or empty input')
        for r in data:
            validator.validate(r)
            if r['source']['key']!=key or r['id']!=key+':'+r['source']['recordId']: raise ValueError(f'{key}: source identity mismatch')
            if r['id'] in seen: raise ValueError(f'{key}: duplicate ID')
            seen.add(r['id']); rows.append(r)
        sources[key]={'count':count,'metadata':{k:v for k,v in doc.items() if k!='data'}}
    return {'schemaVersion':1,'totalCount':len(rows),'sources':sources,'typeCounts':dict(Counter(r['type'] for r in rows)),'data':rows}
def main():
    p=argparse.ArgumentParser()
    for key in ('gov24','kstartup','youth'): p.add_argument('--'+key,default=f'normalized/{key}.json')
    p.add_argument('--schema',default='schemas/opportunity-schema.json');p.add_argument('--output',default='integration-preview/merged.json');a=p.parse_args()
    result=merge({k:read(getattr(a,k)) for k in ('gov24','kstartup','youth')},read(a.schema))
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=out.parent,delete=False) as f:
        tmp=f.name
        try: json.dump(result,f,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        except BaseException: os.unlink(tmp);raise
    os.replace(tmp,out)
    print('Validated:',result['totalCount']);print({k:v['count'] for k,v in result['sources'].items()})
if __name__=='__main__': main()
