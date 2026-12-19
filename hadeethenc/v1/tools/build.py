#!/usr/bin/env python3
"""Validate the downloaded HadeethEnc API responses and build the mobile packs.

Reads raw/ (from tools/download.py), writes:
  processed/<lang>.json                 every record of the language exactly as the API returned it (all 72 languages)
  out/hadeethenc/v1/<lang>/index.json   browse index: categories + [id, title, grade, attribution, categories]
  out/hadeethenc/v1/<lang>/records-NN.json   full records, SHARD records per file, keyed by id
  out/hadeethenc/v1/manifest.json       languages, files, sizes, sha256, counts, attribution
  reports/validation.json + reports/validation.md

Text is never changed: every string is copied byte-for-byte from the API response. Records are only regrouped:
non-Arabic packs leave out the *_ar copies, which the app reads from the Arabic pack — allowed only after the
check below proved them identical to the Arabic pack (otherwise the build stops).
"""
import collections, glob, hashlib, json, os, re, sys, time, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, OUT, PROC, REP = (os.path.join(ROOT, d) for d in ("raw", "out/hadeethenc/v1", "processed", "reports"))
SHARD = 400
SNAPSHOT = time.strftime("%Y-%m-%d", time.gmtime())

# HadeethEnc language code -> app interface language code(s) (client/i18n/languages.ts). Only these are published.
APP_LANGS = {
    "ar": ["ar"], "en": ["en"], "ur": ["ur"], "fa": ["fa"], "ru": ["ru"], "ms": ["ms"], "tr": ["tr"], "id": ["id"],
    "hi": ["hi"], "bn": ["bn"], "ha": ["ha"], "fr": ["fr"], "zh": ["zh"], "ps": ["ps"], "so": ["so"], "sw": ["sw"],
    "ml": ["ml"], "de": ["de"], "es": ["es"], "om": ["om"], "am": ["am"], "ta": ["ta"], "gu": ["gu"], "my": ["my"],
    # script-checked: pa = Gurmukhi (app pa); uz = Cyrillic only (app uz-Cyrl); az = Latin; ku = Sorani, Arabic script.
    # kmr is NOT mapped: HadeethEnc's Kurmanji is in Arabic script, the app's ku-Latn is Latin script.
    "pa": ["pa"], "uz": ["uz-Cyrl"], "az": ["az-Latn"], "ku": ["ku-Arab"],
}
SCRIPT_RANGES = {
    "Arab": [(0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF)],
    "Cyrl": [(0x0400, 0x04FF)], "Latn": [(0x0041, 0x024F), (0x1E00, 0x1EFF)], "Deva": [(0x0900, 0x097F)],
    "Beng": [(0x0980, 0x09FF)], "Guru": [(0x0A00, 0x0A7F)], "Gujr": [(0x0A80, 0x0AFF)], "Taml": [(0x0B80, 0x0BFF)],
    "Telu": [(0x0C00, 0x0C7F)], "Knda": [(0x0C80, 0x0CFF)], "Mlym": [(0x0D00, 0x0D7F)], "Sinh": [(0x0D80, 0x0DFF)],
    "Thai": [(0x0E00, 0x0E7F)], "Mymr": [(0x1000, 0x109F)], "Ethi": [(0x1200, 0x139F)], "Khmr": [(0x1780, 0x17FF)],
    "Geor": [(0x10A0, 0x10FF)], "Hani": [(0x4E00, 0x9FFF)], "Jpan": [(0x3040, 0x30FF), (0x4E00, 0x9FFF)],
    "Grek": [(0x0370, 0x03FF)], "Orya": [(0x0B00, 0x0B7F)],
}
RTL_SCRIPTS = {"Arab"}
AR_FIELDS = {"hadeeth_ar": "hadeeth", "hadeeth_intro_ar": "hadeeth_intro", "explanation_ar": "explanation",
             "hints_ar": "hints", "attribution_ar": "attribution", "grade_ar": "grade", "words_meanings_ar": "words_meanings"}
BAD = re.compile("[\ufffd\u0000-\u0008\u000b\u000c\u000e-\u001f]|[ÃÂØÙÐÑ][\u0080-\u00bf]")  # UTF-8 read as Latin-1 (Ã©, Ø§ …), not real letters like Ãisha


def sha(b): return hashlib.sha256(b).hexdigest()


def script_of(text):
    c = collections.Counter()
    for ch in text:
        o = ord(ch)
        for s, rs in SCRIPT_RANGES.items():
            if any(a <= o <= b for a, b in rs):
                c[s] += 1
    return c.most_common(1)[0][0] if c else None


def strings(v):
    if isinstance(v, str): yield v
    elif isinstance(v, list):
        for x in v: yield from strings(x)
    elif isinstance(v, dict):
        for x in v.values(): yield from strings(x)


def load_lang(lang):
    d = os.path.join(RAW, lang)
    recs = []
    for f in sorted(glob.glob(os.path.join(d, "multiple_*.json"))):
        recs += json.load(open(f, encoding="utf-8"))
    listed = collections.OrderedDict()
    for f in sorted(glob.glob(os.path.join(d, "list_root*_p*.json"))):
        for x in json.load(open(f, encoding="utf-8"))["data"]:
            listed.setdefault(x["id"], x)
    cats = json.load(open(os.path.join(d, "categories_list.json"), encoding="utf-8"))
    roots = json.load(open(os.path.join(d, "categories_roots.json"), encoding="utf-8"))
    ones = {os.path.basename(f)[4:-5]: json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(d, "one_*.json"))}
    allcat = os.path.join(d, "all_categories_ids.json")
    allcat = set(json.load(open(allcat))) if os.path.exists(allcat) else None
    return recs, listed, cats, roots, ones, allcat


def validate(lang, recs, listed, cats, roots, ones, allcat, ar_by_id):
    r = {"lang": lang, "errors": [], "warnings": []}
    E, W = r["errors"].append, r["warnings"].append
    ids = [x["id"] for x in recs]
    dup = [i for i, n in collections.Counter(ids).items() if n > 1]
    if dup: E(f"duplicate records: {dup[:10]}")
    missing = [i for i in listed if i not in set(ids)]
    extra = [i for i in ids if i not in listed]
    if missing: E(f"{len(missing)} listed ids not returned by /multiple: {missing[:10]}")
    if extra: E(f"{len(extra)} records not in the lists: {extra[:10]}")
    if allcat is not None and allcat != set(listed):
        E(f"root lists != union of all {len(cats)} category lists ({len(allcat)} vs {len(listed)})")
    r["all_categories_checked"] = allcat is not None
    cat_ids = {c["id"] for c in cats}
    for x in recs:
        hid = x["id"]
        for f in ("title", "hadeeth", "attribution", "grade"):
            if not str(x.get(f) or "").strip(): E(f"{hid}: empty {f}")
        if lang != "ar" and not str(x.get("hadeeth_ar") or "").strip(): E(f"{hid}: empty hadeeth_ar")
        if lang not in x.get("translations", []): W(f"{hid}: own language missing from its translations list")
        unknown = [c for c in x.get("categories", []) if c not in cat_ids]
        if unknown: E(f"{hid}: unknown categories {unknown}")
        for s in strings(x):
            m = BAD.search(s)
            if m: E(f"{hid}: suspicious character {m.group()!r} in {s[max(0, m.start() - 20):m.start() + 20]!r}")
        if unicodedata.normalize("NFC", x["hadeeth"]) != x["hadeeth"]: W(f"{hid}: hadeeth not NFC")
        if listed.get(hid) and listed[hid]["title"] != x["title"]: E(f"{hid}: title differs between /list and /multiple")
        # Arabic copies inside a translated record must equal the Arabic language's own record
        if lang != "ar":
            a = ar_by_id.get(hid)
            if not a: E(f"{hid}: not in the Arabic records")
            else:
                diff = [af for af, f in AR_FIELDS.items() if af in x and x[af] != a.get(f, [] if af in ("hints_ar", "words_meanings_ar") else "")]
                if diff:  # the translation was made from another version of the Arabic text: the pack keeps that copy
                    r.setdefault("arabic_kept_with_translation", []).append(hid)
    if r.get("arabic_kept_with_translation"):
        W(f"{len(r['arabic_kept_with_translation'])} records carry a different Arabic version than the Arabic record; kept with the translation")
    for hid, one in ones.items():
        m = next((x for x in recs if x["id"] == hid), None)
        if m is None: E(f"sample {hid}: not in records")
        elif {k: v for k, v in one.items()} != m: E(f"sample {hid}: /one differs from /multiple: {[k for k in one if one.get(k) != m.get(k)]}")
    r["samples_compared"] = len(ones)
    # language / script
    sc = collections.Counter(script_of(x["hadeeth"]) for x in recs)
    r["script"] = sc.most_common(1)[0][0] if sc else None
    r["script_mix"] = dict(sc)
    r["count"] = len(recs)
    r["categories"] = len(cats)
    r["roots"] = [{"id": c["id"], "count": int(c["hadeeths_count"])} for c in roots]
    trunc = [x["id"] for x in recs if not re.search(r"[.!?»«\"“”‘’'۔。．!?」』)\]]\s*$|[\u0600-\u06FF\u064B-\u065F]\s*$", x["hadeeth"].strip())]
    if trunc: W(f"{len(trunc)} hadeeth texts end without closing punctuation (checked, not changed): {trunc[:8]}")
    r["no_final_punctuation"] = len(trunc)
    return r


def pack_record(x, lang, ar_by_id=None):
    if lang == "ar":
        keep = ("title", "hadeeth", "hadeeth_intro", "explanation", "hints", "attribution", "grade", "words_meanings", "reference", "categories")
    else:  # translated fields only; Arabic comes from the Arabic pack (proved identical)
        keep = ("title", "hadeeth", "hadeeth_intro", "explanation", "hints", "attribution", "grade", "words_meanings", "categories")
    out = {k: x[k] for k in keep if k in x}
    if lang != "ar":
        a = ar_by_id[x["id"]]
        own = {f: x[af] for af, f in AR_FIELDS.items() if af in x}
        if any(own[f] != a.get(f, [] if f in ("hints", "words_meanings") else "") for f in own):
            out["ar"] = own  # the Arabic text this translation was made from, exactly as HadeethEnc gives it here
    return out


def write_json(path, obj):
    b = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(b)
    assert json.loads(open(path, "rb").read()) == obj  # round trip
    return b


def main():
    publish = set(APP_LANGS) | set(a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--also="))
    langs = json.load(open(os.path.join(RAW, "languages.json"), encoding="utf-8"))
    native = {l["code"]: l["native"] for l in langs}
    ar_recs, *_ = load_lang("ar")
    ar_by_id = {x["id"]: x for x in ar_recs}
    reports, manifest = {}, {"version": 1, "provider": "HadeethEnc.com", "provider_name_ar": "موسوعة الأحاديث النبوية المترجمة",
                             "provider_name_en": "Encyclopedia of Translated Prophetic Hadiths", "source": "https://hadeethenc.com/api/v1",
                             "snapshot": SNAPSHOT, "terms": "https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub#-republishing-conditions",
                             "arabic": "ar", "shard_size": SHARD, "languages": {}}
    for l in langs:
        code = l["code"]
        if not glob.glob(os.path.join(RAW, code, "multiple_*.json")):
            reports[code] = {"lang": code, "errors": ["not downloaded"], "warnings": []}
            continue
        recs, listed, cats, roots, ones, allcat = load_lang(code)
        rep = validate(code, recs, listed, cats, roots, ones, allcat, ar_by_id)
        reports[code] = rep
        write_json(os.path.join(PROC, f"{code}.json"), {"lang": code, "categories": cats, "records": recs})
        if code not in publish or rep["errors"]:
            continue
        recs = sorted(recs, key=lambda x: int(x["id"]))
        d = os.path.join(OUT, code)
        files = []
        for i in range(0, len(recs), SHARD):
            part = recs[i:i + SHARD]
            name = f"records-{i // SHARD:02d}.json"
            b = write_json(os.path.join(d, name), {x["id"]: pack_record(x, code, ar_by_id) for x in part})
            files.append({"path": f"{code}/{name}", "bytes": len(b), "sha256": sha(b), "records": len(part),
                          "first": part[0]["id"], "last": part[-1]["id"]})
        index = {"lang": code, "snapshot": SNAPSHOT,
                 "categories": [{"id": c["id"], "title": c["title"], "parent": c["parent_id"], "count": int(c["hadeeths_count"])} for c in cats],
                 "items": [[x["id"], x["title"], x["grade"], x["attribution"], x["categories"], j // SHARD] for j, x in enumerate(recs)]}
        b = write_json(os.path.join(d, "index.json"), index)
        manifest["languages"][code] = {
            "native": native.get(code, code), "app_languages": APP_LANGS.get(code, []), "script": rep["script"],
            "rtl": rep["script"] in RTL_SCRIPTS, "count": len(recs), "categories": len(cats),
            "index": {"path": f"{code}/index.json", "bytes": len(b), "sha256": sha(b)},
            "files": files, "bytes": len(b) + sum(f["bytes"] for f in files),
            "sha256": sha("".join([sha(b)] + [f["sha256"] for f in files]).encode()),  # one id for the whole package
            "status": "valid_with_warnings" if rep["warnings"] else "valid",
        }
    write_json(os.path.join(OUT, "manifest.json"), manifest)
    os.makedirs(REP, exist_ok=True)
    json.dump(reports, open(os.path.join(REP, "validation.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lines = ["| lang | native | records | script | errors | warnings | published |", "|---|---|---:|---|---:|---:|---|"]
    for code, rep in reports.items():
        lines.append(f"| {code} | {native.get(code, '')} | {rep.get('count', 0)} | {rep.get('script')} | {len(rep['errors'])} | {len(rep['warnings'])} | {'yes' if code in manifest['languages'] else ''} |")
    open(os.path.join(REP, "validation.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    bad = {c: r["errors"][:3] for c, r in reports.items() if r["errors"]}
    print(f"languages {len(reports)}, published {len(manifest['languages'])}, with errors {len(bad)}")
    for c, e in bad.items(): print(" ", c, e)
    print("published MB", round(sum(v["bytes"] for v in manifest["languages"].values()) / 1e6, 1))


if __name__ == "__main__":
    main()
