"""Guide writer: pages that answer one real parent question (Mahmoud, 1 Dec 2026, GEO plan).

Questions come from data/guide_plan.json (seed list, the GEO radar's misses and the scout).
For the next questions without a page, Claude writes the guide in English, Spanish and Portuguese:
a direct answer first, 5 steps, 3 tips, 3 questions and answers, one general fact from a trusted
source, and the episode that fits. The code checks it; good guides go to data/guides.json and
scripts/guides.py builds the pages. No money cap (Mahmoud). Off switch: data/PAUSE_GUIDES.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pages_write as pw  # noqa: E402
import geo_upgrade as gu  # noqa: E402

ROOT = pw.ROOT
PLAN = ROOT / "data" / "guide_plan.json"
GUIDES = ROOT / "data" / "guides.json"
PAUSE = ROOT / "data" / "PAUSE_GUIDES"
PER_RUN = 3
pw.MAX_CALLS_PER_RUN = 20

SYSTEM = pw.RULES.replace("free activity pages", "short free guides that answer one parent question")


def episodes_list():
    out = []
    for s in pw.site_episodes():
        f = pw.episode_facts(s)
        p = ROOT / "ep" / f"{s}.html"
        d = re.search(r'<meta name="description" content="([^"]*)"', p.read_text(encoding="utf-8"))
        out.append(f'- "{s}": {f["ep_title"]} ({d.group(1)[:160] if d else ""})')
    return "\n".join(out)


def prompt(q, eps):
    src = "\n".join(f'- "{k}": {v[0]}' for k, v in gu.SOURCES.items())
    return f"""Write one guide that answers this question, asked by parents (English / Spanish / Portuguese versions of the same question):
EN: {q['en']}
ES: {q['es']}
PT: {q['pt']}
Suggested episode: "{q.get('episode') or 'choose the best one, or none'}".

Our free episodes (key: title (what it teaches)):
{eps}

Return JSON: {{"episode": "<episode key that fits best, or empty>", "source": "<source key>",
 "en": {{...}}, "es": {{...}}, "pt": {{...}}}} where each language has:
 "slug": short URL words in that language (lowercase, hyphens, no accents, max 7 words),
 "title": the question as people type it + " | Learn with Ian" (max 70 characters before the " | "),
 "h1": the question,
 "desc": max 155 characters, says ages 2 to 6 and free,
 "answer": 2-3 sentences, max 60 words, that answer the question directly for ages 2 to 6,
 "steps": exactly 5 short practical steps (one sentence each) using things every home has; one step may suggest watching the episode,
 "tips": exactly 3 short tips (easier for 2-year-olds, harder for 5-6-year-olds, and one common mistake to avoid),
 "faq": exactly 3 items [question, answer], answers max 40 words,
 "fact": one general, well-established sentence a source below clearly supports (no numbers unless certain, own words).
Sources:
{src}
Do not say the episode shows something unless its description says so."""


def valid(g, others):
    probs = []
    for l in ("en", "es", "pt"):
        d = g.get(l) or {}
        for k in ("slug", "title", "h1", "desc", "answer", "fact"):
            if not d.get(k):
                probs.append(f"{l}: empty {k}")
        if len(d.get("steps", [])) != 5 or len(d.get("tips", [])) != 3 or len(d.get("faq", [])) != 3:
            probs.append(f"{l}: need 5 steps, 3 tips, 3 faq")
        if not re.search(r"\b2\b.{0,8}\b6\b", d.get("desc", "") + " " + d.get("answer", "")):
            probs.append(f"{l}: must say 2 to 6")
        if not re.fullmatch(r"[a-z0-9-]{3,80}", d.get("slug", "")):
            probs.append(f"{l}: bad slug")
        low = json.dumps(d, ensure_ascii=False).lower()
        for b in gu.BANNED:
            if b in low:
                probs.append(f"{l}: banned '{b.strip()}'")
        for o in others:
            if o.get(l, {}).get("slug") == d.get("slug"):
                probs.append(f"{l}: slug used")
    if g.get("source") not in gu.SOURCES:
        probs.append("bad source")
    return probs


QSYSTEM = """You plan short help pages for parents on "Learn with Ian", a free calm cartoon that teaches English to children aged 2 to 6 (USA, Latin America, Brazil).
Propose real questions parents type into Google about teaching English (words, routines, first steps, play, screen time, bilingual homes) to children aged 2 to 6.
Never repeat or overlap a question already listed. No medical or therapy questions, no prices, no apps or brands. Answer with ONE JSON object only."""


def refill(plan):
    """Never run out (Mahmoud 2 Dec 2026): when fewer than 6 questions wait, Claude adds 9 new ones."""
    have = [q["en"] for q in plan]
    prompt = ("Questions we already have:\n" + "\n".join(have) + "\n\nPropose 9 new questions. For each: "
              '"id" (a-z and hyphens), "en", "es" (natural Latin-American Spanish), "pt" (natural Brazilian Portuguese). '
              'Return: {"questions": [...]}')
    try:
        ans = pw.parse_json(pw.ask_claude(pw.Budget(), QSYSTEM, prompt))
    except Exception as e:
        print("guides: refill failed:", str(e)[:200])
        return 0
    ids = {q["id"] for q in plan}
    n = 0
    for q in (ans.get("questions") or [])[:9]:
        qid = re.sub(r"[^a-z-]", "", str(q.get("id", "")).lower())
        if qid and qid not in ids and all(isinstance(q.get(l), str) and q[l].strip() for l in ("en", "es", "pt")):
            plan.append({"id": qid, "en": q["en"].strip(), "es": q["es"].strip(), "pt": q["pt"].strip(), "episode": "",
                         "by": "auto-refill", "added": pw.today().isoformat()})
            ids.add(qid)
            n += 1
    pw.save(PLAN, plan)
    print(f"guides: refill added {n} questions")
    return n


def main():
    if PAUSE.exists():
        print("guides: paused")
        return
    plan = pw.load(PLAN, [])
    guides = pw.load(GUIDES, [])
    done = {g["id"] for g in guides}
    if len([q for q in plan if q["id"] not in done and not q.get("failed")]) < 6:
        refill(plan)
    todo = [q for q in plan if q["id"] not in done and not q.get("failed")][:PER_RUN]
    print(f"guides: {len([q for q in plan if q['id'] not in done])} waiting, writing {len(todo)}")
    if not todo:
        return
    budget = pw.Budget()
    eps = episodes_list()
    valid_eps = set(pw.site_episodes())
    reach = {}
    for q in todo:
        try:
            g = None
            for attempt in (1, 2):
                g = pw.parse_json(pw.ask_claude(budget, SYSTEM, prompt(q, eps)))
                probs = valid(g, guides)
                if not probs:
                    break
                print("guides:", q["id"], "attempt", attempt, "->", "; ".join(probs[:5]))
                g = None
            if not g:
                q["fails"] = q.get("fails", 0) + 1
                q["failed"] = q["fails"] >= 3
                continue
            key = g["source"]
            if key not in reach:
                reach[key] = gu.source_ok(gu.SOURCES[key][1])
            rec = {"id": q["id"], "by": q.get("by", ""), "written": pw.today().isoformat(),
                   "episode": g.get("episode") if g.get("episode") in valid_eps else ""}
            if rec["episode"]:
                rec.update({k: v for k, v in pw.episode_facts(rec["episode"]).items() if k in ("ytid", "ep_title")})
            for l in ("en", "es", "pt"):
                d = g[l]
                if reach[key]:
                    d["fact_src"] = {"name": gu.SOURCES[key][0], "url": gu.SOURCES[key][1]}
                else:
                    d.pop("fact", None)
                rec[l] = d
            guides.append(rec)
            print("guides: wrote", q["id"], "->", rec["en"]["slug"])
        except Exception as e:
            print("guides: skipped", q["id"], repr(e)[:200])
    pw.save(GUIDES, guides)
    pw.save(PLAN, plan)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("guides: failed, site untouched:", repr(e))
