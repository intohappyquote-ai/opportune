"""Aggregate field audit of K-Startup records; never emit individual records."""
import importlib.util
import json
from pathlib import Path
from collections import Counter

spec=importlib.util.spec_from_file_location('policy',Path(__file__).with_name('publication-policy.py'))
policy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

def audit(doc):
    rows=doc['data']
    counts=Counter()
    for row in rows:
        counts['total']+=1
        projected=policy.project_kstartup(row)
        if projected is None:
            counts['excluded_by_projection']+=1
            if not policy.official_link(row['source'].get('url')):
                counts['missing_or_nonofficial_link']+=1
            if not policy.short_text(row.get('title')):
                counts['title_review_needed']+=1
            continue
        counts['candidate_metadata']+=1
        if projected['application']['status']=='dated':
            counts['valid_date_range']+=1
        else:
            counts['unknown_date_range']+=1
        if projected['provider']['name']=='기관 확인 필요':
            counts['provider_review_needed']+=1
    return {'scope':'internal field review only; no publication authorization',
            'counts':dict(counts)}

if __name__=='__main__':
    try:
        data=json.loads(Path('normalized/kstartup.json').read_text(encoding='utf8'))
        report=audit(data)
        print(json.dumps(report,ensure_ascii=False))
        Path('kstartup-audit-summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    except Exception:
        raise SystemExit('Field audit failed; no raw data logged')
