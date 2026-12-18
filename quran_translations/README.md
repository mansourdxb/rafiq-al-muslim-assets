# quran_translations

Translations of the meanings of the Qur'an from [QuranEnc.com](https://quranenc.com), one file per edition,
for on-demand download by the رفيق المسلم (Rafiq Al-Muslim) app.
Served (once published) from `https://raw.githubusercontent.com/mansourdxb/rafiq-al-muslim-assets/main/quran_translations/...`

## Format

`quran_translations/<quranenc_key>.json` (compact UTF-8 JSON):

```json
{"version":1,"key":"somali_yacob","lang":"so","direction":"ltr","script":"Latn",
 "source":{"provider":"QuranEnc.com","page":"https://quranenc.com/en/browse/somali_yacob",
           "title":"…","title_ar":"…","description":"…",
           "upstream_version":"1.0.27","last_update":1793713194,
           "format":"sqlite","file_url":"https://quranenc.com/downloads/sqlite/somali_yacob.sqlite",
           "file_sha256":"…","listed":true},
 "count":6236,
 "items":{"1:1":{"t":"translation text with [1] markers","f":"[1] footnote text"}, "...": "..."}}
```

- `t` and `f` are copied **byte-for-byte** from the official QuranEnc bulk file: no stripping, trimming,
  normalising or rewriting. `f` is left out when the verse has no footnote.
- `version` is our pack version; bump it (here and in the manifest) when the file is rebuilt from a new upstream version.

`manifest.json` lists every edition (the official list), with language, script, title,
upstream version, file, bytes, SHA-256, validation status and warnings, plus `app_languages`: which
editions fit each of the app's 32 languages (language + script).

## How the packs are built

Built outside this repo by the QuranEnc staging script (`tools/build.py`):
1. Reads the official list (`/api/v1/translations/list`, + Arabic titles).
2. Downloads per edition the official SQLite (`.sqlite`, and the `.zip` — checked to hold the same file) and the versioned CSV.
3. Checks: SQLite opens + `PRAGMA integrity_check`, all 6,236 verses present once each in canonical order, no extra/empty verses, CSV header version = listed version.
4. Compares SQLite and CSV on every verse, and both with the live API (6 sample suras + every sura where the two files differ).
5. Builds the pack from the bulk file that matches the live API word-for-word (SQLite first; CSV when the SQLite is an older version). Whitespace-only API differences are reported; the bulk text is kept.
6. Re-reads each pack and checks every string equals the source exactly.

## Terms (QuranEnc republishing conditions)

No modification, addition or deletion of content; clearly refer to the publisher and the source (QuranEnc.com);
mention the version number; notify QuranEnc of any note on a translation; keep to the latest version; no inappropriate ads.
The app must show `source.title` (translator / publisher), "QuranEnc.com" and `source.upstream_version` wherever a pack is shown or shared.
