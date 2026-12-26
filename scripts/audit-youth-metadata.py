"""Aggregate-only internal Youth metadata readiness; never grants reuse."""
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
import argparse

def official(value):
    if not isinstance(value,str) or any(c.isspace() for c in value): return False
    try:
        u=urlsplit(value)
        return u.scheme=="https" and u.hostname in ("youthcenter.go.kr","www.youthcenter.go.kr") and not u.username and not u.password and u.port in (None,443)
    except ValueError: return False

def audit(doc):
    rows=doc["data"]
    if not isinstance(rows,list): raise ValueError("invalid rows")
    c=Counter(total=len(rows))
    seen=set()
    for row in rows:
        src=row["source"]
        ident=src["recordId"]
        if src["key"]!="youth" or not isinstance(ident,str) or not ident or row["id"]!="youth:"+ident or ident in seen:
            raise ValueError("invalid identity")
        seen.add(ident)
        c["official_source_link" if official(src.get("url")) else "source_link_review"]+=1
        c["dated" if row.get("application",{}).get("status")=="dated" else "date_review"]+=1
        title=row.get("title")
        c["title_present" if isinstance(title,str) and title.strip() and len(title)<=240 and "<" not in title and ">" not in title else "title_review"]+=1
    return {"scope":"internal aggregate only","publicationAuthorized":False,"counts":dict(c)}

if __name__=="__main__":
    try:
        p=argparse.ArgumentParser();p.add_argument("--input",required=True);a=p.parse_args()
        print(json.dumps(audit(json.loads(Path(a.input).read_text(encoding="utf8")))))
    except Exception:
        raise SystemExit("Youth audit failed; no raw data logged")
