"""Build a compact search index; publication is opt-in and license-gated."""
import argparse
import json
import os
import tempfile
from pathlib import Path

def build(dataset, hybrid, publish=False):
    rows = dataset["data"]
    tags = {r["id"]: r for r in hybrid["data"]}
    ids = {r["id"] for r in rows}
    if len(ids) != len(rows) or len(tags) != len(hybrid["data"]) or ids != tags.keys():
        raise ValueError("Dataset/classification identity mismatch")
    output = []
    excluded = 0
    for r in rows:
        if publish and r["source"]["reuseStatus"] != "verified":
            excluded += 1
            continue
        t = tags[r["id"]]
        output.append({
            "id": r["id"], "title": r["title"], "summary": r.get("summary"),
            "provider": r["provider"], "source": r["source"],
            "categories": r.get("categories", []),
            "purposeCandidates": t["purposeCandidates"],
            "supportCandidates": t["supportCandidates"],
            "targetCandidates": t["targetCandidates"],
            "eligibility": r["eligibility"],
            "application": r["application"], "dates": r["dates"],
            "searchTerms": r.get("searchTerms", [])
        })
    return {"schemaVersion": 1, "taxonomyVersion": 2,
            "mode": "publication" if publish else "internal",
            "totalCount": len(output), "excludedCount": excluded, "data": output}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="normalized/merged.json")
    p.add_argument("--hybrid", default="experiment/hybrid.json")
    p.add_argument("--output", default="experiment/search-index.json")
    p.add_argument("--publish", action="store_true")
    a = p.parse_args()
    result = build(*(json.loads(Path(x).read_text(encoding="utf-8")) for x in (a.input, a.hybrid)), publish=a.publish)
    dest = Path(a.output)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=dest.parent, delete=False) as f:
        tmp = f.name
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, dest)
    print("Search index:", result["totalCount"], "excluded:", result["excludedCount"])

if __name__ == "__main__":
    main()
