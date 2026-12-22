"""The Weaver: ties the free activity pages into the rest of the site with plain text links.

Google gives little weight to a page that no other page links to. This script runs after
pages.py and adds only small text links, never a new box or section:
  1. One "all activities" page per language: play/, es/play/ and pt/play/ (index.html).
  2. Activity page: the small line above the title becomes Home > Activities > Topic,
     where "Activities" opens the list page and the topic opens the episode page.
  3. Episode page: the "Play at home" list gets one extra bullet per activity (3 at most).
  4. Footer of every page: one word, "Activities", next to "YouTube".
  5. The list pages go into sitemap.xml.
  6. Check: every page in the sitemap must be reachable from the home page by following
     links, and no internal link may be broken. The result goes to data/weave_report.json (the Guardian reads it).
Safe to run many times. Pause file: data/PAUSE_WEAVER. Never stops the site update.
"""
import datetime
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
MAIN = ("en", "es", "pt")
LIVE = list(MAIN)  # main() adds each translated language that has activity pages
MAX_PER_EPISODE = 3
T = {
    "en": dict(home="Home", hub="Activities", free="FREE", tips="Play at home",
               title="Free Activities for Toddlers and Preschoolers: Easy Games to Play at Home | Learn with Ian",
               h1="Free activities for toddlers and preschoolers",
               desc="Free step-by-step activities and games for children ages 2 to 6, each with a short cartoon and free printable games: colors, shapes, numbers, seasons and more.",
               lead="Easy games to play at home or in class, for ages 2 to 6. Each one takes about 15 minutes, uses things you already have, and comes with a short cartoon and free printable games."),
    "es": dict(home="Inicio", hub="Actividades", free="GRATIS", tips="Juegos para casa",
               title="Actividades gratis en inglés para niños de 2 a 6 años: juegos para casa | Learn with Ian",
               h1="Actividades gratis en inglés para niños",
               desc="Actividades y juegos gratis, paso a paso, para que los niños de 2 a 6 años aprendan inglés: colores, formas, números y más, con un dibujo animado corto y juegos imprimibles.",
               lead="Juegos fáciles para hacer en casa o en clase, para niños de 2 a 6 años. Cada uno dura unos 15 minutos, usa cosas que ya tienes y viene con un dibujo animado corto en inglés y juegos imprimibles gratis."),
    "pt": dict(home="Início", hub="Atividades", free="GRÁTIS", tips="Brincadeiras para casa",
               title="Atividades grátis em inglês para crianças de 2 a 6 anos: brincadeiras para casa | Learn with Ian",
               h1="Atividades grátis em inglês para crianças",
               desc="Atividades e brincadeiras grátis, passo a passo, para crianças de 2 a 6 anos aprenderem inglês: cores, formas, números e mais, com um desenho animado curto e jogos para imprimir.",
               lead="Brincadeiras fáceis para fazer em casa ou na sala de aula, para crianças de 2 a 6 anos. Cada uma leva uns 15 minutos, usa coisas que você já tem e vem com um desenho animado curto em inglês e jogos para imprimir grátis."),
}
YT = '<a href="https://www.youtube.com/@LearnWithIanKids">YouTube</a>'
WORDS_DIR = {l: langs.words_dir(l) for l in langs.EXTRA}
FW_LI = {"es": '<li><a href="/es/primeras-100-palabras-en-ingles.html">Primeras 100 palabras en inglés para niños</a></li>', "pt": '<li><a href="/pt/primeiras-100-palavras-em-ingles.html">Primeiras 100 palavras em inglês para crianças</a></li>'}  # first_words.py
WORDS_H = {"es": "Palabras en inglés", "pt": "Palavras em inglês"}
T = langs.ui("weave", T)
for _l in langs.SHOWN:  # the translated languages: the same words, from the files lang_fill.py wrote
    _fw = (langs._json("data/ui/first_words.json") or {}).get(_l) or {}
    if _l in T and T[_l].get("words_h"):
        WORDS_H[_l] = T[_l]["words_h"]
    if _fw.get("h1") and langs.first_ready(_l):
        FW_LI[_l] = f'<li><a href="{langs.first_path(_l)}">{html.escape(_fw["h1"])}</a></li>'


def esc(s):
    return html.escape(html.unescape(s), quote=True)


def today():
    return (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=4)).date().isoformat()


def hub_path(lang):
    return f"/{PREFIX[lang]}play/"


def play_path(lang, topic):
    return f"/{PREFIX[lang]}play/{topic[lang]['slug']}.html"


def write(path, text):
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
        return True
    return False


def live_topics():
    data = ROOT / "data" / "pages.json"
    if not data.exists():
        return []
    now, out = today(), []
    for tp in json.loads(data.read_text(encoding="utf-8")):
        if tp.get("live_from", "9999") > now:
            continue
        if all((ROOT / PREFIX[l] / "play" / (tp[l]["slug"] + ".html")).exists() for l in MAIN):
            out.append(tp)
    return out


def word_pages(lang):
    """Live word pages of this language (scripts/words.py): [(episode, path, h1)]."""
    p = ROOT / "data" / "words.json"
    if lang not in WORDS_DIR or lang not in WORDS_H or not p.exists():
        return []
    out = []
    for e in json.loads(p.read_text(encoding="utf-8")):
        if not isinstance(e.get(lang), dict):
            continue
        f = ROOT / WORDS_DIR[lang] / (e[lang]["slug"] + ".html")
        if f.exists():
            out.append((e["episode"], f"/{WORDS_DIR[lang]}/{e[lang]['slug']}.html", e[lang]["h1"]))
    return out


def guides_for():
    """Guides (scripts/guides.py) that are built, for the topic lists."""
    try:
        gs = json.loads((ROOT / "data" / "guides.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    return [g for g in gs if (ROOT / "guides" / (g["en"]["slug"] + ".html")).exists()]


# The 16 topics of the lesson plans, in every language of the site (list page, 22 Dec 2026)
GROUPS = {
 "en": {
  "Animals": "Animals",
  "Art": "Art",
  "Colors": "Colors",
  "Feelings": "Feelings",
  "Food": "Food",
  "Health": "Health",
  "Holidays": "Holidays",
  "Music": "Music",
  "Numbers": "Numbers",
  "Outdoors": "Outdoors",
  "Plants": "Plants",
  "Routines": "Routines",
  "Shapes": "Shapes",
  "Toys": "Toys",
  "Vehicles": "Vehicles",
  "Weather": "Weather"
 },
 "es": {
  "Animals": "Animales",
  "Art": "Dibujo",
  "Colors": "Colores",
  "Feelings": "Emociones",
  "Food": "Comida",
  "Health": "Salud",
  "Holidays": "Fiestas",
  "Music": "Música",
  "Numbers": "Números",
  "Outdoors": "Al aire libre",
  "Plants": "Plantas",
  "Routines": "Rutinas",
  "Shapes": "Formas",
  "Toys": "Juguetes",
  "Vehicles": "Vehículos",
  "Weather": "El tiempo"
 },
 "pt": {
  "Animals": "Animais",
  "Art": "Desenho",
  "Colors": "Cores",
  "Feelings": "Emoções",
  "Food": "Comida",
  "Health": "Saúde",
  "Holidays": "Festas",
  "Music": "Música",
  "Numbers": "Números",
  "Outdoors": "Ao ar livre",
  "Plants": "Plantas",
  "Routines": "Rotinas",
  "Shapes": "Formas",
  "Toys": "Brinquedos",
  "Vehicles": "Veículos",
  "Weather": "O tempo"
 },
 "fr": {
  "Animals": "Animaux",
  "Art": "Dessin",
  "Colors": "Couleurs",
  "Feelings": "Émotions",
  "Food": "Nourriture",
  "Health": "Santé",
  "Holidays": "Fêtes",
  "Music": "Musique",
  "Numbers": "Nombres",
  "Outdoors": "En plein air",
  "Plants": "Plantes",
  "Routines": "Routines",
  "Shapes": "Formes",
  "Toys": "Jouets",
  "Vehicles": "Véhicules",
  "Weather": "Météo"
 },
 "de": {
  "Animals": "Tiere",
  "Art": "Malen",
  "Colors": "Farben",
  "Feelings": "Gefühle",
  "Food": "Essen",
  "Health": "Gesundheit",
  "Holidays": "Feste",
  "Music": "Musik",
  "Numbers": "Zahlen",
  "Outdoors": "Draußen",
  "Plants": "Pflanzen",
  "Routines": "Alltag",
  "Shapes": "Formen",
  "Toys": "Spielzeug",
  "Vehicles": "Fahrzeuge",
  "Weather": "Wetter"
 },
 "it": {
  "Animals": "Animali",
  "Art": "Disegno",
  "Colors": "Colori",
  "Feelings": "Emozioni",
  "Food": "Cibo",
  "Health": "Salute",
  "Holidays": "Feste",
  "Music": "Musica",
  "Numbers": "Numeri",
  "Outdoors": "All'aperto",
  "Plants": "Piante",
  "Routines": "Routine",
  "Shapes": "Forme",
  "Toys": "Giocattoli",
  "Vehicles": "Veicoli",
  "Weather": "Il tempo"
 }
}
QUESTIONS = {"en": "Questions parents ask", "es": "Preguntas de los padres", "pt": "Perguntas dos pais", "fr": "Questions de parents", "de": "Fragen von Eltern", "it": "Domande dei genitori"}
HUB_CSS = """<!--X:HUBCSS--><style>
.hub { background: #fff; border: 2px solid var(--line); border-radius: 18px; margin-top: 10px; padding: 0 18px; }
.hub > summary { cursor: pointer; font-family: var(--display); font-weight: 800; font-size: 21px; min-height: 58px; padding: 8px 0; display: flex; align-items: center; justify-content: space-between; gap: 12px; list-style: none; }
.hub > summary::-webkit-details-marker { display: none; }
.hub > summary span { margin-left: auto; font-family: var(--body, inherit); font-weight: 400; font-size: 15px; color: var(--ink-soft); }
.hub > summary::after { content: "+"; font-size: 26px; line-height: 1; }
.hub[open] > summary::after { content: "\\2212"; }
.lead + .hub { margin-top: 22px; }
.hub ul { list-style: none; margin: 0 0 14px; padding: 0; }
.hub li a { display: block; padding: 10px 0; border-top: 2px solid var(--line); color: var(--ink); font-weight: 700; text-decoration: none; }
.hub li a:hover { text-decoration: underline; }
</style><!--/X:HUBCSS-->"""


# Activities made from a long mix of episodes: a mix has no lesson plan of its own
MIX = {"teddy-bear-hospital-activity-for-preschoolers": "Health", "daily-routines-activities-for-kids": "Routines",
       "cleaning-up-vocabulary-activity-for-toddlers": "Routines"}


def lesson_topics():
    """YouTube id -> topic of its lesson plan."""
    import lessons
    try:
        return {l["youtube_id"]: l["topic"] for l in lessons.parse((ROOT / "data" / "lessons.csv").read_text(encoding="utf-8"))}
    except Exception:
        return {}


def hub_boxes(lang, topics):
    """Closed boxes: one per topic, then the word lists, then the questions parents ask (guides)."""
    names, by, groups = GROUPS.get(lang) or GROUPS["en"], lesson_topics(), {}
    for tp in topics:
        k = by.get(tp["ytid"]) or MIX.get(tp["id"])
        groups.setdefault(names.get(k) or tp[lang]["topic"], []).append((play_path(lang, tp), tp[lang]["h1"]))
    gdir, eps = langs.guides_dir(lang), {tp["episode"] for tp in topics}
    gds = [(f"/{gdir}/{g[lang]['slug']}.html", g[lang]["h1"]) for g in guides_for()
           if isinstance(g.get(lang), dict) and g.get("episode") in eps and (ROOT / gdir / (g[lang]["slug"] + ".html")).exists()]

    def box(name, links, first=""):
        li = first + "".join(f'<li><a href="{path}">{esc(h1)}</a></li>' for path, h1 in links)
        return f'<details class="hub"><summary>{esc(name)}<span>{li.count("<li>")}</span></summary><ul>{li}</ul></details>\n  '
    out = "".join(box(n, groups[n]) for n in sorted(groups))
    words = [(path, h1) for _, path, h1 in word_pages(lang)]
    if words:
        out += box(WORDS_H[lang], words, FW_LI.get(lang, ""))
    if gds:
        out += box(QUESTIONS.get(lang) or QUESTIONS["en"], gds)
    return out


def build_hub(lang, topics):
    """The list page, made from a real activity page so it looks like the rest of the site."""
    t = T[lang]
    base = (ROOT / PREFIX[lang] / "play" / (topics[0][lang]["slug"] + ".html")).read_text(encoding="utf-8")
    head, rest = base.split("<main", 1)
    after = rest.split("</main>", 1)[1]
    me = SITE + hub_path(lang)
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(t['title'])}</title>", head, flags=re.S)
    head = re.sub(r'<meta name="description"[^>]*>', f'<meta name="description" content="{esc(t["desc"])}">', head)
    head = re.sub(r'<link rel="canonical"[^>]*>', f'<link rel="canonical" href="{me}">', head)
    head = re.sub(r'<meta property="og:url"[^>]*>', f'<meta property="og:url" content="{me}">', head)
    head = re.sub(r'<meta property="og:title"[^>]*>', f'<meta property="og:title" content="{esc(t["title"])}">', head)
    head = re.sub(r'<meta property="og:description"[^>]*>', f'<meta property="og:description" content="{esc(t["desc"])}">', head)
    head = re.sub(r'<link rel="alternate" hreflang[^>]*>\s*', "", head)
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{hub_path(l)}">' for l in LIVE)
    alts += f'<link rel="alternate" hreflang="x-default" href="{SITE}{hub_path("en")}">'
    head = head.replace("</head>", alts + "</head>", 1)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", head, flags=re.S)
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": t["h1"], "description": t["desc"],
          "inLanguage": lang, "url": me, "isAccessibleForFree": True,
          "mainEntity": {"@type": "ItemList", "itemListElement": [
              {"@type": "ListItem", "position": i + 1, "name": tp[lang]["h1"], "url": SITE + play_path(lang, tp)}
              for i, tp in enumerate(topics)]}}
    head += f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    bar = '<!--X:LANG--><div class="langbar noprint"><span aria-hidden="true">🌎</span> ' + " · ".join(
        f"<b>{LABEL[l]}</b>" if l == lang else f'<a href="{hub_path(l)}" hreflang="{l}" lang="{l}">{LABEL[l]}</a>'
        for l in LIVE) + "</div><!--/X:LANG-->"
    head = re.sub(r"<!--X:LANG-->.*?<!--/X:LANG-->", lambda m: bar, head, flags=re.S)
    head = head.replace(' aria-current="page"', "")  # this page is not in the top menu
    boxes = hub_boxes(lang, topics)
    head = re.sub(r"<!--X:HUBCSS-->.*?<!--/X:HUBCSS-->", "", head, flags=re.S).replace("</head>", HUB_CSS + "</head>", 1)
    sm = re.search(r'<section class="signup noprint">.*?</section>', base, re.S)
    main = f'''<main class="wrap xpage">
  <p class="crumbs"><a href="/{PREFIX[lang]}">{t["home"]}</a> › {t["hub"]}</p>
  <span class="badge-free">{t["free"]}</span>
  <h1>{esc(t["h1"])}</h1>
  <p class="lead">{esc(t["lead"])}</p>
  {boxes}{sm.group(0) if sm else ""}
</main>'''
    return head + main + after


def weave_play(lang, tp):
    """Home > Activities > Topic, on the small line the page already has."""
    t, path = T[lang], ROOT / PREFIX[lang] / "play" / (tp[lang]["slug"] + ".html")
    text = path.read_text(encoding="utf-8")
    topic = esc(tp[lang]["topic"])
    if (ROOT / PREFIX[lang] / "ep" / (tp["episode"] + ".html")).exists():
        topic = f'<a href="/{PREFIX[lang]}ep/{tp["episode"]}.html">{topic}</a>'
    crumbs = (f'<p class="crumbs"><a href="/{PREFIX[lang]}">{t["home"]}</a> › '
              f'<a href="{hub_path(lang)}">{t["hub"]}</a> › {topic}</p>')
    return write(path, re.sub(r'<p class="crumbs">.*?</p>', lambda m: crumbs, text, count=1, flags=re.S))


def weave_episode(lang, slug, topics):
    """One extra bullet per activity in the list of home games the episode page already has."""
    path = ROOT / PREFIX[lang] / "ep" / (slug + ".html")
    if not path.exists():
        return False
    text = re.sub(r'<li class="wv">.*?</li>', "", path.read_text(encoding="utf-8"), flags=re.S)
    items = "".join(f'<li class="wv"><a href="{path}">{esc(h1)}</a></li>' for ep, path, h1 in word_pages(lang) if ep == slug)
    items += "".join(f'<li class="wv"><a href="{play_path(lang, tp)}">{esc(tp[lang]["h1"])}</a></li>'
                     for tp in topics[-MAX_PER_EPISODE:])
    pat = r"(<h2>" + re.escape(T[lang]["tips"]) + r"</h2>\s*<ul>.*?)(</ul>)"
    return write(path, re.sub(pat, lambda m: m.group(1) + items + m.group(2), text, count=1, flags=re.S))


def weave_footers(on):
    n = 0
    for path in ROOT.rglob("*.html"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith(".") or rel.startswith("google"):
            continue
        lang = langs.lang_of(rel)
        if lang not in on:
            continue
        text = path.read_text(encoding="utf-8")
        link = f' &middot; <a class="wv" href="{hub_path(lang)}">{T[lang]["hub"]}</a>'
        if link in text or YT + "</span>" not in text:
            continue
        n += write(path, text.replace(YT + "</span>", YT + link + "</span>"))
    return n


def to_file(href, here):
    """Internal link -> file path inside the repo (None for outside links, anchors, mail)."""
    href = href.split("#", 1)[0].split("?", 1)[0]
    if href.startswith(SITE):
        href = href[len(SITE):] or "/"
    if not href or re.match(r"[a-z]+:", href) or href.startswith("//"):
        return None
    p = href.lstrip("/") if href.startswith("/") else (Path(here).parent / href).as_posix().lstrip("./")
    if p == "" or p.endswith("/"):
        p += "index.html"
    return p


def check():
    """Walk the site from the home page, link by link, like a search engine does."""
    pages, links, broken = {}, {}, []
    for path in ROOT.rglob("*.html"):
        rel = path.relative_to(ROOT).as_posix()
        if not rel.startswith("."):
            pages[rel] = path.read_text(encoding="utf-8", errors="ignore")
    for rel, text in pages.items():
        out = set()
        for href in set(re.findall(r'<a\b[^>]*?href="([^"]+)"', text)):
            target = to_file(html.unescape(href), rel)
            if not target or target == rel:
                continue
            if target.endswith(".html") and target not in pages:
                broken.append(f"{rel} -> /{target}")
            out.add(target)
        links[rel] = out
    clicks, queue = {"index.html": 0}, ["index.html"]
    while queue:
        cur = queue.pop(0)
        for nxt in links.get(cur, ()):
            if nxt in pages and nxt not in clicks:
                clicks[nxt] = clicks[cur] + 1
                queue.append(nxt)
    sm = ROOT / "sitemap.xml"
    locs = re.findall(r"<loc>([^<]+)</loc>", sm.read_text()) if sm.exists() else []
    files = [f for f in (to_file(loc, "") for loc in locs) if f in pages]
    orphans = sorted("/" + f for f in files if f not in clicks)
    return {"pages_checked": len(files), "orphans": orphans, "broken": sorted(broken),
            "max_clicks_from_home": max([clicks[f] for f in files if f in clicks] or [0])}


def main():
    if (ROOT / "data" / "PAUSE_WEAVER").exists():
        print("weave: paused (data/PAUSE_WEAVER)")
        return
    topics = live_topics()
    if not topics:
        print("weave: no activity pages yet")
        return
    changed = 0
    mine = {l: topics for l in MAIN}
    for l in langs.SHOWN:  # a translated language: only the activities it already has
        have = [tp for tp in topics if isinstance(tp.get(l), dict) and (ROOT / PREFIX[l] / "play" / (tp[l].get("slug", "-") + ".html")).exists()]
        if have and l in T:
            try:
                build_hub(l, have)
                mine[l] = have
                LIVE.append(l)
            except Exception as e:
                print("weave: not built in", l, repr(e)[:120])
    for lang in LIVE:
        topics = mine[lang]
        changed += write(ROOT / PREFIX[lang] / "play" / "index.html", build_hub(lang, topics))
        for tp in topics:
            changed += weave_play(lang, tp)
        by_ep = {}
        for tp in topics:
            by_ep.setdefault(tp["episode"], []).append(tp)
        for ep, _, _ in word_pages(lang):
            by_ep.setdefault(ep, [])
        for slug, tps in by_ep.items():
            changed += weave_episode(lang, slug, tps)
    topics = mine["en"]
    changed += weave_footers(set(LIVE))
    sm = ROOT / "sitemap.xml"
    if sm.exists():
        text = sm.read_text()
        add = "".join(f"  <url><loc>{SITE}{hub_path(l)}</loc><priority>0.8</priority></url>\n"
                      for l in LIVE if f"<loc>{SITE}{hub_path(l)}</loc>" not in text)
        if add:
            sm.write_text(text.replace("</urlset>", add + "</urlset>"))
    report = check()
    write(ROOT / "data" / "weave_report.json", json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(f"weave: {len(topics)} activities linked, {changed} files changed, "
          f"{len(report['orphans'])} pages without a link, {len(report['broken'])} broken links")
    for x in report["orphans"] + report["broken"]:
        print("weave:   ", x)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never stop the site update
        print("weave: failed, site untouched:", repr(e))
