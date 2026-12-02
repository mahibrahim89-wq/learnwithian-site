"""Latin America plan (2 Dec 2026): more Spanish and Portuguese word pages, and stronger ones.

Google showed that mothers in Brazil and Latin America find us with searches like
"cores em inglês". This robot does two jobs, then scripts/words.py builds the pages:

1. New topic pages that are not tied to one episode (animals, body, food, clothes, family,
   home and toys, nature, action words), from the groups in data/first_words.json.
   Claude picks the episode whose video fits best (for the video box). 5 on the first run,
   then 2 new topics per day (data/word_topics_extra.json adds 20 more everyday topics) until every topic has a page.
2. A direct answer + 3 parent questions (FAQ) for every word page that has none yet.

Shares the pages writer's monthly budget (pages_write.Budget). Off switch: data/PAUSE_WORDS.
Never stops the site.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pages_write as W  # noqa: E402
import words_write as WW  # noqa: E402
import scout as SC  # noqa: E402  (public search suggestions, no key)

W.MAX_CALLS_PER_RUN = 40
FILE = ROOT / "data" / "words.json"
GROUPS = ROOT / "data" / "first_words.json"
EXTRA = ROOT / "data" / "word_topics_extra.json"  # Latin plan 2 Dec: more everyday topics, English words only
ORDER = ["animals", "body", "food", "clothes", "people", "home", "nature", "actions"]  # colors/numbers/shapes have episode pages
LANGS = WW.LANGS
AGE = {"es": "2 a 6 años", "pt": "2 a 6 anos"}

TOPIC_SYSTEM = WW.SYSTEM.replace(
    "Each page lists the English words of one episode, what they mean and how to say them.",
    "Each page lists the English words of one everyday topic (for example animals or the body), what they mean and how to say them.").replace(
    "- Only words the episode really teaches (see the episode text). 5 to 8 words, the simplest first, lowercase.",
    "- Use the topic words given (you may leave out the hardest). 6 to 8 words, the simplest first, lowercase.")

FAQ_SYSTEM = """You write short, true answers for parents on "Learn with Ian", a free calm cartoon that teaches English to children aged 2 to 6.
The readers speak Spanish (Latin America) or Brazilian Portuguese. The page teaches a small list of English words.
Rules:
- "answer": 2 short sentences that directly answer the main search (for example: how do you say the colours in English), naming 3 or 4 of the words with their translation.
- "faq": exactly 3 questions real parents ask about teaching these words at home, each with a 2-3 sentence practical answer. One question about the right age (always "2 a 6 años" / "2 a 6 anos").
- Never prices, shops, products, printing or downloads. No medical claims. No double-quote characters inside text values.
- Allowed HTML: only <b>...</b> around an English word.
- Natural Latin-American Spanish and natural Brazilian Portuguese.
- Answer with ONE JSON object only: {"es": {"answer": "...", "faq": [{"q": "...", "a": "..."}, ...]}, "pt": {...}}"""


def episodes_list():
    out = []
    for ep in W.site_episodes():
        f = W.episode_facts(ep)
        out.append(f"{ep}: {f['ep_title']}")
    return "\n".join(out)


def topic_prompt(group, example, used):
    words = "\n".join(f"{w['en']} = {w['es']} / {w['pt']}" if isinstance(w, dict) else f"{w} (translate it)" for w in group["words"])
    return f"""Write the word page for the topic "{group['name']['en']}" in Spanish (es) and Portuguese (pt).

TOPIC WORDS (English = Spanish / Portuguese):
{words}

EPISODES OF THE CHANNEL (slug: title). Choose the ONE whose video fits this topic best, for the video box:
{episodes_list()}

FORMAT - the same keys, style and length as this example (another page):
{json.dumps({l: example[l] for l in LANGS}, ensure_ascii=False, indent=1)}

Field rules:
- slug: "<tema>-en-ingles" (es) and "<tema>-em-ingles" (pt), lowercase a-z and hyphens, the words people search (for example "animales-en-ingles", "partes-do-corpo-em-ingles"), not one of: {sorted(used)}
- topic: 1-3 words. title: "<Tema> en inglés para niños: N palabras con pronunciación | Learn with Ian" style, at most 95 characters.
- h1: the title without the part after the colon. desc: 140-170 characters, says the ages and that there is a free cartoon.
- lead: 1-2 sentences. words: list of {{"en", "tr", "say"}} with 6 to 8 words.
- phrases: exactly 3 very short English sentences that use the words, each with its translation.
- tips: exactly 3 short tips for practising at home with no materials.
Return: {{"episode": "<slug from the list>", "es": {{...}}, "pt": {{...}}}}"""


def faq_prompt(entry):
    return "Write the answer and the 3 questions for this word page, in es and pt:\n" + json.dumps(
        {l: {k: entry[l][k] for k in ("h1", "words", "phrases")} for l in LANGS}, ensure_ascii=False, indent=1)


def faq_check(ans):
    problems = []
    for l in LANGS:
        d = ans.get(l) or {}
        if not isinstance(d.get("answer"), str) or not 60 <= len(d["answer"]) <= 450:
            problems.append(f"{l}: answer missing or wrong length")
        faq = d.get("faq") or []
        if len(faq) != 3 or not all(isinstance(x, dict) and x.get("q") and x.get("a") for x in faq):
            problems.append(f"{l}: needs exactly 3 questions with answers")
        blob = json.dumps(d, ensure_ascii=False).lower()
        problems += [f"{l}: banned word {b!r}" for b in WW.BANNED if b in blob]
        if "2-5" in blob or "2 a 5" in blob:
            problems.append(f"{l}: ages must be 2 to 6")
    return problems


def try_twice(budget, system, prompt, checker):
    problems = ["not tried"]
    for attempt in (1, 2):
        if not budget.can_call():
            return None, ["call limit or monthly budget reached"]
        try:
            extra = "" if attempt == 1 else "\n\nYour last answer had these problems, fix them: " + "; ".join(problems)
            ans = WW.clean(W.parse_json(W.ask_claude(budget, system, prompt + extra)))
            problems = checker(ans)
        except Exception as e:
            problems = [str(e)[:200]]
        if not problems:
            return ans, []
    return None, problems


REFILL_SYSTEM = """You plan vocabulary pages for "Learn with Ian", a free calm cartoon that teaches English to children aged 2 to 6.
Readers are parents in Latin America (Spanish) and Brazil (Portuguese) who search Google for lists like "frutas em inglês" or "colores en inglés".
Propose NEW everyday topics a 2 to 6 year old can learn (things, places, actions, routines, seasons, celebrations). Never a topic already listed.
No songs, coloring, apps, school grades, adult topics, brands or characters. Answer with ONE JSON object only."""


def refill_prompt(have):
    return f"""Topics we already have (do not repeat or overlap): {sorted(have)}
Propose 10 new topics. For each: "id" (a-z and hyphens), "name": {{"en": "..."}}, "es": the short Spanish words a mother types before "en inglés" (e.g. "frutas", "partes de la casa"), "pt": the same in Brazilian Portuguese before "em inglês", "words": 8 simple English words for that topic (lowercase).
Return: {{"topics": [...]}}"""


def suggested(phrase, lang):
    """True if Google suggests a search that contains the phrase and the word English in that language."""
    try:
        out = SC.s_google(phrase, lang)
    except Exception:
        return None  # service did not answer
    key = phrase.split(" ")[0].lower()
    return any(key in x.lower() and "ingl" in x.lower() for x in out)


def refill(budget, entries, groups):
    """Never run out: when fewer than 3 topics are left, Claude proposes new ones and Google suggestions confirm parents search them."""
    have = sorted({g for g in groups} | {e[l]["topic"].lower() for e in entries for l in LANGS})
    try:
        ans = W.parse_json(W.ask_claude(budget, REFILL_SYSTEM, refill_prompt(have)))
    except Exception as e:
        print("words topics: refill failed:", str(e)[:200])
        return []
    added = []
    for t in (ans.get("topics") or [])[:10]:
        tid = re.sub(r"[^a-z-]", "", str(t.get("id", "")).lower())
        words = [w for w in (t.get("words") or []) if isinstance(w, str) and re.fullmatch(r"[a-z][a-z '-]{0,24}", w)]
        if not tid or tid in groups or len(words) < 6 or not t.get("es") or not t.get("pt"):
            continue
        ok_es = suggested(f"{t['es']} en inglés", "es")
        ok_pt = suggested(f"{t['pt']} em inglês", "pt")
        if ok_es is False and ok_pt is False:
            print(f"words topics: refill skipped {tid} (no real searches)")
            continue
        evidence = "google" if (ok_es or ok_pt) else "no-answer"
        added.append({"id": tid, "name": {"en": str(t.get("name", {}).get("en", tid))}, "words": words[:8],
                      "by": "auto", "added": W.today().isoformat(), "evidence": evidence, "es": t["es"], "pt": t["pt"]})
    if added:
        extra = json.loads(EXTRA.read_text(encoding="utf-8")) if EXTRA.exists() else []
        extra += added
        EXTRA.write_text(json.dumps(extra, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"words topics: refill added {len(added)} topics: {[a['id'] for a in added]}")
    return added


def main():
    if WW.PAUSE.exists():
        print("words topics: paused (data/PAUSE_WORDS)")
        return
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("words topics: no key, nothing to do")
        return
    entries = W.load(FILE, [])
    groups = {g["id"]: g for g in json.loads(GROUPS.read_text(encoding="utf-8"))}
    extra = json.loads(EXTRA.read_text(encoding="utf-8")) if EXTRA.exists() else []
    groups.update({g["id"]: g for g in extra})
    order = ORDER + [g["id"] for g in extra]
    budget = W.Budget()
    eps = set(W.site_episodes())

    # 1. new topic pages
    done = {e.get("group") for e in entries}
    todo = [g for g in order if g in groups and g not in done]
    if len(todo) < 3:  # never let the daily topics run out (Mahmoud 2 Dec: "never, ever stop")
        for t in refill(budget, entries, groups):
            groups[t["id"]] = t
            order.append(t["id"])
            todo.append(t["id"])
    n = 5 if not any(e.get("group") for e in entries) else 2  # 2 new topics a day (Mahmoud 2 Dec: more Spanish/Portuguese content)
    for gid in todo[:n]:
        used = {e[l]["slug"] for e in entries for l in LANGS}

        def chk(ans, used=used):
            ent = {"episode": ans.get("episode"), "es": ans.get("es"), "pt": ans.get("pt")}
            p = WW.check(ent, used)
            if ans.get("episode") not in eps:
                p.append("episode must be one slug from the list")
            return p
        ans, problems = try_twice(budget, TOPIC_SYSTEM, topic_prompt(groups[gid], entries[0], used), chk)
        if ans:
            entries.append({"episode": ans["episode"], "group": gid, "live_from": W.today().isoformat(),
                            "written_by": "robot", "es": ans["es"], "pt": ans["pt"]})
            W.save(FILE, entries)
            print(f"words topics: new topic {gid}: {ans['es']['slug']} / {ans['pt']['slug']} (video {ans['episode']})")
        else:
            print(f"words topics: topic {gid} failed: {problems[:5]}")

    # 2. answer + FAQ for every page that has none
    fixed = 0
    for e in entries:
        if all(e[l].get("faq") for l in LANGS):
            continue
        ans, problems = try_twice(budget, FAQ_SYSTEM, faq_prompt(e), faq_check)
        if not ans:
            print(f"words topics: faq for {e['es']['slug']} failed: {problems[:4]}")
            continue
        for l in LANGS:
            e[l]["answer"] = ans[l]["answer"]
            e[l]["faq"] = ans[l]["faq"]
        e["updated"] = W.today().isoformat()
        W.save(FILE, entries)
        fixed += 1
    print(f"words topics: faq added to {fixed} pages. this month about ${budget.spent():.2f}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the site
        print(f"words topics: stopped with a problem: {e}")
