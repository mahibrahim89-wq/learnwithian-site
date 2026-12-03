"""Next episode words: keeps a stock of ready word sets so no word is ever taught twice.

Mahmoud, 3 Dec 2026: episodes are now 3 to 5 minutes with 6 new words, and Grok sometimes
reused a word an earlier episode had already taught (on 3 Dec there was one real repeat,
"star", in Ian's Christmas Eve and Ian's New Year Countdown). He asked for this to run on
GitHub so it works around the clock without a Claude session or his Mac.

Every day (see .github/workflows/next_words.yml) it:
1. builds the USED list from data/words.json (episode entries only; "group" entries are the
   site's topic pages, which reuse episode words by design, so they are ignored);
2. marks a ready set as used once its words show up in a published episode, so nobody has to
   tick anything off by hand;
3. tops the stock back up to 10 ready sets with Claude (one topic, 6 or 7 new words each) and
   checks every word in code against USED and against the other sets;
4. writes data/next_words.json and next-words.txt, which is served at
   https://learnwithian.com/next-words.txt for the Grok channel bot to read.

It never writes a script, a story, scenes or the episode plan: those are Grok's (Mahmoud,
29 Nov 2026). Off switch: add an empty file data/PAUSE_NEXT_WORDS.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pages_write as W  # noqa: E402

WORDS = ROOT / "data" / "words.json"
EPISODES = ROOT / "data" / "episodes.json"
STOCK = ROOT / "data" / "next_words.json"
PUBLIC = ROOT / "next-words.txt"
PAUSE = ROOT / "data" / "PAUSE_NEXT_WORDS"

WANT_READY = 10          # Mahmoud raised it from 3 to 10 on 3 Dec 2026
MIN_WORDS, MAX_WORDS = 6, 7
CONSUMED_AT = 4          # a ready set counts as used once this many of its words are taught
MAX_NEW_PER_RUN = 10
WORD_RE = re.compile(r"^[a-z][a-z ]{1,13}$")
BANNED = ("price", "buy", "shop", "store", "free", "dollar", "sale")

TOPIC_SEEDS = [
    "bath time", "getting dressed", "breakfast", "the park", "rain", "the beach",
    "my bedroom", "pets", "the doctor", "the car", "music", "cleaning up", "feelings",
    "the farm", "birthday", "the kitchen", "the bus", "drawing", "the playground",
    "brushing teeth", "bedtime", "the market", "washing up", "the sandpit", "wind",
    "puddles", "grandma's house", "a picnic", "a train", "boats", "the night sky",
    "helping Mama cook", "my toys", "water play", "shoes and socks",
]


def episode_words():
    """Every English word taught by a published episode, lowercased."""
    used = set()
    for e in W.load(WORDS, []):
        if e.get("group") or not e.get("episode"):
            continue
        for lang in ("es", "pt", "fr", "de"):
            block = e.get(lang)
            if isinstance(block, dict):
                for item in block.get("words", []):
                    w = (item.get("en") or "").strip().lower()
                    if w:
                        used.add(w)
                break
    return used


def episode_titles():
    return [e.get("title", "") for e in W.load(EPISODES, [])]


def set_ok(entry, used, taken_words, taken_topics):
    """A ready set is only kept if the code can prove it is clean."""
    topic = (entry.get("topic") or "").strip()
    words = [(w or "").strip().lower() for w in entry.get("words") or []]
    if not topic or len(topic) > 40:
        return None
    if topic.lower() in taken_topics:
        return None
    if not (MIN_WORDS <= len(words) <= MAX_WORDS):
        return None
    if len(set(words)) != len(words):
        return None
    for w in words:
        if not WORD_RE.match(w) or w in used or w in taken_words:
            return None
        if any(b in w for b in BANNED):
            return None
    return {"topic": topic, "words": words}


def ask_for_sets(budget, how_many, used, taken_topics):
    system = ("You choose the first English words a cartoon episode will teach a 2 to 6 year old. "
              "You never write stories, scenes or dialogue. JSON only, no commentary.")
    prompt = (
        f"Write {how_many} word sets for the kids channel Learn with Ian (English for ages 2 to 6).\n\n"
        "Each set is ONE everyday topic a small child meets at home or nearby, plus 6 words "
        "(7 only if the topic really needs a seventh).\n\n"
        "Rules for every word:\n"
        "- a 2 year old can say it;\n"
        "- it is a thing, an action or a feeling a picture can show (never grammar words, never abstractions);\n"
        "- it plainly belongs to that one topic;\n"
        "- lowercase English, letters and single spaces only;\n"
        "- it is NOT in the already-taught list below, and no two sets share a word.\n\n"
        "Topics to choose from (pick unused ones; invent more of the same ordinary kind if these run out):\n"
        + ", ".join(TOPIC_SEEDS) + "\n\n"
        "Topics already taken (never repeat one):\n" + (", ".join(sorted(taken_topics)) or "(none)") + "\n\n"
        "Episode titles so far:\n" + "; ".join(t for t in episode_titles() if t) + "\n\n"
        "ALREADY TAUGHT - never use any of these words again:\n" + ", ".join(sorted(used)) + "\n\n"
        'Answer exactly: {"sets": [{"topic": "...", "words": ["...", "..."]}]}'
    )
    answer = W.parse_json(W.ask_claude(budget, system, prompt))
    return answer.get("sets") or []


def public_text(stock, used):
    lines = [
        "NEXT EPISODE WORDS (for ian youtube master)",
        f"Kept by the robot on GitHub. Updated {stock['updated']}.",
        "",
        "HOW TO USE THIS",
        "- Take the top READY set for your next episode. Teach exactly those words as the new words.",
        "- One topic per episode. Do not add words from any earlier episode, not even as review.",
        "- You do not have to tick anything off: once the episode is published the robot sees its",
        "  words and moves that set out of the list by itself, then writes a new one.",
        "- The story, the scenes, the dialogue, the songs and the EPISODE PLAN stay yours.",
        "  This file is only the word list.",
        "",
    ]
    for s in stock["ready"]:
        lines += [f"READY - {s['topic']}", ", ".join(s["words"]), ""]
    lines += ["ALREADY TAUGHT - never use any of these again", ", ".join(sorted(used)), ""]
    return "\n".join(lines)


def main():
    if PAUSE.exists():
        print("next words: paused")
        return
    used = episode_words()
    stock = W.load(STOCK, {"updated": "", "ready": [], "used": []})

    # 1. a ready set whose words are now taught has been used: move it out.
    kept = []
    for s in stock.get("ready", []):
        hit = sum(1 for w in s["words"] if w in used)
        if hit >= CONSUMED_AT:
            stock.setdefault("used", []).insert(0, dict(s, taught=W.today().isoformat()))
            print(f"next words: set '{s['topic']}' was used ({hit} of {len(s['words'])} words taught)")
        else:
            kept.append(s)
    stock["ready"] = kept
    stock["used"] = stock.get("used", [])[:20]

    # 2. top the stock back up.
    missing = WANT_READY - len(stock["ready"])
    if missing > 0:
        taken_topics = {s["topic"].lower() for s in stock["ready"]}
        taken_topics |= {s["topic"].lower() for s in stock["used"]}
        taken_words = {w for s in stock["ready"] for w in s["words"]}
        budget = W.Budget()
        added = 0
        for _ in range(2):          # one retry is enough; the stock refills tomorrow anyway
            if added >= min(missing, MAX_NEW_PER_RUN):
                break
            try:
                candidates = ask_for_sets(budget, min(missing - added, MAX_NEW_PER_RUN), used, taken_topics)
            except Exception as e:                      # never break the site over a word list
                print(f"next words: could not ask Claude ({e})")
                break
            for c in candidates:
                if added >= min(missing, MAX_NEW_PER_RUN):
                    break
                good = set_ok(c, used, taken_words, taken_topics)
                if not good:
                    print(f"next words: rejected {c!r}")
                    continue
                stock["ready"].append(good)
                taken_topics.add(good["topic"].lower())
                taken_words |= set(good["words"])
                added += 1
        print(f"next words: added {added} set(s)")

    stock["updated"] = W.today().isoformat()
    W.save(STOCK, stock)
    PUBLIC.write_text(public_text(stock, used), encoding="utf-8")
    print(f"next words: {len(stock['ready'])} ready, {len(used)} words already taught")


if __name__ == "__main__":
    main()
