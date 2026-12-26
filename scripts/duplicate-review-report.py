"""Internal review queue; never approves, merges or publishes records."""
import argparse, csv, json, sys
from pathlib import Path

def review_rows(report):
    for c in report['candidates']:
        yield [*c['ids'], *c['titles'], *c['providers'],
               '; '.join(c['evidence']), '; '.join(c['conflicts']),
               'conflict' if c['conflicts'] else 'review_required']

def safe_cell(value):
    value=str(value)
    return "'"+value if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t','\r','\n')) else value

def main():
    p=argparse.ArgumentParser()
    p.add_argument('report')
    a=p.parse_args()
    report=json.loads(Path(a.report).read_text(encoding='utf-8'))
    w=csv.writer(sys.stdout)
    w.writerow(['id_a','id_b','title_a','title_b','provider_a','provider_b','evidence','conflicts','status'])
    for row in review_rows(report):
        w.writerow([safe_cell(v) for v in row])

if __name__=='__main__': main()
