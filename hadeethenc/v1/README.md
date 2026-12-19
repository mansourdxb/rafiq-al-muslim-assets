# HadeethEnc — Encyclopedia of Translated Prophetic Hadiths (mobile packages)

Source: **HadeethEnc.com** (موسوعة الأحاديث النبوية المترجمة), official API v1 `https://hadeethenc.com/api/v1`.
Snapshot: **2026-12-18** (UTC). Built for the Rafiq Al Muslim mobile app.

## Terms (from the provider)
HadeethEnc content may be stored offline and used in apps provided the original text is **not changed**
(no additions, deletions or edits), the source **HadeethEnc.com** is named clearly, the copy is **updated**
when the source changes, and corrections are sent to the provider instead of changing the text.
See: https://github.com/IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub#-republishing-conditions

Every string in these files is copied byte-for-byte from the API responses. Records are only regrouped:
- translated packages leave out the Arabic copies that are identical to the Arabic package;
- where a translation was made from a different version of the Arabic text, that Arabic copy is kept in the
  record's `ar` field, exactly as the API returned it for that language.

## Layout
```
manifest.json                 languages, files, bytes, sha256, counts, snapshot, attribution
<lang>/index.json             {lang, snapshot, categories:[{id,title,parent,count}], items:[[id,title,grade,attribution,[category ids],shard]]}
<lang>/records-NN.json        {"<id>": record}, 400 records per file, ids ascending
tools/                        download.py (API → raw), build.py (validate + build), verify.py (check this tree)
reports/                      validation.md / validation.json (all 72 HadeethEnc languages)
```
Arabic record: `title, hadeeth, hadeeth_intro?, explanation, hints[], attribution, grade, words_meanings[{word,meaning}], reference, categories[]`.
Translated record: same fields in that language (no `reference`), plus `ar` when its Arabic differs (see above).
A package's `sha256` = SHA-256 of its files' SHA-256 values (index first, then shards) — one id per package version.

The app downloads a language package plus the Arabic package; each file is SHA-256 checked before use.

## Languages published (28: those matching the app's 32 interface languages)
| HadeethEnc | name | app language | script | hadiths | categories | files | MB |
|---|---|---|---|---:|---:|---:|---:|
| `ar` | العربية | ar | Arab (RTL) | 3574 | 493 | 10 | 14.5 |
| `en` | English | en | Latn | 2328 | 452 | 7 | 5.6 |
| `ur` | اردو | ur | Arab (RTL) | 2220 | 445 | 7 | 8.2 |
| `es` | Español | es | Latn | 1966 | 407 | 6 | 5.5 |
| `id` | Indonesia | id | Latn | 2260 | 447 | 7 | 5.6 |
| `bn` | বাংলা | bn | Beng | 1925 | 414 | 6 | 10.8 |
| `fr` | Français | fr | Latn | 1790 | 418 | 6 | 4.6 |
| `tr` | Türkçe | tr | Latn | 2150 | 433 | 7 | 5.6 |
| `ru` | Русский | ru | Cyrl | 2249 | 446 | 7 | 9.7 |
| `hi` | हिन्दी | hi | Deva | 2314 | 449 | 7 | 10.3 |
| `zh` | 中文 | zh | Hani | 2256 | 444 | 7 | 3.4 |
| `fa` | فارسی | fa | Arab (RTL) | 2275 | 447 | 7 | 8.6 |
| `ku` | Kurdî | ku-Arab | Arab (RTL) | 1938 | 426 | 6 | 7.3 |
| `ha` | Hausa | ha | Latn | 1753 | 414 | 6 | 3.4 |
| `ml` | മലയാളം | ml | Mlym | 920 | 335 | 4 | 6.5 |
| `sw` | Kiswahili | sw | Latn | 919 | 338 | 4 | 2.3 |
| `ta` | தமிழ் | ta | Taml | 737 | 296 | 3 | 5.4 |
| `my` | မြန်မာ | my | Mymr | 770 | 312 | 3 | 7.1 |
| `de` | Deutsch | de | Latn | 622 | 277 | 3 | 1.8 |
| `ps` | پښتو | ps | Arab (RTL) | 795 | 313 | 3 | 3.0 |
| `am` | አማርኛ | am | Ethi | 779 | 310 | 3 | 3.2 |
| `gu` | ગુજરાતી | gu | Gujr | 842 | 328 | 4 | 5.1 |
| `so` | Soomaali | so | Latn | 365 | 224 | 2 | 0.8 |
| `om` | Oromoo | om | Latn | 567 | 263 | 3 | 1.5 |
| `az` | Azərbaycan | az-Latn | Latn | 475 | 244 | 3 | 1.3 |
| `uz` | O‘zbek | uz-Cyrl | Cyrl | 420 | 230 | 3 | 1.6 |
| `pa` | ਪੰਜਾਬੀ | pa | Guru | 841 | 328 | 4 | 4.8 |
| `ms` | Bahasa Melayu | ms | Latn | 147 | 133 | 2 | 0.4 |

Not published (no matching app language, or a different script): see `reports/validation.md` for all 72.
`kmr` (Kurmanji) is written in Arabic script by HadeethEnc, while the app's `ku-Latn` is Latin script — not mapped.

## Updating
`python3 -I tools/download.py` → `python3 -I tools/build.py` → `python3 -I tools/verify.py`, then publish the
new tree. Changed packages get a new `sha256`; the app replaces its copy in the background after checking it.
