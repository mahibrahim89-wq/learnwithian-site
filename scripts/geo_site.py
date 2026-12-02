"""Site-wide GEO helpers (Mahmoud, 1 Dec 2026: "ابدأ انت بتنفيذ الخطه"). Runs last in the site robots.

1. About page in English, Spanish and Portuguese (/about.html, /es/sobre.html, /pt/sobre.html):
   who Learn with Ian is, for whom, what is free, where to find it, with Organization data that
   ties the site, YouTube and Pinterest together. Linked from the existing words "Learn with Ian"
   in the footer of every page (no new sections).
2. Organization data on the home pages also names Pinterest (sameAs).
3. llms.txt gets the activity pages, word lists, guides and the about page (between markers),
   and llms-full.txt holds the plain text of every main page, for AI assistants to read at once.
Never stops the site. Off switch: data/PAUSE_GEO_SITE.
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
ABOUT = {l: langs.about_path(l) for l in langs.ALL}
LIVE = ["en", "es", "pt"]  # main() adds each translated language that is ready
YT = "https://www.youtube.com/@LearnWithIanKids"
PIN = "https://www.pinterest.com/mahibrahim89/"
SAME = [YT, PIN]
T = {
    "en": dict(home="Home", crumb="About", title="About Learn with Ian: Free English Cartoons for Ages 2 to 6",
               desc="Learn with Ian makes free English learning cartoons, activities and printables for toddlers and preschoolers, ages 2 to 6, in English, Spanish and Portuguese.",
               h1="About Learn with Ian",
               lead="Learn with Ian is a free cartoon series that teaches first English words to children ages 2 to 6. Baby Ian, Mama and Papa explore one simple idea in each short episode, like colors, shapes, numbers, animals, plants, food or the seasons.",
               boxes=[("What is free", ["Every episode on YouTube.", "Printable games for every episode (story cards, a puzzle and a memory game).", "A lesson plan for every episode, for preschool teachers.", "Activity pages with easy 15-minute games, and a list of the first 100 English words."]),
                      ("Who it is for", ["Parents of toddlers and preschoolers, ages 2 to 6.", "Preschool and kindergarten teachers, and church nurseries.", "Families who speak Spanish or Portuguese at home: the pages are in all three languages, the cartoons stay in simple English."]),
                      ("How the episodes teach", ["One new idea per episode, with a few new words.", "Each new word is said clearly, then Ian says it back, so children can copy him.", "Calm music, no ads on the website, and the videos are Made for Kids on YouTube."]),
                      ("Where to find us", [f'YouTube: <a href="{YT}">@LearnWithIanKids</a>', f'Pinterest: <a href="{PIN}">free activities and word cards</a>', 'Email: hello@learnwithian.com'])]),
    "es": dict(home="Inicio", crumb="Sobre nosotros", title="Sobre Learn with Ian: dibujos animados gratis en inglés para niños de 2 a 6 años",
               desc="Learn with Ian hace dibujos animados, actividades e imprimibles gratis para aprender inglés, para niños de 2 a 6 años, con páginas en inglés, español y portugués.",
               h1="Sobre Learn with Ian",
               lead="Learn with Ian es una serie gratis de dibujos animados que enseña las primeras palabras en inglés a niños de 2 a 6 años. El bebé Ian, mamá y papá exploran una idea sencilla en cada episodio corto, como los colores, las formas, los números, los animales, las plantas, la comida o las estaciones.",
               boxes=[("Qué es gratis", ["Todos los episodios en YouTube.", "Juegos para imprimir de cada episodio (tarjetas de la historia, un rompecabezas y un juego de memoria).", "Un plan de clase para cada episodio, para maestras de preescolar.", "Páginas de actividades con juegos fáciles de 15 minutos y una lista de las primeras 100 palabras en inglés."]),
                      ("Para quién es", ["Madres y padres de niños de 2 a 6 años.", "Maestras de preescolar y jardín de infantes.", "Familias que hablan español en casa: las páginas están en español y los dibujos animados en inglés sencillo."]),
                      ("Cómo enseñan los episodios", ["Una idea nueva por episodio, con pocas palabras nuevas.", "Cada palabra nueva se dice claro y luego Ian la repite, para que los niños lo imiten.", "Música tranquila, sin anuncios en la web, y videos Made for Kids en YouTube."]),
                      ("Dónde encontrarnos", [f'YouTube: <a href="{YT}">@LearnWithIanKids</a>', f'Pinterest: <a href="{PIN}">actividades y tarjetas de palabras gratis</a>', 'Correo: hello@learnwithian.com'])]),
    "pt": dict(home="Início", crumb="Sobre nós", title="Sobre o Learn with Ian: desenhos animados grátis em inglês para crianças de 2 a 6 anos",
               desc="O Learn with Ian faz desenhos animados, atividades e materiais para imprimir grátis para aprender inglês, para crianças de 2 a 6 anos, com páginas em inglês, espanhol e português.",
               h1="Sobre o Learn with Ian",
               lead="O Learn with Ian é uma série grátis de desenhos animados que ensina as primeiras palavras em inglês para crianças de 2 a 6 anos. O bebê Ian, a mamãe e o papai exploram uma ideia simples em cada episódio curto, como cores, formas, números, animais, plantas, comida ou as estações.",
               boxes=[("O que é grátis", ["Todos os episódios no YouTube.", "Jogos para imprimir de cada episódio (cartões da história, um quebra-cabeça e um jogo da memória).", "Um plano de aula para cada episódio, para professoras da educação infantil.", "Páginas de atividades com brincadeiras fáceis de 15 minutos e uma lista das primeiras 100 palavras em inglês."]),
                      ("Para quem é", ["Mães e pais de crianças de 2 a 6 anos.", "Professoras da educação infantil.", "Famílias que falam português em casa: as páginas estão em português e os desenhos animados em inglês simples."]),
                      ("Como os episódios ensinam", ["Uma ideia nova por episódio, com poucas palavras novas.", "Cada palavra nova é dita com clareza e depois o Ian repete, para as crianças imitarem.", "Música calma, sem anúncios no site, e vídeos Made for Kids no YouTube."]),
                      ("Onde nos encontrar", [f'YouTube: <a href="{YT}">@LearnWithIanKids</a>', f'Pinterest: <a href="{PIN}">atividades e cartões de palavras grátis</a>', 'E-mail: hello@learnwithian.com'])]),
}


T = langs.ui("geo_site", T)


def rd(p):
    return (ROOT / p).read_text(encoding="utf-8")


def esc(s):
    return html.escape(s, quote=True)


def write(p, text):
    p = ROOT / p
    if not p.exists() or p.read_text(encoding="utf-8") != text:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return 1
    return 0


def base_page(lang):
    for f in sorted((ROOT / PREFIX[lang] / "play").glob("*.html")):
        if f.name != "index.html":
            return f.read_text(encoding="utf-8")
    return None


def about(lang):
    t = T[lang]
    base = base_page(lang)
    head, rest = base.split("<main", 1)
    after = rest.split("</main>", 1)[1]
    me = SITE + ABOUT[lang]
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(t['title'])}</title>", head, flags=re.S)
    for k, v in (('name="description"', t["desc"]), ('property="og:description"', t["desc"]), ('property="og:title"', t["title"]), ('property="og:url"', me)):
        head = re.sub(rf'<meta {k}[^>]*>', f'<meta {k} content="{esc(v)}">', head)
    head = re.sub(r'<link rel="canonical"[^>]*>', f'<link rel="canonical" href="{me}">', head)
    head = re.sub(r'<link rel="alternate" hreflang[^>]*>\s*', "", head)
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{ABOUT[l]}">' for l in LIVE) + f'<link rel="alternate" hreflang="x-default" href="{SITE}{ABOUT["en"]}">'
    head = head.replace("</head>", alts + "</head>", 1)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", head, flags=re.S)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Organization", "@id": SITE + "/#org", "name": "Learn with Ian", "url": SITE + "/", "email": "hello@learnwithian.com",
         "sameAs": SAME, "description": T["en"]["lead"],
         "knowsAbout": ["English for toddlers", "preschool English", "first English words", "early childhood education"]},
        {"@type": "AboutPage", "name": t["h1"], "url": me, "inLanguage": lang, "about": {"@id": SITE + "/#org"}}]}
    head += f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    bar = '<!--X:LANG--><div class="langbar noprint"><span aria-hidden="true">🌎</span> ' + " · ".join(
        f"<b>{LABEL[l]}</b>" if l == lang else f'<a href="{ABOUT[l]}" hreflang="{l}" lang="{l}">{LABEL[l]}</a>' for l in LIVE) + "</div><!--/X:LANG-->"
    head = re.sub(r"<!--X:LANG-->.*?<!--/X:LANG-->", lambda m: bar, head, flags=re.S).replace(' aria-current="page"', "")
    boxes = "".join(f'<section class="sbox"><h2>{esc(h)}</h2><ul>' + "".join(f"<li>{x}</li>" for x in xs) + "</ul></section>\n  " for h, xs in t["boxes"])
    main = f'''<main class="wrap xpage">
  <p class="crumbs"><a href="/{PREFIX[lang]}">{t["home"]}</a> › {t["crumb"]}</p>
  <h1>{esc(t["h1"])}</h1>
  <p class="lead">{esc(t["lead"])}</p>
  {boxes}
</main>'''
    return head + main + after


def footers_and_org():
    n = 0
    for path in ROOT.rglob("*.html"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(".") or rel.startswith("google"):
            continue
        lang = langs.lang_of(rel)
        if lang not in LIVE:
            lang = "en"
        s = path.read_text(encoding="utf-8")
        new = s
        new = re.sub(r"(©|&copy;) (\d{4}) Learn with Ian(?!</a>)", lambda m: f'{m.group(1)} {m.group(2)} <a class="wv" href="{ABOUT[lang]}">Learn with Ian</a>', new, count=1)
        new = new.replace('"sameAs":["https://www.youtube.com/@LearnWithIanKids"]', '"sameAs":' + json.dumps(SAME, separators=(",", ":")))
        if new != s:
            path.write_text(new, encoding="utf-8")
            n += 1
    return n


def main_text(p):
    s = p.read_text(encoding="utf-8")
    m = re.search(r"<main.*?</main>", s, re.S)
    if not m:
        return "", ""
    body = re.sub(r"<(script|style|iframe)[^>]*>.*?</\1>", " ", m.group(0), flags=re.S)
    body = re.sub(r"</(p|li|h1|h2|h3|tr|section)>", "\n", body)
    body = re.sub(r"<[^>]+>", " ", body)
    body = html.unescape(re.sub(r"[ \t]+", " ", body))
    body = "\n".join(x.strip() for x in body.splitlines() if x.strip())
    t = re.search(r"<title>(.*?)</title>", s, re.S)
    return (html.unescape(t.group(1)).strip() if t else p.name), body


def llms():
    pages = []
    for pat in ["index.html", "about.html", "first-100-english-words.html", "episodes.html", "free.html", "teachers.html",
                "play/*.html", "guides/*.html", "ep/*.html", "es/*.html", "es/play/*.html", "es/palabras/*.html", "es/guias/*.html",
                "pt/*.html", "pt/play/*.html", "pt/palavras/*.html", "pt/guias/*.html"] + [
                    x for l in LIVE[3:] for x in (f"{l}/*.html", f"{l}/play/*.html", f"{langs.words_dir(l)}/*.html", f"{langs.guides_dir(l)}/*.html")]:
        for p in sorted(ROOT.glob(pat)):
            if p not in pages:
                pages.append(p)
    names = ["English"] + [langs.CFG[l]["short"] for l in LIVE[1:]]
    kinds = "|".join(sorted({"play", "guides", "guias", "palabras", "palavras"} | {langs.CFG[l][k] for l in LIVE[3:] for k in ("words", "guides")}))
    pre = "|".join(l + "/" for l in LIVE[1:])
    full = ["# Learn with Ian: full text of the website", "",
            "> Free English learning cartoons, activities and printables for children ages 2 to 6. Pages in "
            + ", ".join(names[:-1]) + " and " + names[-1] + ".", ""]
    extra = ["<!-- geo_site -->", "", "## Free activities and word lists"]
    for p in pages:
        title, body = main_text(p)
        if not body:
            continue
        url = SITE + "/" + p.relative_to(ROOT).as_posix().replace("index.html", "")
        full += [f"## {title}", f"URL: {url}", "", body, ""]
        rel = p.relative_to(ROOT).as_posix()
        if re.match(rf"({pre})?({kinds})/[^/]+\.html$|first-100|about|sobre", rel) and not rel.endswith("index.html"):
            extra.append(f"- [{title}]({url})")
    extra += ["", f"- Full text of the site: {SITE}/llms-full.txt", "<!-- /geo_site -->", ""]
    write("llms-full.txt", "\n".join(full))
    s = rd("llms.txt") if (ROOT / "llms.txt").exists() else ""
    s = re.sub(r"<!-- geo_site -->.*?<!-- /geo_site -->\n?", "", s, flags=re.S).rstrip("\n") + "\n\n" + "\n".join(extra)
    write("llms.txt", s)
    return len(pages)


def sitemap():
    sm = ROOT / "sitemap.xml"
    if not sm.exists():
        return
    t = sm.read_text()
    add = "".join(f"  <url><loc>{SITE}{u}</loc><priority>0.5</priority></url>\n" for u in (ABOUT[l] for l in LIVE) if f"<loc>{SITE}{u}</loc>" not in t)
    if add:
        sm.write_text(t.replace("</urlset>", add + "</urlset>"))


def main():
    if (ROOT / "data" / "PAUSE_GEO_SITE").exists():
        print("geo site: paused")
        return
    for l in langs.SHOWN:  # a translated language joins when its texts and a base page are there
        if l in T and base_page(l):
            try:
                about(l)
                LIVE.append(l)
            except Exception as e:
                print("geo site: not built in", l, repr(e)[:120])
    a = sum(write(ABOUT[l].lstrip("/"), about(l)) for l in LIVE)
    sitemap()
    f = footers_and_org()
    n = llms()
    print(f"geo site: about pages changed {a}, footers/org changed {f}, llms-full has {n} pages")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("geo site: failed, site untouched:", repr(e))
