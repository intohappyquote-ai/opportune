import json, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def run(*args):
    return subprocess.check_output([sys.executable,*args],cwd=ROOT,text=True)
with tempfile.TemporaryDirectory() as tmp:
    raw=Path(tmp)/'raw.json'; normalized=Path(tmp)/'normalized.json'
    rows=[{'plcyNo':'fixture-1','plcyNm':'청년 주거 지원','lclsfNm':'주거','aplyYmd':'20261201 ~ 20261231','refUrlAddr1':'https://www.youthcenter.go.kr/example','plcyExplnCn':'synthetic internal text'},
          {'plcyNo':'fixture-2','plcyNm':'청년 교육 지원','lclsfNm':'교육','aplyYmd':'미정','refUrlAddr1':'https://example.invalid/'}]
    raw.write_text(json.dumps({'metadata':{'collectedAt':'2026-12-26T00:00:00+09:00','total':2},'data':rows}),encoding='utf8')
    run('scripts/normalize-youth.py','--input',str(raw),'--output',str(normalized))
    doc=json.loads(normalized.read_text(encoding='utf8'))
    assert doc['metadata']['count']==2
    assert all(r['source']['reuseStatus']=='unverified' for r in doc['data'])
    report=json.loads(run('scripts/audit-youth-metadata.py','--input',str(normalized)))
    assert report['publicationAuthorized'] is False
    assert report['counts']=={'total':2,'official_source_link':1,'dated':1,'title_present':2,'source_link_review':1,'date_review':1}
    assert 'synthetic internal text' not in json.dumps(report)
    print('PASS: real Youth normalizer to aggregate audit; publication remains blocked')
