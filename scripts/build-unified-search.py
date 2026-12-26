"""Build a compact search index; publication is opt-in and license-gated."""
import argparse
import importlib.util
import json
import os
import tempfile
from pathlib import Path

_spec = importlib.util.spec_from_file_location("publication_policy", Path(__file__).with_name("publication-policy.py"))
_policy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_policy)

def build(dataset, hybrid, publish=False, registry=None):
    if publish and not isinstance(registry, dict):
        raise ValueError("Publication requires a source reuse registry")
    rows = dataset["data"]
    tags = {r["id"]: r for r in hybrid["data"]}
    ids = {r["id"] for r in rows}
    if len(ids) != len(rows) or len(tags) != len(hybrid["data"]) or ids != tags.keys():
        raise ValueError("Dataset/classification identity mismatch")
    output = []
    excluded = 0
    for r in rows:
        if publish:
            projected = _policy.public_record(r, registry)
            if projected is None:
                excluded += 1
            else:
                output.append(projected)
            continue
        t = tags[r["id"]]
        output.append({
            "id": r["id"], "title": r["title"], "type": r.get("type", "unknown"), "summary": r.get("summary"),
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
    p.add_argument("--registry", default="schemas/source-reuse-registry.json")
    a = p.parse_args()
    dest = Path(a.output).resolve()
    # Never place internal raw content into a publication directory.
    if not a.publish and "publication" in dest.parts:
        raise SystemExit("Internal search index cannot enter publication directory")
    tmp = None
    try:
        registry = json.loads(Path(a.registry).read_text(encoding="utf-8")) if a.publish else None
        result = build(*(json.loads(Path(x).read_text(encoding="utf-8")) for x in (a.input, a.hybrid)), publish=a.publish, registry=registry)
        if a.publish:
            # In-memory metadata projection is not authorization to write a public feed.
            # Reject the entire output on an unapproved included source; preserve prior output.
            sources = {r["source"]["key"] for r in result["data"]}
            if not sources or any(registry["sources"].get(key, {}).get("deploymentStatus") != "approved" for key in sources):
                raise ValueError("Publication deployment not approved or no eligible records")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=dest.parent, delete=False) as f:
            tmp = f.name
            json.dump(result, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        os.replace(tmp, dest)
        print("Search index:", result["totalCount"], "excluded:", result["excludedCount"])
    except Exception:
        raise SystemExit("Search index build blocked or failed; no raw data logged")
    finally:
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)

if __name__ == "__main__":
    main()
