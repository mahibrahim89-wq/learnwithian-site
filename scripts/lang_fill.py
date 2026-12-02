"""The translator robot: fills every language in langs.NEW (2 Dec 2026).

Spanish and Portuguese are written by the writer robots. Every other language of the site
(French first) is a translation of that same content, made here with Claude:

  1. the fixed words of the builders (menus, buttons, headings)  -> data/ui/<builder>.json
  2. the episode texts (lesson plan, home games, words)          -> data/lang/extras.json
  3. the first 100 words                                         -> data/first_words.json
  4. activity pages, word pages, guides, flashcard sets          -> a new language key inside
     data/pages.json, data/words.json, data/guides.json, data/flashcards.json

It only translates what is new or what changed in the source (data/lang/state.json keeps a
fingerprint of every source text), so most runs make no call at all. A page address (slug)
never changes once it is made. Every answer is checked (same shape as the source, same English
words, ages 2 to 6, no leftover Spanish); a bad answer is thrown away and tried again in a later
run. The builders skip whatever is not translated yet, so a half-filled language is safe.

Off switch: data/PAUSE_LANG_FILL. No key, no work. Never stops the site.
LANG_FILL_FAKE=1 copies the Spanish text instead of calling Claude (local tests of the mechanics).
"""
import copy
import datetime
import hashlib
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
import pages_write as PW  # noqa: E402

PAUSE = ROOT / "data" / "PAUSE_LANG_FILL"
STATE = ROOT / "data" / "lang" / "state.json"
FAKE = os.environ.get("LANG_FILL_FAKE") == "1"
MAX_CALLS = int(os.environ.get("LANG_FILL_MAX_CALLS", "150"))  # per run; what is left waits for the next run
MINUTES = float(os.environ.get("LANG_FILL_MINUTES", "15"))     # no new call is started after this many minutes
WORKERS = 5
BANNED = ["$", "payhip", "etsy", "gumroad", "teacherspayteachers", "amazon", "2-5", "2 to 5"]
LOCK = threading.Lock()
START = time.time()


def today():
    return (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=4)).date().isoformat()


def load(rel, default):
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    except Exception:
        return default


def save(rel, data):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if not p.exists() or p.read_text(encoding="utf-8") != text:
        p.write_text(text, encoding="utf-8")


def sig(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


class Budget(PW.Budget):
    def add(self, tin, tout):
        with LOCK:
            super().add(tin, tout)

    def can_call(self):
        return self.calls < MAX_CALLS and (time.time() - START) < MINUTES * 60


# ---------- checks ----------
def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from strings(v)


def same_shape(src, out, path=""):
    """The answer must have the shape of the source: same keys, same list sizes, text where there was text."""
    if isinstance(src, dict):
        if not isinstance(out, dict) or set(src) != set(out):
            return f"{path}: keys differ" + (f" (missing {sorted(set(src) - set(out))[:4]}, extra {sorted(set(out) - set(src))[:4]})" if isinstance(out, dict) else "")
        for k in src:
            e = same_shape(src[k], out[k], f"{path}.{k}")
            if e:
                return e
    elif isinstance(src, (list, tuple)):
        if not isinstance(out, list) or len(src) != len(out):
            return f"{path}: list size differs"
        for i, (a, b) in enumerate(zip(src, out)):
            e = same_shape(a, b, f"{path}[{i}]")
            if e:
                return e
    elif isinstance(src, str):
        if not isinstance(out, str) or (src.strip() and not out.strip()):
            return f"{path}: empty or not text"
        if sorted(re.findall(r"\{[a-z0-9_]*\}", src)) != sorted(re.findall(r"\{[a-z0-9_]*\}", out)):
            return f"{path}: a {{placeholder}} changed"
        if sorted(re.findall(r'<a [^>]*>|https?://[^\s"<)]+', src)) != sorted(re.findall(r'<a [^>]*>|https?://[^\s"<)]+', out)):
            return f"{path}: a link changed"
        if re.search(r"<(?!/?(b|a)\b)[a-zA-Z/]", out) and not re.search(r"<(?!/?(b|a)\b)[a-zA-Z/]", src):
            return f"{path}: new HTML"
    elif src != out and not isinstance(src, (int, float, bool, type(None))):
        return f"{path}: value differs"
    return ""


def clean_text(lang, out):
    low = " ".join(strings(out)).lower()
    for b in BANNED:
        if b in low:
            return f"banned text '{b}'"
    if not FAKE and ("¿" in low or "¡" in low):
        return "Spanish punctuation left in the text"
    return ""


def slug_ok(s):
    return isinstance(s, str) and 3 <= len(s) <= 90 and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", s) is not None


def has_age(s):
    return re.search(r"\b2\b.{0,6}\b6\b", s or "") is not None


# ---------- asking Claude ----------
def system(lang):
    c = langs.CFG[lang]
    return (
        f"You translate a children's education website, Learn with Ian, into {c['english_name']}. "
        "The site teaches first English words to children ages 2 to 6 through free cartoons, activities and printables. "
        f"Readers are parents and preschool teachers who speak {c['short']} and want their child to learn English.\n"
        "Rules:\n"
        f"- Write natural, warm, simple {c['short']}, the way a native preschool teacher writes for parents. Short sentences. No slang.\n"
        f"- {c['voice']} Keep the same voice in every sentence.\n"
        "- The English words and English sentences being taught (inside <b>…</b>, inside quotes, or in an \"en\" field) stay in English, exactly as they are.\n"
        f"- 'Learn with Ian', 'Ian', 'YouTube', 'Pinterest', 'PDF' and episode titles such as \"Ian's Color Day\" stay as they are.\n"
        f"- The age range is always written \"{c['age']}\" (children ages 2 to 6). Never another range.\n"
        f"- \"in English\" is \"{c['in_english']}\".\n"
        f"- The source may be in Spanish, written for Spanish-speaking parents. Where it mentions Spanish as the parents' own language "
        f"(\"en español\", \"si en casa hablamos español\"), write {c['short']} instead.\n"
        "- Keep HTML tags, HTML entities such as &ldquo; and {placeholders} exactly. Copy URLs and anything that starts with / or http unchanged.\n"
        "- Do not add prices or sales talk. (A menu word such as Shop is translated like any other word.)\n"
        "- Answer with one JSON object only, no other text."
    )


def ask(budget, lang, task, payload, fake):
    """One call. Returns the parsed JSON object. `fake` builds the answer without a call (tests)."""
    if FAKE:
        return fake()
    prompt = task + "\n\nSOURCE (JSON):\n" + json.dumps(payload, ensure_ascii=False, indent=1)
    out = PW.parse_json(PW.ask_claude(budget, system(lang), prompt))
    # the answer sometimes comes wrapped in one key ({"es": {...}} or {"fr": {...}}): open the wrapper
    # or shaped like the source ({"es": {...}, "words": "..."}): lift the inner page up
    for wrap in ("es", lang, "translation", "result"):
        if isinstance(out, dict) and isinstance(out.get(wrap), dict) and "slug" not in out and "title" not in out and "home" not in out:
            inner = out.pop(wrap)
            out = dict(inner, **out)
    return out


# ---------- 1. the fixed words of the builders ----------
def ui_sources():
    import extras
    import first_words
    import flashcards
    import geo_site
    import guides
    import pages
    import weave
    import words
    import discover
    weave_es = dict(weave.T["es"], words_h=weave.WORDS_H["es"])
    more = {}
    try:  # the words on the Pinterest pictures (needs Pillow; skipped where it is not installed)
        import pins_auto
        more["pins_auto"] = (pins_auto.T["en"], pins_auto.T["es"])
    except Exception:
        pass
    return more | {
        "extras": (None, extras.L10N["es"]), "extras_nav": (extras.NAV["en"], extras.NAV["es"]),
        "extras_signup": (extras.SIGNUP_T["en"], extras.SIGNUP_T["es"]),
        "pages": (pages.T["en"], pages.T["es"]), "pages_game": (None, {"pairs": [list(x) for x in pages.GAME["es"]]}),
        "words": (None, words.T["es"]), "guides": (guides.T["en"], guides.T["es"]),
        "first_words": (first_words.T["en"], first_words.T["es"]), "flashcards": (flashcards.T["en"], flashcards.T["es"]),
        "weave": (weave.T["en"], weave_es), "geo_site": (geo_site.T["en"], geo_site.T["es"]),
        "discover": (None, {"alt": discover.ALT["es"]}),
    }


UI_TASK = (
    "Translate the fixed interface words of the website (menus, buttons, headings, short texts) into {name}. "
    "SOURCE has \"es\" (the Spanish version, the one to follow key by key) and sometimes \"en\" (the English version of the same texts, for meaning). "
    "Return one JSON object that has exactly the keys that are inside \"es\" (not wrapped in another key): same keys, lists of the same length, text for text. "
    "Notes: the key \"lang\" stays as it is. The key \"english\" stays \"English\". "
    "If there is a key \"note\" about the video, write only that the video is in simple English (do not mention audio or subtitles). "
    "In \"pairs\", each item is [English phrase, translation]: keep the English phrase, translate the second one. "
    "Column headings such as [\"Inglés\", \"Español\", \"Se dice\"] become the {name} words for English, {name} and how to say it. "
    "Where a text says which languages the site's pages are in, say they are in {name} (the cartoons stay in simple English)."
)


def fill_ui(lang, state, budget, jobs):
    for name, (en, es) in ui_sources().items():
        key, s = f"ui:{name}", sig([en, es])
        doc = load(f"data/ui/{name}.json", {})
        if state.get(key) == s and lang in doc:
            continue

        def run(name=name, en=en, es=es, key=key, s=s):
            src = json.loads(json.dumps(es))  # tuples -> lists
            out = ask(budget, lang, UI_TASK.format(name=langs.CFG[lang]["short"]), {"en": en, "es": src} if en else {"es": src},
                      lambda: copy.deepcopy(src))
            err = same_shape(src, out) or clean_text(lang, out)
            if err:
                raise ValueError(err)
            if name == "extras":
                out["lang"], out["english"] = lang, "English"
            if name in ("pages", "guides", "words", "flashcards") and not has_age(out.get("age", "2 6")):
                raise ValueError("age label lost the 2 to 6")
            value = out["pairs"] if name == "pages_game" else out["alt"] if name == "discover" else out
            with LOCK:
                d = load(f"data/ui/{name}.json", {})
                d[lang] = value
                save(f"data/ui/{name}.json", d)
                state[key] = s
        jobs.append((key, run))


def ui_ready(lang):
    return all(lang in load(f"data/ui/{n}.json", {}) for n in
               ("extras", "extras_nav", "extras_signup", "pages", "pages_game", "words", "guides", "first_words", "flashcards", "weave", "geo_site", "discover"))


def fix_ui(lang):
    """The Weaver finds the home-games heading of the episode page by its exact words: keep the two the same."""
    ex, wv = load("data/ui/extras.json", {}), load("data/ui/weave.json", {})
    if lang in ex and lang in wv and wv[lang].get("tips") != ex[lang].get("tips"):
        wv[lang]["tips"] = ex[lang]["tips"]
        save("data/ui/weave.json", wv)


# ---------- 2. episode texts ----------
EXTRAS_TASK = (
    "Translate the texts of one cartoon episode page into {name}. SOURCE has \"es\": the Spanish page (title, goal, lesson plan parts, "
    "home game tips; a | separates the items of a list, keep the same number of items) and \"words\": the English words of the episode "
    "with their Spanish meaning, written \"english = meaning | english = meaning\". "
    "Return a JSON object with the same keys as \"es\" plus the key \"words\" in the same \"english = meaning | …\" form with {name} meanings "
    "(keep the English side unchanged). The title is the {name} title of the episode (translate the idea, keep the name Ian)."
)


def fill_extras(lang, state, budget, jobs):
    import extras
    rows = extras.load_extras()
    for ytid, r in rows.items():
        es = r.get("es") or {}
        if not es.get("title"):
            continue
        src = {k: v for k, v in es.items() if k != "words"}
        words = r.get("words_es") or es.get("words") or ""
        key, s = f"extras:{ytid}", sig([src, words])
        if state.get(key) == s and ytid in (load("data/lang/extras.json", {}).get(lang) or {}):
            continue

        def run(ytid=ytid, src=src, words=words, key=key, s=s):
            want = dict(src, words=words)
            out = ask(budget, lang, EXTRAS_TASK.format(name=langs.CFG[lang]["short"]), {"es": src, "words": words}, lambda: copy.deepcopy(want))
            err = same_shape(want, out) or clean_text(lang, out)
            if not err:
                for k in want:
                    if want[k].count("|") != out[k].count("|"):
                        err = f"{k}: the number of items changed"
                if [w.split("=")[0].strip().lower() for w in words.split("|") if "=" in w] != [w.split("=")[0].strip().lower() for w in out["words"].split("|") if "=" in w]:
                    err = "words: the English words changed"
            if err:
                raise ValueError(err)
            with LOCK:
                d = load("data/lang/extras.json", {})
                d.setdefault(lang, {})[ytid] = out
                save("data/lang/extras.json", d)
                state[key] = s
        jobs.append((key, run))


# ---------- 3. first 100 words ----------
FIRST_TASK = (
    "Translate the list of the first 100 English words for toddlers into {name}. SOURCE has \"groups\" (group id -> Spanish group name) and "
    "\"words\" (English word -> Spanish meaning). Return {{\"groups\": {{id: {name} name}}, \"words\": {{English word: {name} meaning}}}} with exactly "
    "the same ids and the same English words as keys. Meanings are one or two everyday words a parent would say to a small child, lowercase, "
    "with the article only if Spanish has one."
)


def fill_first(lang, state, budget, jobs):
    groups = load("data/first_words.json", [])
    if not groups:
        return
    src = {"groups": {g["id"]: g["name"]["es"] for g in groups}, "words": {w["en"]: w["es"] for g in groups for w in g["words"]}}
    key, s = "first_words", sig(src)
    done = all(g["name"].get(lang) and all(w.get(lang) for w in g["words"]) for g in groups)
    if state.get(key) == s and done:
        return

    def run():
        out = ask(budget, lang, FIRST_TASK.format(name=langs.CFG[lang]["short"]), src, lambda: copy.deepcopy(src))
        err = same_shape(src, out) or clean_text(lang, out)
        if err:
            raise ValueError(err)
        with LOCK:
            gs = load("data/first_words.json", [])
            for g in gs:
                g["name"][lang] = out["groups"][g["id"]]
                for w in g["words"]:
                    w[lang] = out["words"][w["en"]]
            save_keep("data/first_words.json", gs)
            state[key] = s
    jobs.append((key, run))


def save_keep(rel, data):
    """Write a data file the way its own writer robot does, so the file does not flip between two layouts."""
    p = ROOT / rel
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    indent = 1 if old.startswith("[\n {") or old.startswith("{\n \"") else 2 if old.startswith("[\n  {") or old.startswith("{\n  \"") else None
    text = json.dumps(data, ensure_ascii=False, indent=indent) + ("\n" if old.endswith("\n") or not old else "")
    if text != old:
        p.write_text(text, encoding="utf-8")


# ---------- 4. pages, word pages, guides, flashcards ----------
PAGE_RULES = (
    "\"slug\" is the page address: the {name} search phrase a parent would type, lowercase a-z, digits and hyphens only (no accents, no spaces), "
    "3 to 8 words. \"title\" keeps the form \"… | Learn with Ian\" and stays under 70 characters if you can. "
    "\"desc\" is one or two sentences, under 160 characters if you can, and says the ages ({age}). "
)
TASKS = {
    "pages": (
        "Translate one free activity page into {name}. SOURCE has \"es\" (follow it key by key), \"en\" (the same page in English, for meaning) and "
        "\"game_title\". Return a JSON object with exactly the keys of \"es\" plus \"game_title\" (the short name of the printable game in {name}; keep it if it is an English name). "
        + PAGE_RULES +
        "\"topic\" is the short category name. In \"words\", each item is \"english &middot; meaning\": keep the English, translate the meaning. "
        "\"fact_src\" stays exactly as it is. \"faq\" is a list of [question, answer] pairs."),
    "words": (
        "Translate one word-list page (English words with meaning and pronunciation) into {name}. SOURCE has \"es\" (follow it key by key). "
        "Return a JSON object with exactly the keys of \"es\". " + PAGE_RULES +
        "In \"words\", each item keeps \"en\" (and \"color\" if present) unchanged; \"tr\" is the {name} meaning; \"say\" is how a {name} speaker "
        "would write the English sound of the word using {name} spelling habits, with the stressed part in capitals when the word has more than one part "
        "(the Spanish \"say\" was written for Spanish readers: write a new one for {name} readers). "
        "In \"phrases\", each item is [English sentence, meaning]: keep the English, translate the meaning. \"faq\" is a list of {{\"q\", \"a\"}} objects."),
    "guides": (
        "Translate one guide for parents into {name}. SOURCE has \"es\" (follow it key by key) and \"en\" (the same guide in English, for meaning). "
        "Return a JSON object with exactly the keys of \"es\". " + PAGE_RULES +
        "\"fact_src\" stays exactly as it is. \"faq\" is a list of [question, answer] pairs. The \"h1\" is the question a {name}-speaking parent would type."),
    "flashcards": (
        "Translate one free printable flashcard set into {name}. SOURCE has \"es\" (the Spanish page, follow it key by key), \"en\" (the English page, for meaning) "
        "and \"cards\" (English word -> Spanish word printed under it). Return {{\"page\": {{…exactly the keys of \"es\"…}}, \"cards\": {{English word: {name} word}}}}. "
        + PAGE_RULES +
        "\"file\" is the name of the PDF: like the slug, a little longer, ending with the {name} words for \"to print\"."),
}


def fill_items(kind, lang, state, budget, jobs):
    rel = {"pages": "data/pages.json", "words": "data/words.json", "guides": "data/guides.json", "flashcards": "data/flashcards.json"}[kind]
    items = load(rel, [])

    def ident(it):
        return it.get("id") or f'{it.get("episode")}:{it["es"]["slug"]}'

    for it in items:
        if not isinstance(it.get("es"), dict) or it.get("live_from", "0") > today():
            continue
        src = {"es": it["es"]}
        if isinstance(it.get("en"), dict):
            src["en"] = it["en"]
        if kind == "pages":
            src["game_title"] = (it.get("game_title") or {}).get("es") or ""
        if kind == "flashcards":
            src["cards"] = {c["en"]: c["es"] for c in it["cards"]}
        key, s = f"{kind}:{ident(it)}", sig(src)
        if state.get(key) == s and isinstance(it.get(lang), dict):
            continue

        def run(it_id=ident(it), src=src, key=key, s=s):
            c = langs.CFG[lang]
            es = src["es"]

            def fake():
                page = copy.deepcopy(es)
                if kind == "flashcards":
                    page["file"] = es["file"] + "-" + lang
                    return {"page": page, "cards": dict(src["cards"])}
                if kind == "pages":
                    page["game_title"] = src["game_title"]
                return page
            out = ask(budget, lang, TASKS[kind].format(name=c["short"], age=c["age"]), src, fake)
            cards = None
            if kind == "flashcards":
                err = same_shape({"page": es, "cards": src["cards"]}, out)
                if err:
                    raise ValueError(err)
                out, cards = out["page"], out["cards"]
            game = out.pop("game_title", None) if kind == "pages" and isinstance(out, dict) else None
            err = same_shape(es, out) or clean_text(lang, [out, cards])
            if not err and not slug_ok(out.get("slug")):
                err = "bad slug"
            if not err and kind == "flashcards" and not slug_ok(out.get("file")):
                err = "bad file name"
            if not err and not has_age(out.get("desc")):
                err = "description must say ages 2 to 6"
            if not err and kind == "words":
                if [w["en"] for w in es["words"]] != [w.get("en") for w in out["words"]] or [p[0] for p in es["phrases"]] != [p[0] for p in out["phrases"]]:
                    err = "the English words changed"
            if not err and kind in ("pages", "guides") and out.get("fact_src") != es.get("fact_src"):
                out["fact_src"] = es.get("fact_src")
            if err:
                raise ValueError(err)
            with LOCK:
                cur = load(rel, [])
                me = next((x for x in cur if ident(x) == it_id), None)
                if me is None:
                    raise ValueError("the item is gone")
                old = me.get(lang) if isinstance(me.get(lang), dict) else {}
                if old.get("slug"):  # an address never changes
                    out["slug"] = old["slug"]
                    if kind == "flashcards":
                        out["file"] = old["file"]
                taken = {x[lang]["slug"] for x in cur if x is not me and isinstance(x.get(lang), dict)}
                if out["slug"] in taken:
                    out["slug"] += "-2"
                if kind == "flashcards":
                    files = {x[l]["file"] for x in cur for l in langs.ALL if isinstance(x.get(l), dict) and not (x is me and l == lang)}
                    if out["file"] in files or out["file"] == out["slug"]:
                        out["file"] += "-" + lang
                    for card in me["cards"]:
                        card[lang] = cards[card["en"]]
                if kind in ("pages", "words"):  # one name per category, so the lists group the pages the same way
                    names = load("data/lang/topic_names.json", {})
                    tn = names.setdefault(lang, {})
                    out["topic"] = tn.setdefault(es["topic"], out["topic"])
                    save("data/lang/topic_names.json", names)
                if kind == "pages":
                    me.setdefault("game_title", {})[lang] = game or src["game_title"] or out["topic"]
                me[lang] = out
                save_keep(rel, cur)
                state[key] = s
        jobs.append((key, run))


# ---------- the run ----------
def main():
    if PAUSE.exists():
        print("lang fill: paused (data/PAUSE_LANG_FILL)")
        return
    if not langs.NEW:
        print("lang fill: no translated language yet")
        return
    if not FAKE and not os.environ.get("ANTHROPIC_API_KEY"):
        print("lang fill: no ANTHROPIC_API_KEY, nothing done")
        return
    PW.MAX_CALLS_PER_RUN = MAX_CALLS
    budget = Budget()
    all_state = load("data/lang/state.json", {})
    done = failed = 0
    for lang in langs.NEW:
        state = all_state.setdefault(lang, {})
        fails = state.setdefault("_fails", {})
        for stage in ("ui", "content"):
            jobs = []
            if stage == "ui":
                fill_ui(lang, state, budget, jobs)
            elif ui_ready(lang):
                fix_ui(lang)
                for fn in (fill_extras, fill_first):
                    try:
                        fn(lang, state, budget, jobs)
                    except Exception as e:
                        print("lang fill: could not plan", fn.__name__, repr(e)[:120])
                for kind in ("pages", "words", "guides", "flashcards"):
                    try:
                        fill_items(kind, lang, state, budget, jobs)
                    except Exception as e:
                        print("lang fill: could not plan", kind, repr(e)[:120])
            else:
                print(f"lang fill: {lang} waits for its interface words, content comes in the next run")
            jobs = [(k, fn) for k, fn in jobs if not (fails.get(k, {}).get("day") == today() and fails[k].get("n", 0) >= 3)]

            def work(job):
                k, fn = job
                if not FAKE and not budget.can_call():
                    return k, "later"
                try:
                    fn()
                    return k, ""
                except Exception as e:
                    return k, repr(e)[:160]
            with ThreadPoolExecutor(max_workers=1 if FAKE else WORKERS) as ex:
                for k, err in ex.map(work, jobs):
                    if err == "later":
                        continue
                    if err:
                        failed += 1
                        f = fails.get(k, {})
                        fails[k] = {"day": today(), "n": (f.get("n", 0) if f.get("day") == today() else 0) + 1, "why": err}
                        print("lang fill: not done", lang, k, "->", err)
                    else:
                        done += 1
                        fails.pop(k, None)
            save("data/lang/state.json", all_state)
    print(f"lang fill: {done} texts translated, {failed} to try again, {budget.calls} calls"
          + ("" if FAKE else f", about ${budget.spent():.2f} this month for all robots"))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("lang fill: failed, site untouched:", repr(e))
