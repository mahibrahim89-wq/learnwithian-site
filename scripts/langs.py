"""The languages of the site, in one place (2 Dec 2026).

English is the main language. Every language in EXTRA gets its own copy of the pages.
Spanish and Portuguese were written first (by hand and by the writer robots). Every other
language in EXTRA is filled by scripts/lang_fill.py, which translates the Spanish and English
content with Claude: to add a language, add its code to EXTRA (it needs a block in CFG).
The builders skip, page by page, whatever a language does not have yet, so a new language
appears as its content arrives and nothing else changes.

To add a language: 1) add its code to EXTRA below (its block in CFG must exist), 2) add the empty file
data/lang/HOLD_<code>, 3) let the "Daily site update" run once: lang_fill.py translates everything,
4) read the translation (data/ui/*.json, data/lang/extras.json and the new language key in data/*.json),
5) delete data/lang/HOLD_<code>: the next run builds and publishes the pages.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXTRA = ["es", "pt", "fr", "de", "it"]  # besides English, in the order of the language bar
ALL = ["en"] + EXTRA
WRITTEN = ("en", "es", "pt")  # written by the writer robots themselves, not by lang_fill
NAME = {"en": "English", "es": "Español", "pt": "Português", "fr": "Français", "it": "Italiano", "de": "Deutsch"}

# words/guides/cards: folder names; about/first: file names; age and in_english: fixed phrases the texts must use
CFG = {
    "es": dict(voice="Address the adult reader with the informal tú, as the site already does.",
               short="Spanish", english_name="Latin American Spanish", words="palabras", guides="guias", cards="tarjetas", about="sobre.html",
               first="primeras-100-palabras-en-ingles.html", age="2 a 6 años", in_english="en inglés"),
    "pt": dict(voice="Address the adult reader with você, as the site already does.",
               short="Portuguese", english_name="Brazilian Portuguese", words="palavras", guides="guias", cards="flashcards", about="sobre.html",
               first="primeiras-100-palavras-em-ingles.html", age="2 a 6 anos", in_english="em inglês"),
    "fr": dict(voice="Address the adult reader (parent or teacher) with vous, never tu. Words that an adult says to the child use tu.",
               short="French", english_name="French (France, also read in Canada, Belgium and French-speaking Africa)", words="mots", guides="guides",
               cards="cartes", about="a-propos.html", first="100-premiers-mots-en-anglais.html", age="2 à 6 ans", in_english="en anglais",
               board="fr-anglais"),  # board: the Pinterest feed of this language (pins-<board>.xml); set it once the board exists
    "it": dict(voice="Address the adult reader (parent or teacher) with the informal tu, in a warm tone. Words that an adult says to the child use tu. The age range is written \"da 2 a 6 anni\" when a preposition comes first, \"2 a 6 anni\" on its own. A lesson plan is \"piano della lezione\", never \"programma\" or \"orario\". There are no colouring pages: never write \"disegni da colorare\". Free is \"gratis\", not \"libero\".",
               short="Italian", english_name="Italian", words="parole", guides="guide", cards="flashcard", about="chi-siamo.html",
               first="prime-100-parole-in-inglese.html", age="2 a 6 anni", in_english="in inglese",
               board="it-inglese"),
    "de": dict(voice="Address the adult reader (parent or teacher) with the informal du (lowercase), in a warm tone. Words that an adult says to the child use du. Grammar: after \"von\" the age range takes the dative, \"Kinder von 2 bis 6 Jahren\". A lesson plan is \"Unterrichtsplan\", never \"Stundenplan\". There are no colouring pages: never write \"Ausmalbilder\".",
               short="German", english_name="German (Germany, Austria, Switzerland)", words="woerter", guides="ratgeber", cards="lernkarten", about="ueber-uns.html",
               first="erste-100-englische-woerter.html", age="2 bis 6 Jahre", in_english="auf Englisch",
               board="de-englisch"),
}
NEW = [l for l in EXTRA if l not in WRITTEN]  # filled by lang_fill.py
# A new language is first translated and read, and only then shown: while the file data/lang/HOLD_<code> exists,
# lang_fill.py fills the language but the builders do not make its pages. Delete the file to publish the language.
SHOWN = [l for l in NEW if not (ROOT / "data" / "lang" / f"HOLD_{l}").exists()]


def prefix(lang):
    return "" if lang == "en" else lang + "/"


def lang_of(rel):
    """Language of a page from its path inside the site ("fr/ep/x.html" -> "fr")."""
    first = rel.split("/", 1)[0]
    return first if first in EXTRA and "/" in rel else "en"


def words_dir(lang):
    return f"{lang}/{CFG[lang]['words']}"


def guides_dir(lang):
    return "guides" if lang == "en" else f"{lang}/{CFG[lang]['guides']}"


def cards_dir(lang):
    return "flashcards" if lang == "en" else f"{lang}/{CFG[lang]['cards']}"


def about_path(lang):
    return "/about.html" if lang == "en" else f"/{lang}/{CFG[lang]['about']}"


def first_path(lang):
    return "/first-100-english-words.html" if lang == "en" else f"/{lang}/{CFG[lang]['first']}"


def ui(name, table):
    """The fixed words of one builder (its T table) plus the languages lang_fill translated (data/ui/<name>.json)."""
    out = dict(table)
    p = ROOT / "data" / "ui" / f"{name}.json"
    if p.exists():
        try:
            for lang, t in json.loads(p.read_text(encoding="utf-8")).items():
                if lang in SHOWN and lang not in out:
                    out[lang] = t
        except Exception as e:
            print("langs: ui file not read:", name, repr(e))
    return out


def live(lang):
    """A language is live once its home page exists (built by extras.py from the episode texts)."""
    return lang == "en" or (ROOT / lang / "index.html").exists()


def _json(rel):
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    except Exception:
        return None


def first_ready(lang):
    """True when the first-100-words page of this language can be built (scripts/first_words.py)."""
    if lang in WRITTEN:
        return True
    groups, t = _json("data/first_words.json") or [], _json("data/ui/first_words.json") or {}
    if not any(f.name != "index.html" for f in (ROOT / lang / "play").glob("*.html")):
        return False  # the page is made from an activity page of the same language
    return bool(groups) and lang in t and all(g["name"].get(lang) and all(w.get(lang) for w in g["words"]) for g in groups)
