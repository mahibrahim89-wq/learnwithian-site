"""First 100 English words page, in English, Spanish and Portuguese (Mahmoud, 1 Dec 2026: "اوك اعملها").

Original content for AI assistants and parents: 100 first English words for ages 2 to 6 in 12 groups
(data/first_words.json), with the translation, and a link to the free Learn with Ian episode when the
word is taught in one. Made from a real activity page so it looks like the rest of the site.
Linked from the existing "Words to practice" heading on every activity page (scripts/pages.py) and
from the word list on the Spanish and Portuguese activities pages (scripts/weave.py).
Never stops the site.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://learnwithian.com"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402

PREFIX = {l: langs.prefix(l) for l in langs.ALL}
LABEL = langs.NAME
PATH = {l: langs.first_path(l) for l in langs.ALL}
LIVE = ["en", "es", "pt"]  # main() adds each translated language that is ready
HARVARD = ("Harvard Center on the Developing Child: Serve and Return", "https://developingchild.harvard.edu/science/key-concepts/serve-and-return/")
T = {
    "en": dict(
        home="Home", hub="Activities", free="FREE",
        title="First 100 English Words for Toddlers (Ages 2 to 6): Free Word List | Learn with Ian",
        desc="A free list of the first 100 English words for toddlers and preschoolers, ages 2 to 6, in 12 easy groups, with free cartoons that teach many of them.",
        h1="First 100 English words for toddlers and preschoolers",
        answer="A free list of 100 first English words for children ages 2 to 6, in 12 groups: colors, numbers, shapes, family, body, animals, food, clothes, home, nature, action words and little words. Words with ▶ are taught in a free Learn with Ian cartoon.",
        how_h="How to use the list",
        how=["Pick one group a week and say three to five words a day.",
             "Point to the real thing while you say the word, and let your child copy you. Pointing counts too.",
             "Watch the episode for a group, pause after a new word, and say it together."],
        fact="Young children learn words best through everyday back-and-forth moments, when an adult names what the child is looking at and responds to them.",
        src="Source", col_w="Word", col_tr=None, col_ep="Free cartoon",
        faq_h="Questions parents ask",
        faq=[["What are the first English words to teach a toddler?", "Start with words your child sees every day: family, body parts, food, toys, colors and little words like hello, bye, yes and no."],
             ["Can a 2-year-old learn English words if we speak another language at home?", "Yes. Young children can learn words in two languages. Keep it short and playful, and use the words with real things and pictures."],
             ["How many new words a day is enough?", "Three to five new words a day is plenty for ages 2 to 6. Repeat them in play over several days instead of adding many at once."]]),
    "es": dict(
        home="Inicio", hub="Actividades", free="GRATIS",
        title="Primeras 100 palabras en inglés para niños de 2 a 6 años: lista gratis | Learn with Ian",
        desc="Lista gratis de las primeras 100 palabras en inglés para niños de 2 a 6 años, en 12 grupos fáciles, con su significado y dibujos animados gratis que enseñan muchas de ellas.",
        h1="Primeras 100 palabras en inglés para niños",
        answer="Una lista gratis de 100 primeras palabras en inglés para niños de 2 a 6 años, en 12 grupos: colores, números, formas, familia, cuerpo, animales, comida, ropa, casa, naturaleza, acciones y palabras pequeñas. Las palabras con ▶ se enseñan en un dibujo animado gratis de Learn with Ian.",
        how_h="Cómo usar la lista",
        how=["Elige un grupo por semana y di de tres a cinco palabras al día.",
             "Señala la cosa real mientras dices la palabra y deja que tu hijo te imite. Señalar también cuenta.",
             "Mira el episodio del grupo, pausa después de cada palabra nueva y díganla juntos."],
        fact="Los niños pequeños aprenden mejor las palabras en los momentos de ida y vuelta de cada día, cuando un adulto nombra lo que el niño mira y le responde.",
        src="Fuente", col_w="En inglés", col_tr="Significa", col_ep="Dibujo animado gratis",
        faq_h="Preguntas frecuentes",
        faq=[["¿Cuáles son las primeras palabras en inglés para enseñar a un niño pequeño?", "Empieza con palabras que tu hijo ve cada día: familia, partes del cuerpo, comida, juguetes, colores y palabras pequeñas como hello, bye, yes y no."],
             ["¿Mi hijo de 2 años puede aprender inglés si en casa hablamos español?", "Sí. Los niños pequeños pueden aprender palabras en dos idiomas. Hazlo corto y como un juego, con cosas reales y dibujos."],
             ["¿Cuántas palabras nuevas por día son suficientes?", "De tres a cinco palabras nuevas al día es suficiente de 2 a 6 años. Repítelas jugando varios días en lugar de sumar muchas de una vez."]]),
    "pt": dict(
        home="Início", hub="Atividades", free="GRÁTIS",
        title="Primeiras 100 palavras em inglês para crianças de 2 a 6 anos: lista grátis | Learn with Ian",
        desc="Lista grátis das primeiras 100 palavras em inglês para crianças de 2 a 6 anos, em 12 grupos fáceis, com o significado e desenhos animados grátis que ensinam muitas delas.",
        h1="Primeiras 100 palavras em inglês para crianças",
        answer="Uma lista grátis de 100 primeiras palavras em inglês para crianças de 2 a 6 anos, em 12 grupos: cores, números, formas, família, corpo, animais, comida, roupas, casa, natureza, ações e palavras pequenas. As palavras com ▶ são ensinadas em um desenho animado grátis do Learn with Ian.",
        how_h="Como usar a lista",
        how=["Escolha um grupo por semana e diga de três a cinco palavras por dia.",
             "Aponte para a coisa real enquanto diz a palavra e deixe seu filho imitar. Apontar também vale.",
             "Assista ao episódio do grupo, pause depois de cada palavra nova e digam juntos."],
        fact="As crianças pequenas aprendem melhor as palavras nos momentos de vai e vem do dia a dia, quando um adulto nomeia o que a criança está olhando e responde a ela.",
        src="Fonte", col_w="Em inglês", col_tr="Significa", col_ep="Desenho animado grátis",
        faq_h="Perguntas frequentes",
        faq=[["Quais são as primeiras palavras em inglês para ensinar a uma criança pequena?", "Comece com palavras que seu filho vê todo dia: família, partes do corpo, comida, brinquedos, cores e palavras pequenas como hello, bye, yes e no."],
             ["Meu filho de 2 anos pode aprender inglês se em casa falamos português?", "Sim. Crianças pequenas conseguem aprender palavras em duas línguas. Faça de forma curta e brincando, com coisas reais e figuras."],
             ["Quantas palavras novas por dia são suficientes?", "De três a cinco palavras novas por dia é bastante de 2 a 6 anos. Repita brincando por vários dias em vez de juntar muitas de uma vez."]]),
}


T = langs.ui("first_words", T)


def esc(s):
    return html.escape(html.unescape(s), quote=True)


def clean(w):
    w = html.unescape(re.sub(r"<[^>]+>", "", w)).split("·")[0]
    return w.strip().lower()


def episode_words():
    """English word -> (episode slug, episode title), from the live activity and word pages."""
    m = {}
    try:
        for tp in json.loads((ROOT / "data" / "pages.json").read_text(encoding="utf-8")):
            for w in tp["en"].get("words", []):
                m.setdefault(clean(w), (tp["episode"], tp["ep_title"]))
    except Exception:
        pass
    try:
        for e in json.loads((ROOT / "data" / "words.json").read_text(encoding="utf-8")):
            title = e.get("ep_title") or e["episode"].replace("-", " ").title()
            for w in e["es"]["words"]:
                m.setdefault(clean(w["en"]), (e["episode"], title))
    except Exception:
        pass
    return {k: v for k, v in m.items() if (ROOT / "ep" / f"{v[0]}.html").exists()}


def ep_title(slug, fallback):
    try:
        s = (ROOT / "ep" / f"{slug}.html").read_text(encoding="utf-8")
        h = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        if h:
            return html.unescape(re.sub(r"<[^>]+>", "", h.group(1))).split(":")[-1].strip()
    except Exception:
        pass
    return fallback


def general_guides(lang):
    """Guides with no episode (scripts/guides.py), linked from this page."""
    try:
        gs = json.loads((ROOT / "data" / "guides.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    gdir = langs.guides_dir(lang)
    return "".join(f'<li><a href="/{gdir}/{g[lang]["slug"]}.html">{esc(g[lang]["h1"])}</a></li>'
                   for g in gs if not g.get("episode") and isinstance(g.get(lang), dict) and (ROOT / gdir / (g[lang]["slug"] + ".html")).exists())


def flashcard_links(lang):
    """Free printable flashcard sets (scripts/flashcards.py), linked from this page."""
    try:
        sets = json.loads((ROOT / "data" / "flashcards.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    fdir = langs.cards_dir(lang)
    return "".join(f'<li><a href="/{fdir}/{x[lang]["slug"]}.html">{esc(x[lang]["h1"])}</a></li>'
                   for x in sets if isinstance(x.get(lang), dict) and (ROOT / "dl" / (x[lang]["file"] + ".pdf")).exists())


def build(lang, groups, epw, base):
    t = T[lang]
    head, rest = base.split("<main", 1)
    after = rest.split("</main>", 1)[1]
    me = SITE + PATH[lang]
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(t['title'])}</title>", head, flags=re.S)
    head = re.sub(r'<meta name="description"[^>]*>', f'<meta name="description" content="{esc(t["desc"])}">', head)
    head = re.sub(r'<link rel="canonical"[^>]*>', f'<link rel="canonical" href="{me}">', head)
    head = re.sub(r'<meta property="og:url"[^>]*>', f'<meta property="og:url" content="{me}">', head)
    head = re.sub(r'<meta property="og:title"[^>]*>', f'<meta property="og:title" content="{esc(t["title"])}">', head)
    head = re.sub(r'<meta property="og:description"[^>]*>', f'<meta property="og:description" content="{esc(t["desc"])}">', head)
    head = re.sub(r'<link rel="alternate" hreflang[^>]*>\s*', "", head)
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{PATH[l]}">' for l in LIVE)
    alts += f'<link rel="alternate" hreflang="x-default" href="{SITE}{PATH["en"]}">'
    head = head.replace("</head>", alts + "</head>", 1)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", head, flags=re.S)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "LearningResource", "name": t["h1"], "description": t["desc"], "inLanguage": lang,
         "educationalLevel": "Preschool", "typicalAgeRange": "2-6", "isAccessibleForFree": True, "url": me,
         "teaches": "First English vocabulary", "provider": {"@type": "Organization", "name": "Learn with Ian", "url": SITE + "/"}},
        {"@type": "FAQPage", "inLanguage": lang, "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in t["faq"]]}]}
    head += f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    bar = '<!--X:LANG--><div class="langbar noprint"><span aria-hidden="true">🌎</span> ' + " · ".join(
        f"<b>{LABEL[l]}</b>" if l == lang else f'<a href="{PATH[l]}" hreflang="{l}" lang="{l}">{LABEL[l]}</a>'
        for l in LIVE) + "</div><!--/X:LANG-->"
    head = re.sub(r"<!--X:LANG-->.*?<!--/X:LANG-->", lambda m: bar, head, flags=re.S)
    head = head.replace(' aria-current="page"', "")
    rows_css = ("<style>.fw{width:100%;border-collapse:collapse;margin-top:6px}.fw td,.fw th{text-align:left;padding:6px 8px;"
                "border-bottom:1px solid rgba(0,0,0,.08);vertical-align:top}.fw th{font-size:.85em;opacity:.7}"
                ".fw td:first-child{font-weight:700}</style>")
    head = head.replace("</head>", rows_css + "</head>", 1)
    boxes = ""
    for g in groups:
        rows = ""
        for w in g["words"]:
            ep = epw.get(w["en"])
            ep_pre = PREFIX[lang] if ep and (ROOT / PREFIX[lang] / "ep" / f"{ep[0]}.html").exists() else ""
            link = f'<a href="/{ep_pre}ep/{ep[0]}.html">▶ {esc(ep_title(ep[0], ep[1]))}</a>' if ep else ""
            tr = f"<td>{esc(w[lang])}</td>" if lang != "en" else ""
            rows += f"<tr><td>{esc(w['en'])}</td>{tr}<td>{link}</td></tr>"
        th_tr = f"<th>{t['col_tr']}</th>" if lang != "en" else ""
        boxes += (f'<section class="sbox"><h2>{esc(g["name"][lang])} ({len(g["words"])})</h2>'
                  f'<table class="fw"><tr><th>{t["col_w"]}</th>{th_tr}<th>{t["col_ep"]}</th></tr>{rows}</table></section>\n  ')
    sm = re.search(r'<section class="signup noprint">.*?</section>', base, re.S)
    faq = "".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in t["faq"])
    main = f'''<main class="wrap xpage">
  <p class="crumbs"><a href="/{PREFIX[lang]}">{t["home"]}</a> › <a href="/{PREFIX[lang]}play/">{t["hub"]}</a> › 100</p>
  <span class="badge-free">{t["free"]}</span>
  <h1>{esc(t["h1"])}</h1>
  <p class="lead">{esc(t["answer"])}</p>
  <p style="margin-top:8px">{esc(t["fact"])} ({t["src"]}: <a href="{HARVARD[1]}" rel="noopener">{esc(HARVARD[0])}</a>)</p>
  <section class="sbox"><h2>{t["how_h"]}</h2><ul>{"".join(f"<li>{esc(x)}</li>" for x in t["how"])}{flashcard_links(lang)}{general_guides(lang)}</ul></section>
  {boxes}<section class="sbox"><h2>{t["faq_h"]}</h2>{faq}</section>
  {sm.group(0) if sm else ""}
</main>'''
    return head + main + after


def main():
    groups = json.loads((ROOT / "data" / "first_words.json").read_text(encoding="utf-8"))
    n = sum(len(g["words"]) for g in groups)
    if n != 100:
        print("first words: list must have 100 words, has", n)
        return
    topics = json.loads((ROOT / "data" / "pages.json").read_text(encoding="utf-8"))
    epw = episode_words()
    sm = ROOT / "sitemap.xml"
    smt = sm.read_text() if sm.exists() else ""
    bases = {}
    for lang in PREFIX:
        for tp in topics:
            f = ROOT / PREFIX[lang] / "play" / ((tp.get(lang) or {}).get("slug", "-") + ".html")
            if f.exists():
                bases[lang] = f.read_text(encoding="utf-8")
                break
    for lang in langs.SHOWN:  # a translated language joins when its words, its texts and a base page are all there
        if lang in bases and langs.first_ready(lang):
            try:
                build(lang, groups, epw, bases[lang])
                LIVE.append(lang)
            except Exception as e:
                print("first words: not built in", lang, repr(e)[:120])
    for lang in LIVE:
        base = bases.get(lang)
        if not base:
            print("first words: no base page for", lang)
            continue
        page = build(lang, groups, epw, base)
        out = ROOT / PATH[lang].lstrip("/")
        if not out.exists() or out.read_text(encoding="utf-8") != page:
            out.write_text(page, encoding="utf-8")
        u = SITE + PATH[lang]
        if smt and f"<loc>{u}</loc>" not in smt:
            smt = smt.replace("</urlset>", f"  <url><loc>{u}</loc><priority>0.8</priority></url>\n</urlset>")
    if smt:
        sm.write_text(smt)
    print(f"first words: built {len(LIVE)} pages, {sum(1 for g in groups for w in g['words'] if w['en'] in epw)} words linked to episodes")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("first words: failed, site untouched:", repr(e))
