"""Validate candidate integrity, not classification accuracy."""
import json
import sys
from collections import Counter
from pathlib import Path

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def index(doc):
    rows = doc["data"]
    result = {r["id"]: r for r in rows}
    require(len(result) == len(rows), "Duplicate IDs")
    return result

def check(hybrid, source, rules, semantic):
    h, s, r, a = map(index, (hybrid, source, rules, semantic))
    require(h.keys() == s.keys() == r.keys(), "Record loss or unexpected IDs")
    require(a.keys() <= h.keys(), "Unexpected semantic IDs")
    require(hybrid["totalCount"] == len(h), "Total mismatch")
    require(hybrid["semanticAnalyzedCount"] == len(a), "Semantic count mismatch")
    require(hybrid["statusCounts"] == dict(Counter(x["status"] for x in h.values())), "Status counts mismatch")
    for key, row in h.items():
        require(row["semanticAnalyzed"] == (key in a), f"Semantic flag: {key}")
        require(row["supportCandidates"] == r[key]["supportCandidates"], f"Support loss: {key}")
        require(row["targetCandidates"] == r[key]["targetCandidates"], f"Target loss: {key}")
        expected = set(s[key]["purposeCandidates"]) | set(r[key]["purposeCandidates"]) | {x["tag"] for x in a.get(key, {}).get("purposeCandidates", [])}
        tags = [x["tag"] for x in row["purposeCandidates"]]
        require(len(tags) == len(set(tags)) and set(tags) == expected, f"Candidate mismatch: {key}")
        require(row["status"] in {"priority_candidate", "evidence_candidate", "review", "unknown"}, f"Invalid status: {key}")
    print(f"Integrity checks passed: {len(h)} records; {len(a)} semantic samples")

if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("Usage: check-hybrid.py HYBRID SOURCE RULES SEMANTIC")
    check(*(load(p) for p in sys.argv[1:]))
