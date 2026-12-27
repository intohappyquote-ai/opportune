"""Audit committed Gov24 data in disposable CI. No APIs or deployment."""
import hashlib
import json
import re
import sys
from pathlib import Path


def need(ok, label):
    if not ok:
        raise ValueError(label)


def read(path):
    def no_duplicates(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON object key")
            result[key] = value
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=no_duplicates)


def validate(root):
    full, compact = read(root / "opportunities.json"), read(root / "lite/index.json")
    conditions, packed = read(root / "conditions.json"), read(root / "lite/conditions-lite.json")
    rows = {r["서비스ID"]: r for r in full["data"]}
    core = {r["서비스ID"]: r for r in compact["data"]}
    need(len(rows) > 0 and len(rows) == len(full["data"]) == full["totalCount"], "full index count")
    need(len(core) == len(compact["data"]) == compact["totalCount"], "compact index count")
    need(set(rows) == set(core) == set(conditions["data"]) == set(packed["data"]), "snapshot ID mismatch")
    need(compact["schemaVersion"] == packed["schemaVersion"] == 1, "unexpected schema")
    need(full["updatedAt"] == compact["updatedAt"], "opportunities timestamp mismatch")
    need(conditions["updatedAt"] == packed["updatedAt"], "conditions timestamp mismatch")
    need(conditions["totalCount"] == packed["totalCount"] == len(rows), "condition count mismatch")
    for sid, row in core.items():
        need(isinstance(sid, str) and bool(sid), "invalid service ID")
        need(row.get("서비스명") == rows[sid].get("서비스명"), "title mismatch")
    seen = set()
    for bucket, rel in compact["detailShards"].items():
        need(bool(re.fullmatch(r"[0-9a-f]{2}", bucket)), "invalid bucket")
        need(bool(re.fullmatch(r"details/" + bucket + r"-[0-9a-f]{24}\.json", rel)), "invalid shard path")
        p = root / "lite" / rel
        need(p.is_file() and not p.is_symlink(), "missing or symlink shard")
        need(hashlib.sha256(p.read_bytes()).hexdigest()[:24] == p.stem.split("-")[1], "shard checksum")
        detail = read(p)
        for sid, value in detail.items():
            need(sid in core and sid not in seen, "unknown or duplicate detail ID")
            need(hashlib.sha256(sid.encode()).hexdigest()[:2] == bucket, "wrong detail bucket")
            need(not (set(core[sid]) & set(value)), "overlapping core and detail keys")
            need({**core[sid], **value} == rows[sid], "detail round-trip mismatch")
            seen.add(sid)
    need(seen == set(rows), "incomplete shard coverage")
    codes = packed["codes"]
    need(len(codes) == len(set(codes)), "duplicate condition codes")
    for sid, values in packed["data"].items():
        need(isinstance(values, list) and len(values) == len(codes), "condition row length")
        need({**dict(zip(codes, values)), "서비스ID": sid, "서비스명": rows[sid]["서비스명"]} == conditions["data"][sid], "condition round-trip mismatch")
    print(f"PASS: {len(rows)} opportunities, {len(seen)} detailed records, {len(packed['data'])} conditions, {len(compact['detailShards'])} verified shards")
    return rows, conditions["data"]


if __name__ == "__main__":
    before, before_conditions = validate(Path(sys.argv[1]))
    after, after_conditions = validate(Path(sys.argv[2]))
    common = set(before) & set(after)
    print(f"Snapshot delta: added={len(set(after)-set(before))} removed={len(set(before)-set(after))} common_offers_changed={sum(before[k]!=after[k] for k in common)} common_conditions_changed={sum(before_conditions[k]!=after_conditions[k] for k in common)}")
