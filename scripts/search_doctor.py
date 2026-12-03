"""Search Doctor: once a week reads Google Search Console and makes the site better by itself.

1. Report: every page with its searches, impressions (people who saw it in Google), clicks and
   position for the last 28 days -> data/search_report.json (read in the Saturday check).
2. Boost the pages that almost reach the first page of Google (3 Dec 2026, Mahmoud: "نعمل ايه
   تاني عشان نظهر اكتر"). Every page type counts: activity pages, word pages, parent questions and
   flashcards. A page that Google already shows around places 4 to 35 gets a better title,
   description and first answer, written with Claude from the real searches that show it.
   Moving a page from place 8 to place 3 brings several times more visits; moving place 77 to 60
   brings nothing, so the pages far away are left alone.
   Only the written languages (English, Spanish, Portuguese) are rewritten: the translated
   languages follow by themselves when lang_fill.py sees the Spanish text change.
   At most MAX_FIXES pages a run, and each page at most once every 28 days.
3. New topics: real searches that bring people to the site but have no page of their own become
   new topics in data/page_plan.json; the writer robot writes them. At most MAX_NEW_TOPICS a run.
   Long, specific searches only: a young site cannot win the short, broad ones.

Google login is keyless (see gsc_session); Claude uses the ANTHROPIC_API_KEY secret.
Without data (a new site) it only writes the report. Off switch: data/PAUSE_DOCTOR.
Never stops the site: every problem is printed and the robot ends normally.
"""
import datetime
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
import pages_check  # noqa: E402
import pages_write as w  # noqa: E402  (shares the Claude call, the budget and the episode helpers)

SITE = "https://learnwithian.com"
WRITTEN = ("en", "es", "pt")  # the doctor rewrites these; fr, de and the next ones follow by translation
PREFIX_OF = {"en": "", "es": "es/", "pt": "pt/"}
PROPERTIES = ["sc-domain:learnwithian.com", "https://learnwithian.com/", "https://www.learnwithian.com/"]
REPORT = ROOT / "data" / "search_report.json"
PAUSE = ROOT / "data" / "PAUSE_DOCTOR"
MAX_FIXES = 4
MAX_NEW_TOPICS = 3
# A page is worth boosting when Google already shows it near the first page. The old numbers
# (80 impressions, place 20) never fired on a site this young: our best page had 39 in 28 days.
BOOST_MIN_IMPRESSIONS = 1  # the whole site sees about 60 impressions a day: one is already a signal
BOOST_MIN_POSITION, BOOST_MAX_POSITION = 3.5, 35.0
TOPIC_MIN_IMPRESSIONS = 3
TOPIC_MIN_WORDS = 4  # "cores em ingles para criancas" is winnable, "cores em ingles" is not
# A new page is only worth writing for a search in this band: nearer than that and we are already
# competing with a page of our own (boost it instead), farther and it is a broad word that old
# dictionary sites own, where one more page of ours would change nothing.
TOPIC_MIN_POSITION, TOPIC_MAX_POSITION = 22.0, 50.0
BANNED = ("$", "precio", "preco", "comprar", "price", "buy ", "shop", "store", "loja", "tienda")


def plain(s):
    """lowercase without accents, so "inglés" and "ingles" match"""
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


SCOPES = ["https://www.googleapis.com/auth/webmasters.readonly"]


def has_google_login():
    return bool(os.environ.get("GSC_SERVICE_ACCOUNT") or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"))


def gsc_session():
    """Keyless login: GitHub proves to Google that this is the learnwithian-site robot (Workload
    Identity Federation, set up 27 Nov 2026), and Google lets it act as search-doctor@learnwithian-search
    (read only in Search Console). A JSON key in GSC_SERVICE_ACCOUNT also works but is not used."""
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    if os.environ.get("GSC_SERVICE_ACCOUNT"):
        from google.oauth2 import service_account
        creds = service_account.Credentials.from_service_account_info(json.loads(os.environ["GSC_SERVICE_ACCOUNT"]), scopes=SCOPES)
    else:
        creds, _ = google.auth.default(scopes=SCOPES)
    return AuthorizedSession(creds)


def query(sess, prop, dims, days=28, limit=1000):
    # dataState "all" includes the last two or three days, which Google has not finished counting.
    # On a young site that is half of everything we know, so we use it (3 Dec 2026: 65 impressions
    # without it, about 130 with it).
    end = datetime.date.today()
    start = end - datetime.timedelta(days=days - 1)
    url = "https://searchconsole.googleapis.com/webmasters/v3/sites/%s/searchAnalytics/query" % requests_quote(prop)
    r = sess.post(url, json={"startDate": start.isoformat(), "endDate": end.isoformat(), "dimensions": dims,
                             "rowLimit": limit, "dataState": "all"})
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return r.json().get("rows", [])


def requests_quote(s):
    from urllib.parse import quote
    return quote(s, safe="")


def find_property(sess):
    for p in PROPERTIES:
        try:
            query(sess, p, ["page"], days=7, limit=1)
            return p
        except Exception as e:
            print(f"doctor: property {p} not usable: {str(e)[:120]}")
    raise RuntimeError("no Search Console property is shared with the robot")


# Every kind of page the doctor can boost: its data file and where its pages live on the site.
KINDS = (
    ("activity", "pages.json", lambda l, slug: f"{PREFIX_OF[l]}play/{slug}.html"),
    ("words", "words.json", lambda l, slug: f"{langs.words_dir(l)}/{slug}.html" if l != "en" else None),
    ("guide", "guides.json", lambda l, slug: f"{langs.guides_dir(l)}/{slug}.html"),
    ("cards", "flashcards.json", lambda l, slug: f"{langs.cards_dir(l)}/{slug}.html"),
)


def site_index():
    """{url path -> (kind, file name, the entry, language)} for every page the doctor may rewrite."""
    out, files = {}, {}
    for kind, name, path_of in KINDS:
        items = w.load(ROOT / "data" / name, [])
        files[name] = items
        for entry in items:
            for l in WRITTEN:
                d = entry.get(l)
                if not isinstance(d, dict) or not d.get("slug"):
                    continue
                rel = path_of(l, d["slug"])
                if rel:
                    out[f"{SITE}/{rel}"] = (kind, name, entry, l)
    return out, files


def boost_text(budget, kind, d, l, rows):
    """A better title, description and first answer for a page Google already shows near the top."""
    qs = ", ".join(f"\"{r['keys'][1]}\" (seen {int(r['impressions'])} times, place {round(r['position'])})" for r in rows[:8]) or "none recorded"
    return w.parse_json(w.ask_claude(budget, w.RULES, f"""This free {kind} page of our site is already shown by Google near the first page, but not high enough to be visited.
Language: {l}.
Current title: {d['title']}
Current description: {d['desc']}
Current first answer: {d.get('answer', '')}
The real searches that show this page: {qs}

Rewrite the three so they answer those real searches directly and honestly. The page itself does not change, so promise nothing that is not already on it.
- title: at most 95 characters, ends with " | Learn with Ian", starts with the words people actually search.
- desc: 140 to 170 characters, says it is free and says the ages (en "ages 2 to 6", es "2 a 6 años", pt "2 a 6 anos").
- answer: 2 or 3 short sentences that answer the main search in the first line, keeping every English word that is inside <b>…</b> in the current answer, with the same <b> tags.
Keep the facts true (how many words or cards the page has). No prices, no shops. Same language as the current text.
Return JSON: {{"title": "...", "desc": "...", "answer": "..."}}"""))


def boost_ok(kind, entry, l, new, old):
    """Refuse a rewrite that breaks a rule, so a bad answer can never reach the site."""
    bad = []
    t, desc, ans = new["title"], new["desc"], new["answer"]
    if len(t) > 100 or not t.endswith(" | Learn with Ian"):
        bad.append("title")
    if not 100 <= len(desc) <= 200:
        bad.append("desc length")
    if old.get("answer") and not 50 <= len(ans) <= 700:
        bad.append("answer length")
    low = f"{t} {desc} {ans}".lower()
    if any(x in low for x in BANNED):
        bad.append("price or shop words")
    for b in re.findall(r"<b>(.*?)</b>", old.get("answer", "")):
        if b not in ans:
            bad.append(f"lost the English word {b}")
    if kind == "activity":
        bad += [x for x in pages_check.check_topic(entry, []) if x.startswith(l)]
    return bad


def better_title(budget, t, l, rows):
    d = t[l]
    qs = ", ".join(f"\"{r['keys'][1]}\" ({int(r['impressions'])} views)" for r in rows[:8])
    prompt = f"""This free activity page is seen in Google but almost nobody clicks it.
Language: {l}. Current title: {d['title']}
Current description: {d['desc']}
Real searches that show this page: {qs}
Write a better title and description that answer those searches honestly (same activity, nothing new promised).
Title at most 95 characters and ending with " | Learn with Ian". Description 140-170 characters, says it is free and says ages 2 to 6 (es "2 a 6 años", pt "2 a 6 anos").
Return JSON: {{"title": "...", "desc": "..."}}"""
    ans = w.parse_json(w.ask_claude(budget, w.RULES, prompt))
    return w.clean(ans.get("title", "")), w.clean(ans.get("desc", ""))


def new_topic(budget, q, plan, pages):
    eps = w.site_episodes()
    used = sorted({t["phrases"]["en"] for t in plan if t.get("phrases")})
    prompt = f"""Parents or teachers found our site in Google with this search: "{q}".
We have no page made for it. If a free 15-minute activity from one of our episodes would truly answer it,
propose ONE topic. Episodes on the site (slugs): {eps}
Phrases already used (do not repeat): {used}
If no episode fits honestly, return {{"skip": true}}.
Otherwise return JSON: {{"episode": "<slug from the list>", "idea": "<1-2 sentences>", "phrases": {{"en": "...", "es": "...", "pt": "..."}}, "slugs": {{"en": "...", "es": "...", "pt": "..."}}}}
The English phrase should be close to the search. Slugs lowercase a-z 0-9 and hyphens."""
    return w.parse_json(w.ask_claude(budget, w.RULES, prompt))


def main():
    if PAUSE.exists():
        print("doctor: paused (data/PAUSE_DOCTOR exists)")
        return
    if not has_google_login():
        print("doctor: no Google login yet, nothing to do")
        return
    sess = gsc_session()
    prop = find_property(sess)
    by_page = query(sess, prop, ["page"])
    by_pq = query(sess, prop, ["page", "query"], limit=5000)
    by_q = query(sess, prop, ["query"], limit=1000)
    today = w.today().isoformat()
    report = {"date": today, "property": prop, "totals": {
        "clicks": int(sum(r["clicks"] for r in by_page)), "impressions": int(sum(r["impressions"] for r in by_page))},
        "pages": [{"url": r["keys"][0], "clicks": int(r["clicks"]), "impressions": int(r["impressions"]),
                   "ctr": round(r["ctr"], 4), "position": round(r["position"], 1)} for r in sorted(by_page, key=lambda r: -r["impressions"])][:200],
        "top_searches": [{"query": r["keys"][0], "clicks": int(r["clicks"]), "impressions": int(r["impressions"]),
                          "position": round(r["position"], 1)} for r in sorted(by_q, key=lambda r: -r["impressions"])][:100],
        "fixed": [], "new_topics": [], "notes": []}
    print(f"doctor: {prop}: {report['totals']['impressions']} impressions, {report['totals']['clicks']} clicks in 28 days")

    key = os.environ.get("ANTHROPIC_API_KEY")
    budget = w.Budget()
    pages = w.load(w.PAGES, [])
    plan_doc = w.load(w.PLAN, {"topics": []})
    plan = plan_doc["topics"]

    # 2) boost the pages that almost reach the first page of Google
    if key:
        index, files = site_index()
        fixes, seen_entries, changed = 0, set(), set()
        # closest to the first page and most seen first: impressions divided by the place
        near = [r for r in by_page
                if r["impressions"] >= BOOST_MIN_IMPRESSIONS and BOOST_MIN_POSITION <= r["position"] <= BOOST_MAX_POSITION
                and r["keys"][0].rstrip("/") in {u.rstrip("/") for u in index}]
        report["near_first_page"] = [{"url": r["keys"][0], "impressions": int(r["impressions"]), "position": round(r["position"], 1)}
                                     for r in sorted(near, key=lambda r: -r["impressions"] / max(r["position"], 1))][:30]
        for r in sorted(near, key=lambda r: -r["impressions"] / max(r["position"], 1)):
            if fixes >= MAX_FIXES or not budget.can_call():
                break
            url = r["keys"][0]
            hit = index.get(url) or index.get(url.rstrip("/")) or index.get(url + "/")
            if not hit:
                continue
            kind, name, entry, l = hit
            d = entry[l]
            if id(entry) in seen_entries or d.get("boosted", "") > (w.today() - datetime.timedelta(days=28)).isoformat():
                continue  # one rewrite per page every 28 days, and one language of an entry per run
            rows = sorted([x for x in by_pq if x["keys"][0] == url], key=lambda x: -x["impressions"])
            try:
                got = boost_text(budget, kind, d, l, rows)
                ans = {k: w.clean(got.get(k, "")) for k in ("title", "desc", "answer")}
                old = {k: d.get(k) for k in ("title", "desc", "answer")}
                d["title"], d["desc"] = ans["title"], ans["desc"]
                if old.get("answer"):
                    d["answer"] = ans["answer"]
                problems = boost_ok(kind, entry, l, ans, old)
                if problems:
                    d.update({k: v for k, v in old.items() if v is not None})
                    report["notes"].append(f"boost for {url} rejected: {problems[:3]}")
                    continue
                d["boosted"] = today
                d.setdefault("title_history", []).append({"date": today, "old": old["title"],
                                                          "impressions": int(r["impressions"]), "position": round(r["position"], 1)})
                fixes += 1
                seen_entries.add(id(entry))
                changed.add(name)
                report["fixed"].append({"url": url, "kind": kind, "position": round(r["position"], 1),
                                        "old": old["title"], "new": ans["title"]})
                print(f"doctor: boosted {kind} page at place {round(r['position'])}: {url}")
            except Exception as e:
                report["notes"].append(f"boost for {url} failed: {str(e)[:150]}")
        for name in changed:  # only the files that really changed, so the history stays readable
            w.save(ROOT / "data" / name, files[name])
        pages = w.load(w.PAGES, [])  # re-read, the booster may have changed it

    # 3) real searches without their own page -> new topics for the writer
    if key:
        known = plain(" ".join([v for t in plan if t.get("phrases") for v in t["phrases"].values()] +
                               [t[l]["title"] for t in pages for l in ("en", "es", "pt") if t.get(l)]))
        # searches where one of our pages already shows on the first two Google pages
        ranked = {plain(x["keys"][1]) for x in by_pq if x["position"] <= TOPIC_MAX_POSITION}  # a page of ours is already on it
        added = 0
        for r in sorted(by_q, key=lambda r: -r["impressions"]):
            if added >= MAX_NEW_TOPICS or not budget.can_call():
                break
            q = r["keys"][0].lower().strip()
            if r["impressions"] < TOPIC_MIN_IMPRESSIONS or "learn with ian" in q or "ian" == q or len(q.split()) < TOPIC_MIN_WORDS:
                continue  # short, broad searches are owned by old big sites: we do not spend a page on them
            if not TOPIC_MIN_POSITION <= r["position"] <= TOPIC_MAX_POSITION:
                continue
            if plain(q) in ranked:
                continue  # we already have a page that shows for it
            if all(word in known for word in re.findall(r"[a-z]+", plain(q)) if len(word) > 3):
                continue  # already covered by an existing phrase
            try:
                ans = new_topic(budget, q, plan, pages)
                if ans.get("skip"):
                    continue
                slugs = {l: ans["slugs"][l] for l in ("en", "es", "pt")}
                used = {t.get("slugs", {}).get(l) for t in plan for l in ("en", "es", "pt")} | {t[l]["slug"] for t in pages for l in ("en", "es", "pt") if t.get(l)}
                if ans.get("episode") not in w.site_episodes() or not all(w.slug_ok(s) and s not in used for s in slugs.values()):
                    report["notes"].append(f"topic for '{q}' rejected")
                    continue
                plan.append({"id": slugs["en"], "episode": ans["episode"], "idea": ans["idea"].strip(), "slugs": slugs,
                             "phrases": {l: ans["phrases"][l].strip() for l in ("en", "es", "pt")},
                             "added_by": "doctor", "added": today, "from_search": q})
                known += " " + plain(" ".join(ans["phrases"].values()))
                added += 1
                report["new_topics"].append({"search": q, "topic": slugs["en"]})
                print(f"doctor: new topic from search '{q}': {slugs['en']}")
            except Exception as e:
                report["notes"].append(f"topic for '{q}' failed: {str(e)[:150]}")
        w.save(w.PLAN, plan_doc)

    report["spent_this_month_usd"] = budget.spent()
    w.save(REPORT, report)
    print(f"doctor: done. boosted {len(report['fixed'])} pages, added {len(report['new_topics'])} topics, "
          f"{len(report.get('near_first_page', []))} pages are near the first page")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"doctor: stopped with a problem: {e}")
