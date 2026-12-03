"""Which pages should Google be asked to index today? (3 Dec 2026)

Google lets us ask for about 10 pages a day in Search Console ("Request indexing"), by hand
in the browser. Claude's daily task runs this helper to pick the pages worth those few asks:

  1. the pages of a new episode (its page in every language), for 10 days after it appears
  2. the pages of a language that was just launched (French, then Italian, German), most
     useful first: home, all activities, first words, flashcards, word pages, activities,
     guides, episodes, about
  3. every other page added in the last 14 days, newest first

It only reads the site: the dates come from the git history (when the file was added) and the
list from sitemap.xml. Pages already asked for are left out.

Use (needs a clone with history, e.g. git clone --shallow-since="40 days ago"):
    python3 scripts/index_candidates.py [file with one already-asked URL or path per line] [how many, default 30]
Prints one full URL per line, then a line "# N pages are waiting in all".
"""
import datetime
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402

SITE = "https://learnwithian.com"
NEW_EPISODE_DAYS, NEW_LANGUAGE_DAYS, OTHER_DAYS = 10, 45, 14


def added_dates():
    """file -> the day it was added to the site (from git)."""
    out = subprocess.run(["git", "log", "--diff-filter=A", "--format=@%ad", "--date=short", "--name-only", "--", "*.html"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    day, dates = None, {}
    for line in out.splitlines():
        if line.startswith("@"):
            day = line[1:]
        elif line.strip() and day:
            dates[line.strip()] = min(day, dates.get(line.strip(), day))  # the first time it was added
    return dates


def to_file(url):
    path = url.replace(SITE, "").lstrip("/")
    return path + "index.html" if path.endswith("/") or path == "" else path


def kind_rank(rel, lang):
    c = langs.CFG.get(lang, {})
    order = [f"{lang}/index.html", f"{lang}/play/index.html", f"{lang}/{c.get('first', '-')}", f"{lang}/{c.get('cards', '-')}/",
             f"{lang}/{c.get('words', '-')}/", f"{lang}/play/", f"{lang}/{c.get('guides', '-')}/", f"{lang}/ep/", f"{lang}/{c.get('about', '-')}"]
    for i, start in enumerate(order):
        if rel == start or (start.endswith("/") and rel.startswith(start)):
            return i
    return len(order)


def main():
    asked = set()
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
            m = re.search(r"(https://learnwithian\.com)?(/[^\s)`]*)", line)
            if m:
                asked.add(SITE + m.group(2))
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    urls = re.findall(r"<loc>([^<]+)</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))
    dates = added_dates()
    today = datetime.date.today()
    picked = []
    for i, url in enumerate(urls):
        if url in asked or not url.startswith(SITE):
            continue
        rel = to_file(url)
        if not (ROOT / rel).exists() or rel not in dates:
            continue  # older than the history we have: Google has had time to find it
        age = (today - datetime.date.fromisoformat(dates[rel])).days
        lang = langs.lang_of(rel)
        is_episode = re.match(r"([a-z]{2}/)?ep/[^/]+\.html$", rel) is not None
        if is_episode and age <= NEW_EPISODE_DAYS and lang in langs.WRITTEN:
            tier, key = 0, (age, 0 if lang == "en" else 1, i)
        elif lang in langs.NEW and age <= NEW_LANGUAGE_DAYS:
            tier, key = 1, (kind_rank(rel, lang), age, i)
            english = dates.get(f"ep/{Path(rel).name}")  # the new language's page of a new episode goes with that episode
            if is_episode and english and (today - datetime.date.fromisoformat(english)).days <= NEW_EPISODE_DAYS:
                tier, key = 0, (age, 2, i)
        elif age <= OTHER_DAYS:
            tier, key = 2, (age, 0 if lang == "en" else 1, i)
        else:
            continue
        picked.append((tier, key, url))
    picked.sort()
    for _, _, url in picked[:limit]:
        print(url)
    print(f"# {len(picked)} pages are waiting in all")


if __name__ == "__main__":
    main()
