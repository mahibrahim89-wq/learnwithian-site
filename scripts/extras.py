"""Free printables, topic pages, teachers page, Spanish and Portuguese pages.

Runs after seo_pages.py (same workflow). Reads the lesson plans and the
"Lesson extras" Google Sheet (tips, free PDF, translations) that Claude fills
for every episode, and builds or updates:
  free.html, teachers.html, topic/<topic>.html, es/ and pt/ episode pages,
  a green FREE band and sign-up box on the homepage, a free download box,
  parent tips and sign-up box on every episode page, the "Free printables"
  link in the menu, and the new pages in sitemap.xml. Safe to run many times.
"""
import csv
import html
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dl  # noqa: E402
import langs  # noqa: E402
import lessons  # noqa: E402
import update  # noqa: E402

SITE = "https://learnwithian.com"
CHANNEL = "https://www.youtube.com/@LearnWithIanKids"
EXTRAS_ID = "1oxDQWj9UmokHvhHp05L9GPgZxyOlyMZ3ctli8nORgsc"
EXTRAS_CSV = f"https://docs.google.com/spreadsheets/d/{EXTRAS_ID}/export?format=csv"
CACHE = ROOT / "data" / "extras.csv"
FORM = "https://script.google.com/macros/s/AKfycbwjGNFh65Ps70_1M2Zb3xj_B87JFUUIV2fqu1QFeRZDQcku1mBjtV3TP4QFbYIVLMg/exec"
PACK_ID = "1v_QMRmjt9kUwq4TWjq3l_vBXLdii6hn5"
TOPIC_WORDS = {
    "Animals": ("Animals for Toddlers", "Learn animal names with cartoons, sounds and printable pages."),
    "Plants": ("How Plants Grow for Kids", "Seed, soil, water and sun: watch a seed grow, then plant your own."),
    "Shapes": ("Shapes for Toddlers", "Circles, squares and triangles: find them, trace them and color them."),
    "Numbers": ("Counting for Toddlers", "Count from 1 to 10 with cartoons, counting walks and number tracing."),
    "Colors": ("Colors for Toddlers", "Red, blue, yellow and more: name colors, sort them and color them in."),
    "Weather": ("Weather for Toddlers", "Snow, rain and sun: what we wear and what we do in every weather."),
    "Holidays": ("Holidays for Toddlers", "Christmas and other holidays: words, counting and calm activities."),
}
L10N = {
    "es": {"lang": "es", "watch": "Ver gratis en YouTube", "learns": "Tu hijo aprende:", "plan": "Plan de clase gratis",
           "before": "Antes de ver", "pause": "Pausa y pregunta", "after": "Después del episodio", "activity": "Actividad",
           "tips": "Juegos para casa", "free": "Hoja gratis para imprimir", "dl": "Descargar PDF gratis",
           "all": "Todos los episodios", "home": "Inicio", "english": "English", "page": "Episodios de Learn with Ian en español",
           "intro": "Dibujos animados cortos y tranquilos para niños de 2 a 6 años, con planes de clase y hojas gratis.",
           "note": "El video está en inglés. YouTube puede mostrarlo con audio o subtítulos en español.",
           "en_t": "Aprende inglés jugando",
           "en_1": "Los episodios están en inglés sencillo y lento: colores, números y animales que tu hijo escucha y repite.",
           "en_2": "El plan de clase y las preguntas están en español, para que puedas acompañarlo.",
           "words": "Palabras en inglés de este episodio:"},
    "pt": {"lang": "pt", "watch": "Assistir grátis no YouTube", "learns": "Seu filho aprende:", "plan": "Plano de aula grátis",
           "before": "Antes de assistir", "pause": "Pause e pergunte", "after": "Depois do episódio", "activity": "Atividade",
           "tips": "Brincadeiras para casa", "free": "Folha grátis para imprimir", "dl": "Baixar PDF grátis",
           "all": "Todos os episódios", "home": "Início", "english": "English", "page": "Episódios do Learn with Ian em português",
           "intro": "Desenhos curtos e calmos para crianças de 2 a 6 anos, com planos de aula e folhas grátis.",
           "note": "O vídeo é em inglês. O YouTube pode mostrar com áudio ou legendas em português.",
           "en_t": "Aprenda inglês brincando",
           "en_1": "Os episódios são em inglês simples e devagar: cores, números e animais que seu filho ouve e repete.",
           "en_2": "O plano de aula e as perguntas estão em português, para você acompanhar.",
           "words": "Palavras em inglês deste episódio:"},
}
# free_s: the short word for "free" shown on phones; contact: the last word of the menu
NAV = {"en": dict(eps="Episodes", plans="Lesson plans", shop="Shop", free="Free printables", free_s="Free", contact="Contact"),
       "es": dict(eps="Episodios", plans="Planes de clase", shop="Tienda", free="Hojas gratis", free_s="Gratis", contact="Contacto"),
       "pt": dict(eps="Episódios", plans="Planos de aula", shop="Loja", free="Folhas grátis", free_s="Grátis", contact="Contato")}
SIGNUP_T = {"en": dict(h="Get our new free printables", ph="Your email", btn="Send me free pages",
                       small="Free. A short email when there is something new. Unsubscribe anytime.",
                       ok="Thank you! You are on the list. Here is the free teacher pack to start:"),
            "es": dict(h="Recibe nuestras hojas gratis nuevas", ph="Tu email", btn="Quiero hojas gratis",
                       small="Gratis. Un email corto cuando haya algo nuevo. Puedes darte de baja cuando quieras.",
                       ok="¡Gracias! Ya estás en la lista. Aquí tienes el pack gratis para empezar:"),
            "pt": dict(h="Receba nossas novas folhas grátis", ph="Seu email", btn="Quero folhas grátis",
                       small="Grátis. Um email curto quando houver novidade. Cancele quando quiser.",
                       ok="Obrigado! Você está na lista. Aqui está o pacote grátis para começar:")}
L10N = langs.ui("extras", L10N)
NAV = langs.ui("extras_nav", NAV)
SIGNUP_T = langs.ui("extras_signup", SIGNUP_T)
for _l, _t in L10N.items():
    _t["lang"] = _l
CSS = """
.badge-free { display: inline-block; background: var(--leaf); color: #fff; font-family: var(--display); font-weight: 800; font-size: 14px; letter-spacing: .04em; padding: 2px 10px; border-radius: 999px; border: 2px solid var(--ink); vertical-align: middle; }
.nav a.navfree { color: var(--leaf); }
.nav a.navfree::before { content: "FREE"; background: var(--leaf); color: #fff; font-size: 11px; font-weight: 800; padding: 1px 6px; border-radius: 999px; margin-right: 6px; vertical-align: 2px; }
.btn-green { background: var(--leaf); color: #fff; }
.freestrip { background: #eef8f0; border-block: 2px solid var(--line); padding: 16px 0; }
.freestrip .wrap { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 22px; }
.freestrip .fs-links { flex: 1 1 420px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; font-size: 17px; }
.freestrip .fs-links b { font-family: var(--display); font-weight: 800; }
.freestrip .fs-links a { color: var(--leaf); font-weight: 700; text-decoration: none; border-bottom: 2px solid currentColor; }
.freestrip .fs-more { flex-basis: 100%; font-size: 14px; color: var(--ink-soft); margin: 0; }
.freestrip .fs-more a { color: var(--sky); font-weight: 700; }
.signup.signup-mini { flex: 1 1 300px; max-width: 420px; min-width: 0; margin: 0; padding: 10px 12px; border-width: 2px; border-radius: 16px; }
.signup.signup-mini h2 { font-size: 16px; margin: 0 0 6px; }
.signup.signup-mini form { margin: 0; gap: 8px; flex-wrap: nowrap; }
.signup.signup-mini input[type=email] { padding: 8px 12px; border-width: 2px; flex: 1 1 120px; min-width: 0; }
.signup.signup-mini .btn { padding: 8px 14px; font-size: 15px; white-space: nowrap; }
.signup.signup-mini .small { display: none; }
.xpage h1 { font-size: clamp(30px, 5vw, 46px); font-weight: 800; line-height: 1.1; margin: 6px 0 8px; }
.freegrid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 18px; margin-top: 20px; }
.freecard { background: #fff; border: 3px solid var(--ink); border-radius: 20px; padding: 18px; display: flex; flex-direction: column; gap: 10px; box-shadow: 0 5px 0 var(--ink); }
.freecard h3 { margin: 0; font-size: 22px; }
.freecard p { margin: 0; color: var(--ink-soft); }
.freecard .btn { margin-top: auto; align-self: flex-start; }
.freecard img { border-radius: 12px; border: 2px solid var(--line); background: #fff; aspect-ratio: 794/1123; object-fit: contain; width: 100%; }
.freecard .badge-free, .signup .badge-free { align-self: flex-start; }
.freebox { background: #e6f6e9; border: 3px solid var(--leaf); border-radius: 20px; padding: 18px 20px; margin-top: 18px; display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
.freebox img { width: 120px; border-radius: 10px; border: 2px solid var(--line); background: #fff; }
.freebox h2 { margin: 4px 0; font-size: 26px; font-weight: 800; }
.freebox div { flex: 1 1 240px; }
.signup { background: #fff; border: 3px solid var(--ink); border-radius: 20px; padding: 20px 22px; margin-top: 22px; }
.signup h2 { margin: 4px 0 6px; font-size: 26px; font-weight: 800; }
.signup form { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 10px; }
.signup input[type=email] { flex: 1 1 220px; font: inherit; padding: 12px 16px; border: 3px solid var(--ink); border-radius: 999px; min-width: 0; }
.signup button { font: inherit; font-weight: 700; cursor: pointer; }
.signup .small { font-size: 14px; color: var(--ink-soft); margin-top: 8px; }
.signup .hp { position: absolute; left: -9999px; }
.xpage { padding: 24px 0 48px; }
.xpage .lead { font-size: 20px; margin: 8px 0 0; max-width: 760px; }
.xlist { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; margin-top: 18px; }
.xlist a.card { display: block; background: #fff; border: 3px solid var(--ink); border-radius: 18px; overflow: hidden; color: var(--ink); text-decoration: none; }
.xlist a.card img { width: 100%; height: auto; aspect-ratio: 16/9; object-fit: cover; display: block; }
.xlist a.card span { display: block; padding: 12px 14px; font-weight: 700; }
.xsteps { counter-reset: s; padding-left: 0; list-style: none; }
.xsteps li { counter-increment: s; margin: 10px 0; padding-left: 44px; position: relative; }
.xsteps li::before { content: counter(s); position: absolute; left: 0; top: -2px; width: 32px; height: 32px; border-radius: 50%; background: var(--sun); border: 2px solid var(--ink); display: grid; place-items: center; font-weight: 800; }
.langs { font-size: 15px; margin-top: 8px; }
.xpage .sbox { background: #fff; border: 3px solid var(--line); border-radius: 20px; padding: 20px 22px; margin-top: 22px; }
.xpage .sbox h2 { font-size: clamp(22px, 4vw, 30px); font-weight: 800; margin: 4px 0 10px; }
.xpage .sbox h3 { font-size: 19px; margin: 14px 0 4px; }
.xpage .sbox a:not(.btn), .freebox a:not(.btn), .langs a, .signup a { color: var(--sky); font-weight: 700; }
.xpage .crumbs, .xpage .small { font-size: 15px; color: var(--ink-soft); }
.xpage .player { margin: 12px 0 6px; }
.enbox { background: #fff6dc; border: 3px solid var(--sun); border-radius: 20px; padding: 16px 20px; margin: 16px 0; }
.enbox h2 { margin: 0 0 6px; font-size: clamp(22px, 4vw, 28px); font-weight: 800; }
.enbox p { margin: 4px 0; }
.enbox .words { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.enbox .words span { background: #fff; border: 2px solid var(--ink); border-radius: 999px; padding: 3px 12px; font-weight: 700; }
.langbar { background: var(--ink); color: #fff; text-align: center; font-size: 15px; font-weight: 700; padding: 7px 12px; letter-spacing: .01em; }
.langbar a { color: #fff; text-decoration: underline; text-underline-offset: 3px; }
.langbar b { color: var(--sun); }
@media (max-width: 640px) { .nav a.navfree::before, .nav .nf-x { display: none; } .freestrip .fs-links { font-size: 16px; } .signup.signup-mini form { flex-wrap: wrap; } .signup.signup-mini input[type=email] { flex-basis: 100%; } .signup.signup-mini .btn { width: 100%; } .topbar:not(.scrolled) .nav { gap: 4px 12px; } .topbar:not(.scrolled) .nav a { font-size: 14px; white-space: nowrap; } }
.nav .nf-s { display: none; }
.nav .en-note { display: inline-block; margin-left: 4px; font-size: 11px; font-weight: 800; letter-spacing: .04em; color: var(--ink-soft); }
.foot-nav { display: flex; flex-wrap: wrap; gap: 8px 16px; }
.foot-nav a { color: var(--ink); font-weight: 700; text-decoration: none; }
html { scroll-padding-top: 7.5rem; }
.plan, section, [id] { scroll-margin-top: 7.5rem; }
@media (max-width: 640px) {
  .nav .nf-s { display: inline; }
  .topbar.inner .bar { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 2px 10px; }
  .topbar.inner .nav { display: flex; grid-column: 1 / -1; grid-row: 2; margin: 0; justify-content: center; flex-wrap: wrap; gap: 0 9px; }
  .topbar.inner .nav a { font-size: 12.5px; white-space: nowrap; padding: 3px 0; }
}
@media print { .noprint, header, footer, .signup { display: none !important; } }
"""
NAVFREE = '<a class="navfree" href="/free.html">Free<span class="nf-x"> printables</span></a>'
SIGNUP_JS = """<script>
document.querySelectorAll('form.signupform').forEach((f) => f.addEventListener('submit', (ev) => {
  ev.preventDefault();
  const box = f.closest('.signup'); const btn = f.querySelector('button'); btn.disabled = true;
  fetch(f.action, { method: 'POST', mode: 'no-cors', body: new URLSearchParams(new FormData(f)) })
    .finally(() => { box.querySelector('.ok').hidden = false; f.hidden = true; });
}));
</script>"""


def esc(s):
    return html.escape(str(s), quote=True)


def items(s):
    return "".join(f"<li>{esc(x.strip())}</li>" for x in (s or "").split("|") if x.strip())


def drive_id(url):
    m = re.search(r"/d/([A-Za-z0-9_-]{20,})", url or "")
    return m.group(1) if m else ""


def thumb(fid, w=600):
    return f"https://drive.google.com/thumbnail?id={fid}&sz=w{w}"


def load_extras():
    try:
        req = urllib.request.Request(EXTRAS_CSV, headers={"User-Agent": "learnwithian-site-updater"})
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
        if rows and "youtube_id" in rows[0]:
            CACHE.write_text(text)
    except Exception as e:  # sheet not reachable: use the saved copy
        print("extras sheet not used:", e)
        text = CACHE.read_text() if CACHE.exists() else ""
    try:
        filled = json.loads((ROOT / "data" / "lang" / "extras.json").read_text(encoding="utf-8"))
    except Exception:
        filled = {}
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        r = {k: (v or "").strip() for k, v in r.items() if k}
        if r.get("youtube_id"):
            for lang in langs.SHOWN:  # translated by lang_fill.py from the Spanish text
                x = (filled.get(lang) or {}).get(r["youtube_id"])
                if isinstance(x, dict) and x.get("title") and lang in L10N:
                    r[lang] = x
            for lang in ("es", "pt"):
                try:
                    r[lang] = json.loads(r.get(lang) or "{}")
                except ValueError:
                    r[lang] = {}
                if isinstance(r[lang], dict) and r.get(f"words_{lang}") and not r[lang].get("words"):
                    r[lang]["words"] = r[f"words_{lang}"]
            out[r["youtube_id"]] = r
    disambiguate_titles(out)
    return out


# Two music episodes were both translated as "music day". Keep the instrument
# episode on that name and give Sing and Dance Day its own title.
TITLE_FIX = {
    "-wZx-y71v1U": {
        "es": "El día de cantar y bailar de Ian",
        "pt": "O dia de cantar e dançar do Ian",
        "fr": "La journée de chanter et danser d'Ian",
        "de": "Ians Sing- und Tanztag",
        "it": "Il giorno di canto e ballo di Ian",
    },
    "pBCvOHEqBaw": {
        "es": "El día de los instrumentos de Ian",
        "pt": "O dia dos instrumentos do Ian",
        "fr": "La journée des instruments d'Ian",
        "de": "Ians Instrumententag",
        "it": "Il giorno degli strumenti di Ian",
    },
}


TPLAN_CSS = """<style>
.tplan { background: #fff; border: 2px solid var(--line); border-radius: 18px; margin-top: 10px; padding: 0 18px; }
.tplan > summary { cursor: pointer; font-weight: 700; font-size: 18px; min-height: 54px; padding: 8px 0; display: flex; align-items: center; justify-content: space-between; gap: 12px; list-style: none; }
.tplan > summary::-webkit-details-marker { display: none; }
.tplan > summary::after { content: "+"; font-size: 26px; line-height: 1; }
.tplan[open] > summary::after { content: "\\2212"; }
.tplan > summary span { color: var(--ink-soft); font-weight: 400; font-size: 15px; margin-left: auto; }
.tplan h3 { font-size: 18px; margin: 14px 0 2px; }
.tplan > :last-child { margin-bottom: 18px; }
.tplans { padding: 0; margin-top: 34px; }
.tplans > h2 { font-size: clamp(24px, 4vw, 34px); font-weight: 800; }
@media print { .tplan { break-inside: avoid; } .tplan > summary::after { content: none; } }
</style>"""
TPLAN_JS = """<script>
window.addEventListener('beforeprint', () => document.querySelectorAll('.tplan').forEach((d) => { d.open = true; }));
</script>"""


def disambiguate_titles(rows):
    for vid, titles in TITLE_FIX.items():
        row = rows.get(vid)
        if not row:
            continue
        for lang, title in titles.items():
            block = row.get(lang)
            if isinstance(block, dict):
                block["title"] = title


def enbox(lang, words=""):
    """'Learn English while playing' box for the Spanish and Portuguese pages."""
    t = L10N[lang]
    w = [p.strip() for p in (words or "").split("|") if p.strip()]
    chips = (f'<p class="words"><b>{t["words"]}</b> ' + "".join(f'<span lang="en">{esc(x)}</span>' for x in w) + "</p>") if w else ""
    return f'<section class="enbox"><h2><span aria-hidden="true">⭐</span> {t["en_t"]}</h2><p>{t["en_1"]}</p><p>{t["en_2"]}</p>{chips}</section>'


def signup(lang="en", mini=False):
    k = SIGNUP_T.get(lang) or SIGNUP_T["en"]
    t = (k["h"], k["ph"], k["btn"], k["small"], k["ok"])
    if mini:
        t = (t[0].replace("Get our new free printables", "New free printables by email"), t[1], "Send me pages") + t[3:]
    head = f'<h2>{t[0]}</h2>' if mini else f'<span class="badge-free">FREE</span>\n    <h2>{t[0]}</h2>'
    return f'''<section class="signup noprint{' signup-mini' if mini else ''}">{head}
    <form class="signupform" action="{FORM}" method="post">
      <input type="email" name="email" required placeholder="{t[1]}" aria-label="{t[1]}">
      <input type="hidden" name="lang" value="{lang}"><input class="hp" type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
      <input type="hidden" name="page" value="">
      <button class="btn btn-green" type="submit">{t[2]}</button>
    </form>
    <p class="ok" hidden>{t[4]}{' <a href="' + dl.local(PACK_ID) + '">Teacher Pack (PDF)</a>' if dl.local(PACK_ID) else ''}</p>
    <p class="small">{t[3]}</p>
  </section>'''


def shell(title, desc, canonical, body, style, lang="en", alternates=""):
    _n = NAV.get(lang) or NAV["en"]
    head_nav = (_n["eps"], _n["plans"], _n["shop"], _n["free"])
    eps_url = "/episodes.html" if lang == "en" else f"/{lang}/"
    en_note = "" if lang == "en" else ' <span class="en-note" lang="en">EN</span>'
    free_a = NAVFREE if lang == "en" else (f'<a class="navfree" href="/free.html"><span class="nf-s">{_n.get("free_s") or _n["free"]}</span>'
                                           f'<span class="nf-x">{_n["free"]}</span>{en_note}</a>')
    contact = _n.get("contact") or "Contact"
    plans_href = "/lessons.html"
    shop_href = "/shop.html"
    return f'''<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">{alternates}
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%23ffb321'/%3E%3Cpath d='M26 46V18M20 18h12M20 46h12' stroke='%231d2b45' stroke-width='6' stroke-linecap='round'/%3E%3Ccircle cx='44' cy='22' r='5' fill='%23ec4f7b'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@700;800&family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/design.css">
<style>
{style}
.nav a[aria-current] {{ color: var(--berry); }}
</style>
</head>
<body>
<header class="topbar scrolled inner" id="topbar">
  <div class="wrap bar">
    <a class="logo rainbow" translate="no" href="/" aria-label="Learn with Ian, home"><span class="w"><span>L</span><span>E</span><span>A</span><span>R</span><span>N</span></span> <span class="w"><span>W</span><span>I</span><span>T</span><span>H</span></span> <span class="w"><span>I</span><span>A</span><span>N</span></span></a>
    <nav class="nav" aria-label="Main">
      {free_a}
      <a href="{eps_url}">{head_nav[0]}</a>
      <a href="{plans_href}">{head_nav[1]}{en_note}</a>
      <a href="{shop_href}">{head_nav[2]}{en_note}</a>
      <a href="/#contact">{contact}</a>
    </nav>
    <a class="subnow" href="{CHANNEL}?sub_confirmation=1">Subscribe</a>
  </div>
</header>
<main class="wrap xpage">
{body}
</main>
<footer>
  <div class="wrap">
    <span>&copy; 2026 Learn with Ian &middot; <a href="{CHANNEL}">YouTube</a></span>
    <nav class="foot-nav" aria-label="Footer">
      <a href="/free.html">{_n["free"]}{en_note}</a>
      <a href="/lessons.html">{_n["plans"]}{en_note}</a>
      <a href="/shop.html">{_n["shop"]}{en_note}</a>
      <a href="/es/" hreflang="es" lang="es">Español</a>
      <a href="/pt/" hreflang="pt" lang="pt">Português</a>
      <a href="/fr/" hreflang="fr" lang="fr">Français</a>
      <a href="/de/" hreflang="de" lang="de">Deutsch</a>
      <a href="/it/" hreflang="it" lang="it">Italiano</a>
      <a href="/#contact">{contact}</a>
    </nav>
    <span>hello@learnwithian.com</span>
  </div>
</footer>
<script>
document.querySelectorAll('a[href^="http"]').forEach((a) => {{ if (a.host !== location.host) {{ a.target = '_blank'; a.rel = 'noopener'; }} }});
</script>
</body>
</html>
'''


def free_card(title, about, fid, extra=""):
    href = dl.local(fid)  # our own site, never Google Drive (Mahmoud, 8 Dec 2026)
    if not href:
        return ""
    return (f'<article class="freecard"><span class="badge-free">FREE</span>'
            f'<a href="{href}" tabindex="-1" aria-hidden="true"><img src="{thumb(fid)}" alt="" loading="lazy" width="300" height="400"></a>'
            f'<h3>{esc(title)}</h3><p>{esc(about)}</p>{extra}'
            f'<a class="btn btn-green" href="{href}">Download free PDF</a></article>')


def ep_title(e):
    t = e["title"]
    return t.split(": ")[-1] if "Ian" in t.split(": ")[-1] else t


def build_pages(eps, plans, xt, style):
    pages = []  # (url, path) for the sitemap
    by_num = {int(p["episode"]): p for p in plans}
    # Bug found 8 Dec 2026, the third place with the same shape (after seo_pages.py).
    # A compilation or a bedtime story has NO lesson plan and NO extras row of its own,
    # so the plain "fall back to whatever shares my number" lookup handed it the row of
    # the episode with that number. The compilation TflwfJDSJMQ (num 17) was built as
    # "Ian's Doctor Visit" in five languages, and those titles were pasted onto the real
    # video on YouTube on 8 Dec. A row is only borrowed when NO video of our own owns it.
    own_ids = {e["id"] for e in eps}

    def _unowned(row, key):
        return row if row and row.get(key) not in own_ids else None

    def plan(e):
        return (next((p for p in plans if p["youtube_id"] == e["id"]), None)
                or _unowned(by_num.get(e["num"]), "youtube_id"))

    def xtra(e):
        return (xt.get(e["id"])
                or _unowned(next((x for x in xt.values() if x.get("episode") == str(e["num"])), None),
                            "youtube_id")
                or {})
    ordered = sorted(eps, key=lambda e: e["num"], reverse=True)

    # Free printables page
    cards = [free_card("Free Teacher Pack (6 pages)", "Counting 1 to 10, number tracing, shapes and a Great job! certificate.", PACK_ID)]
    for e in ordered:
        fid = drive_id(xtra(e).get("free_pdf"))
        if fid:
            cards.append(free_card(f"{ep_title(e)}: free page", (plan(e) or {}).get("goal", ""), fid,
                                   f'<p><a href="/ep/{esc(e["slug"])}.html">Watch the episode and get the lesson plan</a></p>'))
    body = f'''<span class="badge-free">FREE</span>
  <h1>Free printables for toddlers and preschool</h1>
  <p class="lead">Free worksheets from every Learn with Ian episode: counting, tracing, shapes and colors. Print at home or for your whole class. No sign-up needed.</p>
  <div class="freegrid">{"".join(cards)}</div>
  {signup()}
  {SIGNUP_JS}'''
    # Free books page (Mahmoud said yes on 9 Dec 2026). The PDFs are small web copies on our own site.
    try:
        books = json.loads((ROOT / "data" / "free_books.json").read_text(encoding="utf-8")).get("books", [])
    except Exception:
        books = []
    slugs = {e["slug"] for e in eps}
    bcards = [free_card(b["title"], b.get("about", ""), b["drive_id"],
                        (f'<p><a href="/ep/{esc(b["episode"])}.html">Watch the episode</a></p>' if b.get("episode") in slugs else ""))
              for b in books]
    bcards = [c for c in bcards if c]
    if bcards:
        bbody = f'''<span class="badge-free">FREE</span>
  <h1>Free storybooks and coloring books for toddlers</h1>
  <p class="lead">A free printable storybook for every Learn with Ian episode, plus free coloring books. For ages 2 to 6. Print at home or for your whole class. No sign-up needed.</p>
  <div class="freegrid">{"".join(bcards)}</div>
  <p><a class="btn btn-white" href="/free.html">Free worksheets for every episode</a></p>
  {signup()}
  {SIGNUP_JS}'''
        (ROOT / "free-books.html").write_text(shell("Free Printable Storybooks & Coloring Books for Toddlers – Learn with Ian",
                                                    "Free printable storybooks and coloring books for toddlers and preschool, ages 2 to 6. One story for every Learn with Ian episode. No sign-up needed.",
                                                    SITE + "/free-books.html", bbody, style))
        pages.append(SITE + "/free-books.html")
        body = body.replace('<div class="freegrid">', '<p><a class="btn btn-white" href="/free-books.html">Free storybooks and coloring books</a></p>\n  <div class="freegrid">', 1)
    (ROOT / "free.html").write_text(shell("Free Printables for Toddlers & Preschool – Learn with Ian",
                                          "Free printable worksheets for ages 2 to 6: counting, number tracing, shapes and colors, each with a free cartoon episode and lesson plan.",
                                          SITE + "/free.html", body, style))
    pages.append(SITE + "/free.html")

    # Teachers page
    plan_html = ""
    for e in sorted(eps, key=lambda e: e["num"]):
        p = plan(e)
        if not p:
            continue
        plan_html += (f'<details class="tplan"><summary>{esc(ep_title(e))}<span>{esc(p.get("topic", ""))}</span></summary>'
                      f'<p><a href="/ep/{esc(e["slug"])}.html">Watch the episode</a></p><p><b>Goal:</b> {esc(p["goal"])}</p>'
                      f'<h3>Before you press play</h3><ul>{items(p["before"])}</ul><h3>Pause and ask</h3><ul>{items(p["pause"])}</ul>'
                      f'<h3>After the episode</h3><ul>{items(p["after"])}</ul><h3>Activity</h3><p>{esc(p["activity"])}</p></details>')
    body = f'''<span class="badge-free">FREE</span>
  <h1>Circle Time with Ian: free resources for teachers</h1>
  <p class="lead">Short, calm cartoon lessons for nurseries, preschools, church schools and children's homes. Every episode comes with a free lesson plan and a free printable page.</p>
  <section class="sbox noprint"><h2>How to use Ian in class</h2><ol class="xsteps">
    <li>Ask the "before you press play" question to wake up curiosity.</li>
    <li>Play the episode on a classroom screen (5 to 15 minutes). Pause at the questions.</li>
    <li>Do the hands-on activity, then hand out the free printable page.</li></ol>
    <p>{'<a class="btn btn-green" href="' + dl.local(PACK_ID) + '">Download the free Teacher Pack</a>' if dl.local(PACK_ID) else ''}
    <a class="btn btn-white" href="/free.html">All free printables</a>
    <button class="btn btn-white" type="button" onclick="window.print()">Print all lesson plans</button></p></section>
  {TPLAN_CSS}<section class="tplans"><h2>Lesson plans, one for every episode</h2>
  {plan_html}</section>
  {TPLAN_JS}
  {signup()}
  {SIGNUP_JS}'''
    (ROOT / "teachers.html").write_text(shell("Circle Time with Ian – Free Preschool Lesson Plans & Printables for Teachers",
                                              "Free preschool lesson plans, printable worksheets and calm cartoon episodes for circle time in nurseries and preschools.",
                                              SITE + "/teachers.html", body, style))
    pages.append(SITE + "/teachers.html")

    # Topic pages
    topics = {}
    for e in eps:
        p = plan(e)
        if p and p.get("topic"):
            topics.setdefault(p["topic"], []).append(e)
    (ROOT / "topic").mkdir(exist_ok=True)
    for topic, tes in topics.items():
        name, lead = TOPIC_WORDS.get(topic, (f"{topic} for Toddlers", f"Free cartoons, printables and lesson plans about {topic.lower()}."))
        slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")
        blocks = ""
        for e in sorted(tes, key=lambda e: e["num"]):
            p, x = plan(e), xtra(e)
            fid = drive_id(x.get("free_pdf"))
            free = (f'<p><span class="badge-free">FREE</span> <a href="{dl.local(fid)}">Download the free printable page</a></p>' if dl.local(fid) else "")
            tips = f'<h3>Play at home</h3><ul>{items(x.get("tips"))}</ul>' if x.get("tips") else ""
            blocks += (f'<section class="sbox"><h2><a href="/ep/{esc(e["slug"])}.html">{esc(ep_title(e))}</a></h2>'
                       f'<div class="player"><iframe src="https://www.youtube-nocookie.com/embed/{esc(e["id"])}?rel=0" title="{esc(ep_title(e))}" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
                       f'<p><b>Your child learns:</b> {esc((p or {}).get("goal", ""))}</p>{free}{tips}'
                       f'<p><a href="/ep/{esc(e["slug"])}.html">Free lesson plan for this episode</a></p></section>')
        body = f'''<span class="badge-free">FREE</span>
  <h1>{esc(name)}</h1>
  <p class="lead">{esc(lead)} Free cartoon episodes, free printable pages and play ideas for ages 2 to 6.</p>
  {blocks}
  {signup()}
  {SIGNUP_JS}'''
        (ROOT / "topic" / f"{slug}.html").write_text(shell(f"{name} – Free Cartoons, Worksheets & Activities | Learn with Ian",
                                                           f"{lead} Free videos, printable worksheets and lesson plans for toddlers and preschool.",
                                                           f"{SITE}/topic/{slug}.html", body, style))
        pages.append(f"{SITE}/topic/{slug}.html")

    # Spanish and Portuguese pages
    for lang, t in L10N.items():
        (ROOT / lang / "ep").mkdir(parents=True, exist_ok=True)
        listing = ""
        written = set()
        for e in ordered:
            x = xtra(e).get(lang) or {}
            if not x.get("title"):
                continue
            # Latin plan (2 Dec 2026): a free page with instructions in this language, when the worksheet task made one
            fid = drive_id(xtra(e).get(f"free_pdf_{lang}"))
            if not dl.local(fid):  # this language's page is not on the site: offer the English one
                fid = drive_id(xtra(e).get("free_pdf"))
            alt = (f'\n<link rel="alternate" hreflang="en" href="{SITE}/ep/{e["slug"]}.html">'
                   + "".join(f'\n<link rel="alternate" hreflang="{l}" href="{SITE}/{l}/ep/{e["slug"]}.html">'
                             for l in L10N if (xtra(e).get(l) or {}).get("title")))
            free = (f'<section class="freebox"><img src="{thumb(fid, 300)}" alt="" loading="lazy" width="120" height="160"><div><span class="badge-free">FREE</span>'
                    f'<h2>{t["free"]}</h2><a class="btn btn-green" href="{dl.local(fid)}">{t["dl"]}</a></div></section>' if dl.local(fid) else "")
            body = f'''<p class="crumbs"><a href="/{lang}/">{t["all"]}</a> · <a href="/ep/{esc(e["slug"])}.html">{t["english"]}</a></p>
  <h1>{esc(x["title"])}</h1>
  <p class="lead"><b>{t["learns"]}</b> {esc(x.get("goal", ""))}</p>
  {enbox(lang, x.get("words"))}
  <div class="player"><iframe src="https://www.youtube-nocookie.com/embed/{esc(e["id"])}?rel=0&hl={lang}&cc_lang_pref={lang}" title="{esc(x["title"])}" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>
  <p class="small"><a href="https://www.youtube.com/watch?v={esc(e["id"])}">{t["watch"]}</a></p>
  {free}
  <section class="sbox"><span class="badge-free">FREE</span><h2>{t["plan"]}</h2>
    <h3>{t["before"]}</h3><ul>{items(x.get("before"))}</ul><h3>{t["pause"]}</h3><ul>{items(x.get("pause"))}</ul>
    <h3>{t["after"]}</h3><ul>{items(x.get("after"))}</ul><h3>{t["activity"]}</h3><p>{esc(x.get("activity", ""))}</p></section>
  <section class="sbox"><h2>{t["tips"]}</h2><ul>{items(x.get("tips"))}</ul></section>
  {signup(lang)}
  {SIGNUP_JS}'''
            desc = f'{x["title"]}: {x.get("goal", "")} {t["intro"]}'[:158]
            (ROOT / lang / "ep" / f'{e["slug"]}.html').write_text(
                shell(f'{x["title"]} – Learn with Ian', desc, f'{SITE}/{lang}/ep/{e["slug"]}.html', body, style, lang, alt))
            pages.append(f'{SITE}/{lang}/ep/{e["slug"]}.html')
            written.add(e["slug"])
            listing += (f'<a class="card" href="/{lang}/ep/{esc(e["slug"])}.html"><img src="https://i.ytimg.com/vi/{esc(e["id"])}/mqdefault.jpg" alt="" loading="lazy" width="320" height="180">'
                        f'<span>{esc(x["title"])}</span></a>')
        # Prune a page whose data is gone, or it stays live with whatever it said last time.
        # Bug found 7 Dec 2026: the compilation TflwfJDSJMQ had five pages all titled
        # "Ian's doctor visit" long after it had no row of its own in the extras sheet.
        # Only prune when something was written this run, so an unreachable sheet with no
        # cached copy can never wipe every language page at once.
        if written:
            for old_page in sorted((ROOT / lang / "ep").glob("*.html")):
                if old_page.stem not in written:
                    print(f"extras: {lang}/ep/{old_page.name} has no data any more, removing")
                    old_page.unlink()
        if not listing:  # no episode in this language yet: no home page, so the language is not live
            continue
        body = f'''<h1>{t["page"]}</h1><p class="lead">{t["intro"]}</p>{enbox(lang)}<div class="xlist">{listing}</div>{signup(lang)}{SIGNUP_JS}'''
        (ROOT / lang / "index.html").write_text(shell(t["page"], t["intro"], f"{SITE}/{lang}/", body, style, lang))
        pages.append(f"{SITE}/{lang}/")
    return pages, plan, xtra, topics


def langbar(path):
    """Thin bar at the very top of every page: English · Español · Português."""
    rel = path.relative_to(ROOT).as_posix()
    cur, rest = "en", rel
    if rel.split("/")[0] in L10N:
        cur, rest = rel.split("/")[0], rel.split("/", 1)[1]
    names = [(l, langs.NAME[l]) for l in langs.ALL if l in ("en", "es", "pt") or langs.live(l)]
    out = []
    for l, n in names:
        if l == cur:
            out.append(f'<b>{n}</b>')
            continue
        target = ("/" if l == "en" else f"/{l}/") + rest
        if rest.startswith("ep/") and (ROOT / target.lstrip("/")).exists():
            href = target
        else:
            href = "/" if l == "en" else f"/{l}/"
        out.append(f'<a href="{href}" hreflang="{l}" lang="{l}">{n}</a>')
    return '<div class="langbar noprint"><span aria-hidden="true">🌎</span> ' + " · ".join(out) + "</div>"


def between(text, name, content, anchor_after=None, anchor_before=None):
    """Replace <!--X:name-->...<!--/X:name--> or insert it next to an anchor."""
    block = f"<!--X:{name}-->{content}<!--/X:{name}-->"
    pat = re.compile(r"<!--X:%s-->.*?<!--/X:%s-->" % (name, name), re.S)
    if pat.search(text):
        return pat.sub(lambda m: block, text)
    if anchor_after and anchor_after in text:
        i = text.index(anchor_after) + len(anchor_after)
        return text[:i] + block + text[i:]
    if anchor_before and anchor_before in text:
        i = text.index(anchor_before)
        return text[:i] + block + text[i:]
    return text


def decorate(path, extra_css=True):
    """Menu link, FREE styles. Works on any page that has the site header."""
    s = path.read_text()
    if extra_css:
        s = between(s, "CSS", f"<style>{CSS}</style>", anchor_before="</head>")
    s = s.replace('<a class="navfree" href="/free.html">Free printables</a>', NAVFREE)
    if path != ROOT / "index.html":  # every page but the home page keeps its menu line on phones
        s = s.replace('<header class="topbar scrolled" id="topbar">', '<header class="topbar scrolled inner" id="topbar">')
    # Keep an existing language bar. Other builders write the matching page in
    # each language; replacing that bar here sent visitors to the language home.
    if "<!--X:LANG-->" not in s:
        s = between(s, "LANG", langbar(path), anchor_before='<header class="topbar')
    if 'href="/design.css"' not in s:
        s = s.replace("</head>", '<link rel="stylesheet" href="/design.css">\n</head>', 1)
    if 'class="navfree"' not in s:
        s = re.sub(r'(<nav class="nav" aria-label="Main">)', lambda m: m.group(1) + "\n      " + NAVFREE, s, count=1)
    path.write_text(s)
    return s


def main():
    allv = json.loads((ROOT / "data" / "episodes.json").read_text())
    eps = update.episode_entries(allv)
    style = re.search(r"<style>(.*?)</style>", (ROOT / "index.html").read_text(), re.S).group(1)
    plans = lessons.parse((ROOT / "data" / "lessons.csv").read_text()) if (ROOT / "data" / "lessons.csv").exists() else []
    xt = load_extras()
    pages, plan, xtra, topics = build_pages(eps, plans, xt, style)

    # Homepage: green FREE band right under the first screen
    idx = ROOT / "index.html"
    s = idx.read_text()
    topic_links = " ".join(f'<a href="/topic/{re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")}.html">{esc(TOPIC_WORDS.get(t, (t,))[0])}</a> ·'
                           for t in topics).rstrip(" ·")
    band = f'''
  <section class="freestrip" id="free"><div class="wrap">
    <div class="fs-links"><span class="badge-free">FREE</span> <b>For parents &amp; teachers:</b>
      <a href="/free.html">Free printables</a> <a href="/lessons.html">Lesson plans</a> <a href="/teachers.html">Teacher guide</a></div>
    {signup(mini=True)}
    <p class="fs-more">By topic: {topic_links}</p>
  </div></section>
'''
    s = between(s, "FREE", band, anchor_before='<section class="section" id="episodes">')
    s = between(s, "JS", SIGNUP_JS, anchor_before="</body>")
    idx.write_text(s)

    # Episode pages: free download box, play-at-home tips, sign-up box, language links
    for e in eps:
        p = ROOT / "ep" / f'{e["slug"]}.html'
        if not p.exists():
            continue
        s = p.read_text()
        x = xtra(e)
        fid = drive_id(x.get("free_pdf"))
        box = (f'<section class="freebox"><img src="{thumb(fid, 300)}" alt="Free printable page preview" loading="lazy" width="120" height="160">'
               f'<div><span class="badge-free">FREE</span><h2>Free printable page</h2><p>Print it after the episode. Free for home and class.</p>'
               f'<a class="btn btn-green" href="{dl.local(fid)}">Download free PDF</a></div></section>' if dl.local(fid) else "")
        also = "".join(f' · <a href="/{l}/ep/{esc(e["slug"])}.html" hreflang="{l}">{n}</a>' for l, n in ((l, langs.NAME[l]) for l in langs.EXTRA) if (x.get(l) or {}).get("title"))
        if also:
            box += f'<p class="langs">Also in{also}</p>'
        s = between(s, "FREEBOX", box, anchor_before='\n  <section class="sbox" id="lesson-plan">')
        tips = (f'<section class="sbox" id="play-at-home"><span class="kicker">For parents</span><h2>Play at home</h2><ul>{items(x.get("tips"))}</ul></section>'
                if x.get("tips") else "")
        s = between(s, "TIPS", tips + signup(), anchor_before='\n  <section class="sbox" id="more">')
        s = between(s, "JS", SIGNUP_JS, anchor_before="</body>")
        if also:
            alt = (f'<link rel="alternate" hreflang="en" href="{SITE}/ep/{e["slug"]}.html">'
                   + "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}/{l}/ep/{e["slug"]}.html">'
                             for l in L10N if (x.get(l) or {}).get("title")))
            s = between(s, "ALT", alt, anchor_before="</head>")
        p.write_text(s)

    # Menu link and styles everywhere
    for f in ["index.html", "episodes.html", "lessons.html", "shop.html", "free.html", "free-books.html", "teachers.html"]:
        if (ROOT / f).exists():
            decorate(ROOT / f)
    for f in list((ROOT / "ep").glob("*.html")) + list((ROOT / "topic").glob("*.html")) + [f for l in langs.EXTRA for f in (ROOT / l).rglob("*.html")]:
        decorate(f)

    # Sitemap: add the new pages
    sm = ROOT / "sitemap.xml"
    text = sm.read_text() if sm.exists() else '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n</urlset>\n'
    add = "".join(f"  <url><loc>{u}</loc><priority>0.7</priority></url>\n" for u in pages if f"<loc>{u}</loc>" not in text)
    sm.write_text(text.replace("</urlset>", add + "</urlset>"))
    print("extra pages:", len(pages))


if __name__ == "__main__":
    main()
