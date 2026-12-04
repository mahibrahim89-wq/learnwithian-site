"""Language Ambassador: Spanish and Portuguese YouTube titles and descriptions for new episodes.

The video stays in English (the channel teaches English). Only the title and description get a
Spanish and a Portuguese version, so mothers who search YouTube in those languages find it.

For every episode on the site (with its Spanish and Portuguese pages) that is not yet in
data/youtube_es_pt.json, Claude writes two short things per language: the search phrase
("Los colores en inglés para niños") and one sentence of what children learn. The title and the
description are then built from the same fixed template used by hand for the first 7 episodes on
27 Nov 2026, and checked. Claude's Saturday task pastes "ready" entries into YouTube Studio.

Safety: off switch data/PAUSE_TRANSLATIONS; shares the pages writer's call limit and monthly budget;
never stops the site.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
import pages_write as w  # noqa: E402

FILE = ROOT / "data" / "youtube_es_pt.json"
DONE_CSV = "https://docs.google.com/spreadsheets/d/1oxDQWj9UmokHvhHp05L9GPgZxyOlyMZ3ctli8nORgsc/gviz/tq?tqx=out:csv&sheet=yt_titles"
PAUSE = ROOT / "data" / "PAUSE_TRANSLATIONS"
MAX_PER_RUN = 3
BANNED = ["$", "precio", "preço", "comprar", "compra", "tienda", "loja", "etsy", "payhip", "gumroad", "amazon", "2-5", "2 a 5",
          "prix", "acheter", "boutique", "2 à 5"]

T = {
    "es": dict(must="en inglés para niños", intro="Aprende inglés jugando con Ian. El video está en inglés: tu hijo escucha y repite las palabras en inglés.",
               age="Para niños de 2 a 6 años, en casa o en clase.", games="Juegos imprimibles gratis y plan de clase en español:",
               act="Actividad gratis de 15 minutos:", end="Learn with Ian: dibujos animados cortos y tranquilos para aprender inglés.",
               lang="Spanish (Latin America)", learner="Los niños"),
    "pt": dict(must="em inglês para crianças", intro="Aprenda inglês brincando com o Ian. O vídeo é em inglês: seu filho escuta e repete as palavras em inglês.",
               age="Para crianças de 2 a 6 anos, em casa ou na escola.", games="Jogos para imprimir grátis e plano de aula em português:",
               act="Atividade grátis de 15 minutos:", end="Learn with Ian: desenhos curtos e calmos para aprender inglês.",
               lang="Brazilian Portuguese", learner="As crianças"),
}
# The other languages of the site (scripts/langs.py). Each one gets its title and description after the Spanish and
# Portuguese ones, in the same entry (entry["fr"], entry["status_fr"]). To add a language, add its block here.
MORE = {
    "fr": dict(must="en anglais pour enfants", intro="Apprenez l'anglais en jouant avec Ian. La vidéo est en anglais : votre enfant écoute et répète les mots en anglais.",
               age="Pour les enfants de 2 à 6 ans, à la maison ou en classe.", games="Jeux à imprimer gratuits et plan de cours en français :",
               act="Activité gratuite de 15 minutes :", end="Learn with Ian : des dessins animés courts et doux pour apprendre l'anglais.",
               lang="French", learner="Les enfants"),
    "de": dict(must="auf englisch für kinder", must_show="auf Englisch für Kinder", intro="Englisch lernen und spielen mit Ian. Das Video ist auf Englisch: Dein Kind hört zu und spricht die englischen Wörter nach.",
               age="Für Kinder von 2 bis 6 Jahren, zu Hause oder im Kindergarten.", games="Kostenlose Spiele zum Ausdrucken und Unterrichtsplan auf Deutsch:",
               act="Kostenlose 15-Minuten-Aktivität:", end="Learn with Ian: kurze, ruhige Zeichentrickfilme zum Englischlernen.",
               lang="German", learner="Kinder"),
    "it": dict(must="in inglese per bambini", intro="Impara l'inglese giocando con Ian. Il video è in inglese: il tuo bambino ascolta e ripete le parole in inglese.",
               age="Per bambini da 2 a 6 anni, a casa o all'asilo.", games="Giochi gratis da stampare e piano della lezione in italiano:",
               act="Attività gratis di 15 minuti:", end="Learn with Ian: cartoni animati brevi e tranquilli per imparare l'inglese.",
               lang="Italian", learner="I bambini"),
}
T.update(MORE)
MAX_MORE_PER_RUN = 10


def page_bits(lang, slug):
    s = (ROOT / lang / "ep" / f"{slug}.html").read_text(encoding="utf-8")
    h1 = html.unescape(re.sub(r"<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S).group(1))).strip()
    d = re.search(r'<meta name="description" content="([^"]*)"', s)
    return h1, html.unescape(d.group(1)) if d else ""


def play_slug(lang, slug):
    for t in w.load(w.PAGES, []):
        if t.get("episode") == slug and t.get(lang) and (ROOT / lang / "play" / f"{t[lang]['slug']}.html").exists():
            return t[lang]["slug"]
    return None


def build(lang, slug, phrase, learn, h1):
    t = T[lang]
    title = f"{phrase} | {h1} | Learn with Ian"
    desc = [t["intro"], "", learn, t["age"], "", f"🎲 {t['games']} https://learnwithian.com/{lang}/ep/{slug}.html"]
    ps = play_slug(lang, slug)
    if ps:
        desc.append(f"✏️ {t['act']} https://learnwithian.com/{lang}/play/{ps}.html")
    desc += ["", t["end"]]
    return {"title": title, "description": "\n".join(desc)}


def problems_of(entry, only=("es", "pt")):
    p = []
    for lang in only:
        x = entry[lang]
        if len(x["title"]) > 100:
            p.append(f"{lang}: title too long ({len(x['title'])})")
        if T[lang]["must"] not in x["title"].lower():
            p.append(f"{lang}: title must say '{T[lang]['must']}'")
        low = (x["title"] + " " + x["description"]).lower()
        for b in BANNED:
            if b in low:
                p.append(f"{lang}: banned '{b}'")
        if len(x["description"]) > 1500:
            p.append(f"{lang}: description too long")
    return p


def prompt(slug, facts, bits, examples):
    ex = "\n".join(f"- es: {e['es']['title']}\n  pt: {e['pt']['title']}" for e in examples[:4])
    return f"""Episode "{facts['ep_title']}" of Learn with Ian, an English-learning cartoon for children aged 2 to 6.
English page text (what it teaches): {w.episode_text(slug)[:1200]}
Spanish page: title "{bits['es'][0]}", description "{bits['es'][1]}"
Portuguese page: title "{bits['pt'][0]}", description "{bits['pt'][1]}"

Write, for YouTube search in each language:
1. phrase: what the episode teaches as parents search it, ending exactly with "en inglés para niños" (es) or "em inglês para crianças" (pt). 3 to 8 words. Natural Latin-American Spanish / Brazilian Portuguese.
   The words BEFORE that ending must be the episode's own main topic as a parent would type it (christmas, animals, colors, numbers, bath, shapes), never a description of the episode and never an invented phrase. Say "Los colores en inglés para niños", not "Palabras de colores en inglés para niños". Do not add words like "palabras", "vocabulario", "palavras" or "vocabulário" in front of the topic.
2. learn: ONE short sentence starting "Los niños" (es) / "As crianças" (pt) saying what children learn, true to the episode text. If it lists the English words, keep those words in English.
Titles already used for other episodes (do not repeat their phrase):
{ex}
No prices, no shops, no "buy". Return JSON only: {{"es": {{"phrase": "...", "learn": "..."}}, "pt": {{"phrase": "...", "learn": "..."}}}}"""


def prompt_more(lang, slug, facts, bits, used):
    t = T[lang]
    ex = "\n".join(f"- {x}" for x in used[:6])
    return f"""Episode "{facts['ep_title']}" of Learn with Ian, an English-learning cartoon for children aged 2 to 6.
English page text (what it teaches): {w.episode_text(slug)[:1200]}
{t['lang']} page: title "{bits[0]}", description "{bits[1]}"

Write, for YouTube search in {t['lang']}:
1. phrase: what the episode teaches as parents search it, ending exactly with "{t.get('must_show', t['must'])}". 3 to 8 words. Natural {t['lang']}, with its normal capital letters.
   The words BEFORE that ending must be the episode's own main topic as a parent would type it (christmas, animals, colors, numbers, bath, shapes), never a description of the episode and never an invented phrase. Do not put a word meaning "words" or "vocabulary" in front of the topic.
2. learn: ONE short sentence starting "{t['learner']}" saying what children learn, true to the episode text. If it lists the English words, keep those words in English.
Titles already used for other episodes (do not repeat their phrase):
{ex}
No prices, no shops, no "buy". Return JSON only: {{"phrase": "...", "learn": "..."}}"""


def more_languages(data, budget):
    """French (and each later language): one title and description per episode, kept beside the Spanish and Portuguese ones."""
    eps, made = data["episodes"], 0
    for lang in [l for l in langs.SHOWN if l in MORE]:
        for ytid, entry in eps.items():
            slug = entry["slug"]
            if entry.get(lang) or made >= MAX_MORE_PER_RUN or not (ROOT / lang / "ep" / f"{slug}.html").exists():
                continue
            facts, bits = w.episode_facts(slug), page_bits(lang, slug)
            used = [e[lang]["title"] for e in eps.values() if e.get(lang)]
            probs = ["not tried"]
            for attempt in (1, 2):
                if not budget.can_call():
                    print("translations: call limit reached, the rest comes tomorrow")
                    return
                try:
                    extra = "" if attempt == 1 else "\nFix these problems: " + "; ".join(probs)
                    ans = w.parse_json(w.ask_claude(budget, w.RULES, prompt_more(lang, slug, facts, bits, used) + extra))
                    phrase = w.clean(ans["phrase"]).strip().rstrip(".")
                    phrase = phrase[0].upper() + phrase[1:]
                    learn = w.clean(ans["learn"]).strip()
                    learn = learn if learn.endswith(".") else learn + "."
                    if not learn.startswith(T[lang]["learner"]):
                        raise ValueError(f"{lang}: learn must start with {T[lang]['learner']}")
                    built = build(lang, slug, phrase, learn, bits[0])
                    probs = problems_of({lang: built}, only=(lang,))
                except Exception as e:
                    probs = [str(e)[:200]]
                if not probs:
                    entry[lang], entry[f"status_{lang}"] = built, "ready"
                    w.save(FILE, data)
                    made += 1
                    print(f"translations: {lang} ready for {slug}: {built['title']}")
                    break
                print(f"translations: {lang} try {attempt} for {slug}: {probs}")


def main():
    if PAUSE.exists():
        print("translations: paused")
        return
    data = w.load(FILE, {"episodes": {}})
    eps = data.setdefault("episodes", {})
    # Claude's Saturday task writes a row (youtube_id, date, done) in the sheet tab yt_titles after pasting
    try:
        import csv, io, urllib.request
        raw = urllib.request.urlopen(urllib.request.Request(DONE_CSV, headers={"User-Agent": "learnwithian-site"}), timeout=30).read().decode()
        for row in csv.reader(io.StringIO(raw)):
            if len(row) >= 3 and row[0] in eps and row[2].strip().lower() == "done" and eps[row[0]].get("status") != "done":
                eps[row[0]].update(status="done", done=row[1])
                print(f"translations: {eps[row[0]]['slug']} marked done (pasted {row[1]})")
            m = re.fullmatch(r"done ([a-z]{2})", row[2].strip().lower()) if len(row) >= 3 else None  # "done fr": that language was pasted
            if m and row[0] in eps and eps[row[0]].get(m.group(1)) and eps[row[0]].get(f"status_{m.group(1)}") != "done":
                eps[row[0]][f"status_{m.group(1)}"] = "done"
                print(f"translations: {eps[row[0]]['slug']} {m.group(1)} marked done (pasted {row[1]})")
        w.save(FILE, data)
    except Exception as e:
        print(f"translations: could not read the done list: {e}")
    have = {e["slug"] for e in eps.values()}
    todo = [s for s in w.site_episodes() if s not in have]
    print(f"translations: {len(todo)} episode(s) without Spanish/Portuguese titles")
    import os
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("translations: no key")
        return
    budget = w.Budget()
    try:
        main_languages(data, eps, todo, budget)
    finally:
        w.MAX_CALLS_PER_RUN = max(w.MAX_CALLS_PER_RUN, 30)  # the other languages have their own limit (MAX_MORE_PER_RUN)
        try:
            more_languages(data, budget)
        except Exception as e:
            print(f"translations: other languages stopped: {e}")


def main_languages(data, eps, todo, budget):
    for slug in todo[:MAX_PER_RUN]:
        facts = w.episode_facts(slug)
        if not facts["ytid"] or facts["ytid"] in eps:
            continue
        bits = {l: page_bits(l, slug) for l in ("es", "pt")}
        probs = ["not tried"]
        for attempt in (1, 2):
            if not budget.can_call():
                print("translations: call limit or budget reached")
                break
            try:
                extra = "" if attempt == 1 else "\nFix these problems: " + "; ".join(probs)
                ans = w.parse_json(w.ask_claude(budget, w.RULES, prompt(slug, facts, bits, list(eps.values())) + extra))
                entry = {"slug": slug, "added": w.today().isoformat(), "status": "ready"}
                for l in ("es", "pt"):
                    phrase = w.clean(ans[l]["phrase"]).strip().rstrip(".")
                    phrase = phrase[0].upper() + phrase[1:]
                    learn = w.clean(ans[l]["learn"]).strip()
                    learn = learn if learn.endswith(".") else learn + "."
                    entry[l] = build(l, slug, phrase, learn, bits[l][0])
                    if not learn.startswith(T[l]["learner"]):
                        raise ValueError(f"{l}: learn must start with {T[l]['learner']}")
                probs = problems_of(entry)
            except Exception as e:
                probs = [str(e)[:200]]
            if not probs:
                eps[facts["ytid"]] = entry
                w.save(FILE, data)
                print(f"translations: ready for {slug}: {entry['es']['title']} / {entry['pt']['title']}")
                break
            print(f"translations: try {attempt} for {slug}: {probs}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"translations: stopped with a problem: {e}")
