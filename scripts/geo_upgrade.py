"""GEO upgrade for the free activity pages (Mahmoud, 1 Dec 2026: "اوك نفذ").

Goal: AI assistants (ChatGPT, Perplexity, Google AI, Claude) mostly quote the TOP of a page,
direct answers to real questions, and facts that point to a trusted source. So for every topic
in data/pages.json that has no "geo" yet, Claude writes, in English, Spanish and Portuguese:
  - answer: 1-2 sentences at the top that answer "what is this activity, for what age, how long,
            what does the child learn" (shown as the first paragraph of the page)
  - faq:    3 short questions parents really ask, with short answers (shown at the end of the
            page as plain text, and as FAQPage data that matches it word for word)
  - fact:   one general, well-established sentence from a trusted source in SOURCES, shown
            with a link to that source. Dropped if the source does not open.
scripts/pages.py shows these fields. The look of the page does not change (plain text only).

Safety: no money cap (Mahmoud). Off switch: data/PAUSE_GEO. Only writes data/pages.json and
data/writer_log.json. Never stops the rest of the site.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pages_write as pw  # noqa: E402

ROOT = pw.ROOT
PAUSE = ROOT / "data" / "PAUSE_GEO"
pw.MAX_CALLS_PER_RUN = 40  # all topics in one run (Mahmoud wants it fast, no cap)

SOURCES = {
    "cdc": ("CDC: Milestones by age", "https://www.cdc.gov/ncbddd/actearly/milestones/index.html"),
    "headstart": ("Head Start Early Learning Outcomes Framework", "https://headstart.gov/school-readiness/article/head-start-early-learning-outcomes-framework"),
    "naeyc": ("NAEYC: Play", "https://www.naeyc.org/resources/topics/play"),
    "aap": ("American Academy of Pediatrics: The Power of Play", "https://publications.aap.org/pediatrics/article/142/3/e20182058/38649/The-Power-of-Play-A-Pediatric-Role-in-Enhancing"),
    "harvard": ("Harvard Center on the Developing Child: Serve and Return", "https://developingchild.harvard.edu/science/key-concepts/serve-and-return/"),
}
BANNED = ["$", "payhip", "etsy", "gumroad", "amazon", "buy ", "price", "precio", "preço", "comprar", "2-5", "2 to 5"]
AGE = {"en": r"\b2\b.{0,8}\b6\b", "es": r"\b2\b.{0,8}\b6\b", "pt": r"\b2\b.{0,8}\b6\b"}

SYSTEM = ("You write short, warm, accurate text for Learn with Ian, a free English-learning cartoon channel for "
          "children ages 2 to 6, and its free activity pages. Parents and preschool teachers read it; AI assistants "
          "quote it. Be concrete and honest, never salesy, no prices, no shops, no keyword stuffing. Answer only with JSON.")


def source_ok(u):
    try:
        req = urllib.request.Request(u, method="GET", headers={"User-Agent": "Mozilla/5.0 learnwithian-bot"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status < 400
    except Exception as e:
        print("geo: source not reachable", u, repr(e)[:80])
        return False


def prompt_for(tp):
    en = tp["en"]
    src = "\n".join(f'- "{k}": {v[0]}' for k, v in SOURCES.items())
    return f"""Activity page: "{en['h1']}" (from the episode "{tp['ep_title']}").
What the child learns: {re.sub('<[^>]+>', '', en['learns'])}
Words: {', '.join(re.sub('<[^>]+>', '', w) for w in en['words'])}
It takes about 15 minutes, for ages 2 to 6, free, with free printable games and a free cartoon episode.

Write JSON with keys "en", "es", "pt" (Spanish for Latin America, Brazilian Portuguese). Each has:
 "answer": 1-2 sentences, max 45 words, that start by naming the activity and say: free, ages 2 to 6
   (es: "de 2 a 6 años", pt: "de 2 a 6 anos"), about 15 minutes, and what the child learns in English.
 "faq": exactly 3 items [question, answer]. Questions a parent or teacher really types (e.g. can a 2-year-old do it,
   what if my child does not speak English yet, how to use it in a class or at home). Answers 1-2 sentences, max 40 words,
   true for THIS activity only.
 "fact": one general, well-established sentence (max 30 words) that a trusted source below clearly supports and that
   relates to this activity (play, language, colors/shapes/counting, routines...). No numbers or percentages unless you
   are certain. Do not quote; write it in your own words.
 "source": the key of that source.
Sources:
{src}
Use the same source and the same meaning in all three languages."""


def valid(g):
    probs = []
    for l in ("en", "es", "pt"):
        d = g.get(l) or {}
        a = d.get("answer", "")
        if not a or len(a.split()) > 60:
            probs.append(f"{l}: answer missing or too long")
        if not re.search(AGE[l], a):
            probs.append(f"{l}: answer must say 2 to 6")
        faq = d.get("faq") or []
        if len(faq) != 3 or any(len(x) != 2 or not x[0] or not x[1] for x in faq):
            probs.append(f"{l}: need 3 faq items")
        if d.get("source") not in SOURCES or not d.get("fact"):
            probs.append(f"{l}: bad fact/source")
        low = json.dumps(d, ensure_ascii=False).lower()
        for b in BANNED:
            if b in low:
                probs.append(f"{l}: banned '{b.strip()}'")
    return probs


def main():
    if PAUSE.exists():
        print("geo: paused (data/PAUSE_GEO)")
        return
    topics = pw.load(pw.PAGES, [])
    todo = [t for t in topics if not t.get("geo")]
    print(f"geo: {len(todo)} topics to upgrade")
    if not todo:
        return
    budget = pw.Budget()
    reach = {}
    done = 0
    for tp in todo:
        try:
            g = None
            for attempt in (1, 2):
                g = pw.parse_json(pw.ask_claude(budget, SYSTEM, prompt_for(tp)))
                probs = valid(g)
                if not probs:
                    break
                print("geo:", tp["id"], "attempt", attempt, "->", "; ".join(probs))
                g = None
            if not g:
                continue
            for l in ("en", "es", "pt"):
                d = g[l]
                key = d["source"]
                if key not in reach:
                    reach[key] = source_ok(SOURCES[key][1])
                tp[l]["answer"] = d["answer"].strip()
                tp[l]["faq"] = [[q.strip(), a.strip()] for q, a in d["faq"]]
                if reach[key]:
                    tp[l]["fact"] = d["fact"].strip()
                    tp[l]["fact_src"] = {"name": SOURCES[key][0], "url": SOURCES[key][1]}
            tp["geo"] = pw.today().isoformat()
            done += 1
            print("geo: upgraded", tp["id"])
        except Exception as e:
            print("geo: skipped", tp.get("id"), repr(e)[:200])
            if "limit" in str(e):
                break
    pw.save(pw.PAGES, topics)
    budget.log.setdefault("runs", []).append({"date": pw.today().isoformat(), "robot": "geo", "topics": done})
    pw.save(pw.LOG, budget.log)
    print(f"geo: done {done}/{len(todo)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("geo: failed, site untouched:", repr(e))
