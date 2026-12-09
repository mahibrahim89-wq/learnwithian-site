"""Copy every free PDF from Google Drive onto the site itself (/dl/).

Why: Mahmoud's rule of 8 Dec 2026 - no page may send a visitor to Google Drive.
What: for every free PDF named in the "Lesson extras" sheet (one per episode and
language), the Teacher Pack, and the free books in data/free_books.json, download
the file once into /dl/ under a clear, searchable name and remember it in
data/dl_map.json. Runs before the pages are built. Safe to run many times: a file
that is already on the site is never downloaded again and never renamed.

Safety: GitHub Pages stops serving a site over 1 GB, so one file may not be larger
than MAX_MB and the whole /dl/ folder may not grow past MAX_TOTAL_MB. A file that
breaks a limit is skipped and reported; the site keeps working.
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dl  # noqa: E402

MAX_MB = 10
MAX_TOTAL_MB = 300
BOOKS = ROOT / "data" / "free_books.json"
URLS = ("https://drive.usercontent.google.com/download?id={}&export=download&confirm=t",
        "https://drive.google.com/uc?export=download&id={}")


def fetch(fid):
    last = None
    for u in URLS:
        try:
            req = urllib.request.Request(u.format(fid), headers={"User-Agent": "Mozilla/5.0 (learnwithian-site-updater)"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read((MAX_MB + 1) * 1024 * 1024)
            if data[:5] == b"%PDF-":
                return data
            last = "not a PDF (is the file shared with anyone who has the link?)"
        except Exception as e:
            last = e
    print("dl_sync: not downloaded", fid, last)
    return None


def wanted():
    """Drive id -> file name stem, for every free PDF the site offers."""
    out = {}
    try:
        import extras
        extras.load_extras()  # refresh data/extras.csv so a new episode's page is copied in the same run
    except Exception as e:
        print("dl_sync: extras sheet not refreshed:", e)
    try:
        import media_seo
        for fid, (stem, _alt) in media_seo.free_files(media_seo.episode_names()).items():
            out[fid] = stem
    except Exception as e:
        print("dl_sync: worksheet list not read:", e)
    try:  # the free games: a Letter and an A4 PDF each
        import re
        import activities
        for a in activities.load():
            base = re.sub(r"[^a-z0-9]+", "-", (a.get("title") or f'{a["slug"]} {a["kind"]}').lower()).strip("-")
            for key, size in (("letter_id", "letter"), ("a4_id", "a4")):
                if a.get(key):
                    out[a[key]] = f"{base}-{size}"
    except Exception as e:
        print("dl_sync: free games list not read:", e)
    try:
        for b in json.loads(BOOKS.read_text(encoding="utf-8")).get("books", []):
            if b.get("drive_id") and b.get("file"):
                out[b["drive_id"]] = b["file"][:-4] if b["file"].endswith(".pdf") else b["file"]
    except FileNotFoundError:
        pass
    except Exception as e:
        print("dl_sync: free books list not read:", e)
    return out


def main():
    dl.DIR.mkdir(exist_ok=True)
    m = dict(dl.load())
    taken = set(m.values())
    total = sum(p.stat().st_size for p in dl.DIR.glob("*.pdf"))
    added = 0
    for fid, stem in wanted().items():
        if m.get(fid) and (dl.DIR / m[fid]).exists():
            continue
        data = fetch(fid)
        if not data:
            continue
        if len(data) > MAX_MB * 1024 * 1024:
            print(f"dl_sync: SKIPPED {stem}: larger than {MAX_MB} MB, the site must stay small")
            continue
        if total + len(data) > MAX_TOTAL_MB * 1024 * 1024:
            print(f"dl_sync: SKIPPED {stem}: /dl/ would pass {MAX_TOTAL_MB} MB")
            continue
        name, n = f"{stem}.pdf", 2
        while name in taken or (dl.DIR / name).exists():
            name, n = f"{stem}-{n}.pdf", n + 1
        (dl.DIR / name).write_bytes(data)
        m[fid] = name
        taken.add(name)
        total += len(data)
        added += 1
    dl.MAP.write_text(json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"dl_sync: {added} new, {len(m)} free PDFs on the site, /dl/ is {total / 1e6:.1f} MB")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("dl_sync skipped:", e)
