#!/usr/bin/env python3
"""Download HadeethEnc (hadeethenc.com) content from its official API v1, keeping every response as received.

There are no official bulk data files (only PDFs in 7 languages), so the API is the source:
  /languages, /categories/list, /categories/roots, /hadeeths/list, /hadeeths/multiple, /hadeeths/one.

raw/<lang>/categories_list.json, categories_roots.json, list_root<id>_p<n>.json, multiple_<n>.json
raw/<lang>/all_categories_ids.json   (ar + en only: ids from every category, to prove the root lists are complete)
raw/<lang>/one_<id>.json             (samples, compared with /multiple)
reports/download_log.json            (url, time, bytes, sha256 of every file)

Usage: python3 -I tools/download.py [--langs=ar,en] [--workers=6]
"""
import hashlib, json, os, random, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
API = "https://hadeethenc.com/api/v1"
UA = "RafiqAlMuslim-dataset-builder"
LOG = []


def get(url, tries=6):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 403, 404):
                raise
        except Exception as e:  # network
            last = e
        time.sleep(1.5 * (i + 1))
    raise last


def save(path, url):
    full = os.path.join(RAW, path)
    if os.path.exists(full) and os.path.getsize(full) > 0:
        b = open(full, "rb").read()
    else:
        b = get(url)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        tmp = full + ".part"
        open(tmp, "wb").write(b)
        os.replace(tmp, full)
    LOG.append({"path": path, "url": url, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(),
                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    return json.loads(b) if b.strip() else None


def list_ids(lang, cat, tag):
    ids, page = [], 1
    while True:
        d = save(f"{lang}/list_{tag}{cat}_p{page}.json", f"{API}/hadeeths/list/?language={lang}&category_id={cat}&page={page}&per_page=500")
        if not d or not d.get("data"):
            break
        ids += [x["id"] for x in d["data"]]
        if page >= int(d["meta"]["last_page"]):
            break
        page += 1
    return ids


def do_lang(lang, full_check):
    cats = save(f"{lang}/categories_list.json", f"{API}/categories/list/?language={lang}")
    roots = save(f"{lang}/categories_roots.json", f"{API}/categories/roots/?language={lang}")
    ids = []
    for r in roots:
        ids += list_ids(lang, r["id"], "root")
    uniq = sorted(set(ids), key=int)
    if full_check:  # every category, to prove the root lists cover everything
        allids = set()
        for c in cats:
            allids |= set(list_ids(lang, c["id"], "cat"))
        json.dump(sorted(allids, key=int), open(os.path.join(RAW, lang, "all_categories_ids.json"), "w"))
    for i in range(0, len(uniq), 100):
        chunk = uniq[i:i + 100]
        save(f"{lang}/multiple_{i // 100:03d}.json", f"{API}/hadeeths/multiple/?language={lang}&ids={','.join(chunk)}")
    rnd = random.Random(f"{lang}-samples")
    for hid in rnd.sample(uniq, min(8, len(uniq))):
        save(f"{lang}/one_{hid}.json", f"{API}/hadeeths/one/?language={lang}&id={hid}")
    return lang, len(uniq)


def main():
    args = dict(a.lstrip("-").split("=", 1) for a in sys.argv[1:] if "=" in a)
    langs_all = save("languages.json", f"{API}/languages")
    langs = args.get("langs", ",".join(l["code"] for l in langs_all)).split(",")
    workers = int(args.get("workers", "6"))
    t0 = time.time()
    with ThreadPoolExecutor(workers) as ex:
        for lang, n in ex.map(lambda l: do_lang(l, l in ("ar", "en")), langs):
            print(f"{lang:5} {n:5} hadiths  ({time.time() - t0:.0f}s)", flush=True)
    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    json.dump(LOG, open(os.path.join(ROOT, "reports", f"download_log_{int(t0)}.json"), "w"), indent=0)


if __name__ == "__main__":
    main()
