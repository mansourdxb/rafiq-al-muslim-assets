#!/usr/bin/env python3
"""Check a built/published HadeethEnc package tree against its manifest. Exit 1 on any problem.

Usage: python3 -I tools/verify.py [path/to/hadeethenc/v1]     (default: out/hadeethenc/v1)
Checks: every file listed exists, size + SHA-256 match, JSON parses; index lists exactly the records of
the shards (no missing / duplicate / extra id), counts match, every record's categories exist in the index,
shard numbers in the index point at the shard holding the record, package sha256 = sha of its file shas,
non-Arabic records have an Arabic record, and no unlisted file is present.
"""
import hashlib, json, os, sys

root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out/hadeethenc/v1")
errors = []
m = json.load(open(os.path.join(root, "manifest.json"), encoding="utf-8"))
listed = {"manifest.json", "README.md"}
ar_ids = None
order = sorted(m["languages"], key=lambda k: k != m["arabic"])  # Arabic first
for code in order:
    L = m["languages"][code]
    shas = []
    def load(f):
        listed.add(f["path"])
        p = os.path.join(root, f["path"])
        if not os.path.exists(p):
            errors.append(f"{code}: missing {f['path']}"); return None
        b = open(p, "rb").read()
        if len(b) != f["bytes"]: errors.append(f"{code}: size {f['path']}")
        h = hashlib.sha256(b).hexdigest(); shas.append(h)
        if h != f["sha256"]: errors.append(f"{code}: sha256 {f['path']}")
        return json.loads(b)
    idx = load(L["index"])
    shards = [load(f) for f in L["files"]]
    if idx is None or any(s is None for s in shards): continue
    if hashlib.sha256("".join(shas).encode()).hexdigest() != L["sha256"]: errors.append(f"{code}: package sha256")
    ids = [it[0] for it in idx["items"]]
    if len(ids) != len(set(ids)): errors.append(f"{code}: duplicate ids in index")
    if len(ids) != L["count"]: errors.append(f"{code}: index count {len(ids)} != {L['count']}")
    in_shards = {}
    for n, (f, s) in enumerate(zip(L["files"], shards)):
        if len(s) != f["records"]: errors.append(f"{code}: {f['path']} has {len(s)} records, manifest {f['records']}")
        for hid in s:
            if hid in in_shards: errors.append(f"{code}: {hid} in two shards")
            in_shards[hid] = n
    if set(in_shards) != set(ids): errors.append(f"{code}: index ids != shard ids")
    cats = {c["id"] for c in idx["categories"]}
    for hid, title, grade, attribution, cs, shard in idx["items"]:
        rec = shards[shard].get(hid) if shard < len(shards) else None
        if rec is None: errors.append(f"{code}: {hid} not in shard {shard}"); continue
        if (rec["title"], rec["grade"], rec["attribution"], rec["categories"]) != (title, grade, attribution, cs):
            errors.append(f"{code}: {hid} index fields differ from record")
        if not all(c in cats for c in cs): errors.append(f"{code}: {hid} unknown category")
        if not rec.get("hadeeth", "").strip(): errors.append(f"{code}: {hid} empty text")
    if code == m["arabic"]: ar_ids = set(ids)
    elif ar_ids is not None and not set(ids) <= ar_ids: errors.append(f"{code}: ids without an Arabic record")
for dirpath, _, files in os.walk(root):
    for fn in files:
        rel = os.path.relpath(os.path.join(dirpath, fn), root)
        if rel not in listed and not rel.startswith(("tools/", "reports/")): errors.append(f"unlisted file {rel}")
print(f"{len(m['languages'])} languages checked, {len(errors)} problems")
for e in errors[:50]: print(" ", e)
sys.exit(1 if errors else 0)
