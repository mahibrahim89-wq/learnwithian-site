"""Free printable flashcards (2 Dec 2026): one set per topic, in English, Spanish and Portuguese.

Every big site that teaches English to children has printable picture cards by topic; our word
pages only had text. A set is a PDF of big cards (4 on a page) with the English word, and on the
Spanish / Portuguese sets the translation under it, the site name on every card and the channel
QR code on every page. Each set has its own page with the PDF, a preview picture, three ways to
play and the cartoon that says the words.

The sets are in data/flashcards.json. Pictures are drawn by this script (colour blobs, shapes,
numbers with dots) or, for "photo" sets, taken from files in img/cards/ (crops of our own
episodes). Never clip-art from outside.

Pages: /flashcards/, /es/tarjetas/, /pt/flashcards/ (built from the episode page of the same
language, like the word pages). Files: /dl/<name>.pdf and /img/flashcards/<name>.png.
A PDF is only made again when its set changes (data/flashcards_built.json), so runs are quiet.
Off switch: data/PAUSE_FLASHCARDS. Never stops the site.
"""
import datetime
import hashlib
import html
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://learnwithian.com"
PAUSE = ROOT / "data" / "PAUSE_FLASHCARDS"
DATA = ROOT / "data" / "flashcards.json"
BUILT = ROOT / "data" / "flashcards_built.json"
FONTS = Path(__file__).resolve().parent / "fonts"
QR = Path(__file__).resolve().parent / "assets" / "qr-channel.png"
VERSION = "2"
LANGS = ("en", "es", "pt")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402

DIR = {l: langs.cards_dir(l) for l in langs.ALL}
WDIR = {l: langs.words_dir(l) for l in langs.EXTRA}
LABEL = langs.NAME
INK, BERRY, SOFT, LINE = "#1d2b45", "#ec4f7b", "#5b6478", "#c9d0dd"
PALETTE = ["#ec4f7b", "#2f8fe6", "#ffb321", "#3fae5a", "#8e5ce6", "#f76b15", "#16b3a6", "#e5484d"]
T = {
    "en": dict(home="Home", homeurl="/", free="FREE", age="Ages 2 to 6", h_get="Download and print", btn="Download the free PDF",
               note="A4 or Letter paper. Print, cut on the dotted lines and play. Thicker paper lasts longer.",
               h_cards="The {n} cards", cols=("English",), h_play="3 ways to play", h_watch="Hear the words in the cartoon",
               watch="Watch the full episode free on YouTube", more="More free flashcards", upd="Updated",
               alt="{h1}: preview of the PDF", top="{topic} flashcards · print, cut on the dotted lines and play · ages 2 to 6",
               scan=("Scan to watch", "Ian on YouTube"), sub="Free English cartoons for ages 2 to 6",
               also=("/first-100-english-words.html", "First 100 English words for toddlers")),
    "es": dict(home="Inicio", homeurl="/es/", free="GRATIS", age="De 2 a 6 años", h_get="Descargar e imprimir", btn="Descargar el PDF gratis",
               note="Papel A4 o carta. Imprime, recorta por las líneas punteadas y a jugar. En cartulina duran más.",
               h_cards="Las {n} tarjetas", cols=("Inglés", "Español"), h_play="3 formas de jugar", h_watch="Escucha las palabras en el dibujo animado",
               watch="Mira el episodio completo gratis en YouTube", more="Más tarjetas gratis para imprimir", upd="Actualizado",
               alt="{h1}: vista previa del PDF", top="Tarjetas: {topic} en inglés · imprime, recorta por las líneas y juega · de 2 a 6 años",
               scan=("Escanea y mira", "Ian en YouTube"), sub="Dibujos animados gratis en inglés, de 2 a 6 años",
               wordpage="Lista de palabras con pronunciación", also=("/es/primeras-100-palabras-en-ingles.html", "Primeras 100 palabras en inglés")),
    "pt": dict(home="Início", homeurl="/pt/", free="GRÁTIS", age="De 2 a 6 anos", h_get="Baixar e imprimir", btn="Baixar o PDF grátis",
               note="Papel A4 ou carta. Imprima, recorte nas linhas pontilhadas e brinque. Em papel mais grosso dura mais.",
               h_cards="Os {n} cartões", cols=("Inglês", "Português"), h_play="3 jeitos de brincar", h_watch="Ouça as palavras no desenho",
               watch="Assista ao episódio completo grátis no YouTube", more="Mais flashcards grátis para imprimir", upd="Atualizado",
               alt="{h1}: prévia do PDF", top="Flashcards: {topic} em inglês · imprima, recorte nas linhas e brinque · de 2 a 6 anos",
               scan=("Escaneie e assista", "Ian no YouTube"), sub="Desenhos grátis em inglês, de 2 a 6 anos",
               wordpage="Lista de palavras com pronúncia", also=("/pt/primeiras-100-palavras-em-ingles.html", "Primeiras 100 palavras em inglês")),
}
T = langs.ui("flashcards", T)
for _l in T:
    T[_l]["homeurl"] = "/" + langs.prefix(_l)
    T[_l]["also"] = (langs.first_path(_l), T[_l]["also"][1])
_AV = {}


def avail(st):
    """Languages this set exists in: English, Spanish, Portuguese, plus each translated language that is ready."""
    if st["id"] not in _AV:
        _AV[st["id"]] = list(LANGS) + [l for l in langs.SHOWN if l in T and isinstance(st.get(l), dict) and st[l].get("slug")
                                       and all(c.get(l) for c in st["cards"]) and base_page(l, st).exists()]
    return _AV[st["id"]]


CSS = """<!--X:FCCSS--><style>
.fcprev{display:block;max-width:420px;margin:0 auto 14px}
.fcprev img{display:block;width:100%;height:auto;border:3px solid var(--line);border-radius:16px;background:#fff}
.fcget{text-align:center}
.fcget a.btn{color:#fff;text-decoration:none}
.fclist{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:8px 16px}
.fclist li{padding:6px 0;border-top:2px solid var(--line)}
.fclist .en{font-family:var(--display);font-weight:800;font-size:24px;color:#ec4f7b;display:block}
</style><!--/X:FCCSS-->"""


def esc(s):
    return html.escape(str(s), quote=True)


def today():
    return (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=4)).date().isoformat()


def clean(s):
    return re.sub(r"<(?!/?b>)[^>]*>", "", str(s))


def plain(s):
    return html.unescape(re.sub(r"<[^>]+>", "", str(s)))


def url(lang, st):
    return f"{SITE}/{DIR[lang]}/{st[lang]['slug']}.html"


def base_page(lang, st):
    return ROOT / ("" if lang == "en" else lang) / "ep" / f"{st['episode']}.html"


def live_sets():
    if not DATA.exists():
        return []
    return [s for s in json.loads(DATA.read_text(encoding="utf-8"))
            if s.get("live_from", "9999") <= today() and all(base_page(l, s).exists() for l in LANGS)]


# ---------- the PDF ----------
S = 2  # draw at double size, then shrink: smooth edges
PW, PH = 1240, 1754  # A4 at 150 dpi
CW, CH, GAP, LEFT, TOP = 560, 740, 20, 50, 60


def font(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(str(FONTS / name), size * S)


def text_c(d, cx, y, s, f, fill):
    w = d.textlength(s, font=f)
    d.text((cx * S - w / 2, y * S), s, font=f, fill=fill)


def fit(d, s, name, size, maxw):
    f = font(name, size)
    while d.textlength(s, font=f) > maxw * S and size > 30:
        size -= 4
        f = font(name, size)
    return f


def shape_points(kind, cx, cy, r):
    if kind == "triangle":
        return [(cx, cy - r), (cx + r * 1.05, cy + r * 0.85), (cx - r * 1.05, cy + r * 0.85)]
    if kind == "diamond":
        return [(cx, cy - r * 1.1), (cx + r * 0.8, cy), (cx, cy + r * 1.1), (cx - r * 0.8, cy)]
    if kind == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r * 1.12 if i % 2 == 0 else r * 0.5
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        return pts
    if kind == "heart":
        pts = []
        for i in range(120):
            t = 2 * math.pi * i / 120
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((cx + x * r / 15, cy - y * r / 15 - r * 0.08))
        return pts
    return []


def draw_picture(d, st, card, i, x, y):
    """The picture area of one card: x, y = top left of the card (page units)."""
    from PIL import Image
    cx, cy, r = x + CW / 2, y + 250, 170
    kind, v = st["kind"], card["v"]
    box = lambda a, b, c, e: [a * S, b * S, c * S, e * S]
    if kind == "color":
        d.ellipse(box(cx - r - 20, cy - r, cx + r + 20, cy + r), fill=v, outline=INK, width=7 * S)
        d.ellipse(box(cx + r - 40, cy - r - 30, cx + r + 40, cy - r + 50), fill=v, outline=INK, width=7 * S)
        d.ellipse(box(cx - r - 50, cy + r - 60, cx - r + 10, cy + r), fill=v, outline=INK, width=7 * S)
    elif kind == "shape":
        col = PALETTE[i % len(PALETTE)]
        if v == "circle":
            d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=col, outline=INK, width=8 * S)
        elif v == "oval":
            d.ellipse(box(cx - r * 1.25, cy - r * 0.78, cx + r * 1.25, cy + r * 0.78), fill=col, outline=INK, width=8 * S)
        elif v == "square":
            d.rectangle(box(cx - r, cy - r, cx + r, cy + r), fill=col, outline=INK, width=8 * S)
        elif v == "rectangle":
            d.rectangle(box(cx - r * 1.3, cy - r * 0.75, cx + r * 1.3, cy + r * 0.75), fill=col, outline=INK, width=8 * S)
        else:
            pts = [(px * S, py * S) for px, py in shape_points(v, cx, cy, r)]
            d.polygon(pts, fill=col, outline=INK, width=8 * S)
    elif kind == "number":
        n = int(v)
        text_c(d, cx, y + 20, str(n), font("Baloo2-ExtraBold.ttf", 230), PALETTE[i % len(PALETTE)])
        rows = [n] if n <= 5 else [5, n - 5]
        dr = 30
        for ri, cnt in enumerate(rows):
            yy = y + 345 + ri * 80
            x0 = cx - (cnt - 1) * 40
            for k in range(cnt):
                d.ellipse(box(x0 + k * 80 - dr, yy - dr, x0 + k * 80 + dr, yy + dr), fill="#ffb321", outline=INK, width=5 * S)
    elif kind == "photo":
        p = ROOT / "img" / "cards" / str(v)
        im = Image.open(p).convert("RGB")
        side = 400
        im = im.resize((side * S, side * S))
        mask = Image.new("L", im.size, 0)
        from PIL import ImageDraw
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, side * S, side * S], radius=40 * S, fill=255)
        d._image.paste(im, (int((cx - side / 2) * S), int((y + 50) * S)), mask)  # d._image: the page being drawn
        d.rounded_rectangle(box(cx - side / 2, y + 50, cx + side / 2, y + 50 + side), radius=40 * S, outline=INK, width=6 * S)


def render(st, lang):
    """The pages of one set as PIL images (A4, 150 dpi)."""
    from PIL import Image, ImageDraw
    t, d0 = T[lang], st[lang]
    cards, pages = st["cards"], []
    qr = Image.open(QR).convert("RGB").resize((120 * S, 120 * S), Image.NEAREST)
    for p0 in range(0, len(cards), 4):
        img = Image.new("RGB", (PW * S, PH * S), "#ffffff")
        d = ImageDraw.Draw(img)
        text_c(d, PW / 2, 22, t["top"].format(topic=d0["topic"]), font("AtkinsonHyperlegible-Bold.ttf", 22), SOFT)
        for k, card in enumerate(cards[p0:p0 + 4]):
            x = LEFT + (k % 2) * (CW + GAP)
            y = TOP + (k // 2) * (CH + GAP)
            d.rounded_rectangle([x * S, y * S, (x + CW) * S, (y + CH) * S], radius=40 * S, fill="#ffffff", outline=INK, width=6 * S)
            draw_picture(d, st, card, p0 + k, x, y)
            cx = x + CW / 2
            f = fit(d, card["en"], "Baloo2-ExtraBold.ttf", 120, CW - 60)
            if lang == "en":
                text_c(d, cx, y + 520, card["en"], f, BERRY)
            else:
                text_c(d, cx, y + 480, card["en"], f, BERRY)
                text_c(d, cx, y + 632, card[lang], fit(d, card[lang], "AtkinsonHyperlegible-Bold.ttf", 46, CW - 60), SOFT)
            text_c(d, cx, y + CH - 40, "learnwithian.com", font("AtkinsonHyperlegible-Bold.ttf", 18), "#9aa3b5")
        # dotted cut lines between the cards
        midx, midy = LEFT + CW + GAP / 2, TOP + CH + GAP / 2
        for yy in range(TOP, TOP + 2 * CH + GAP, 16):
            d.line([midx * S, yy * S, midx * S, (yy + 7) * S], fill=LINE, width=2 * S)
        for xx in range(LEFT, LEFT + 2 * CW + GAP, 16):
            d.line([xx * S, midy * S, (xx + 7) * S, midy * S], fill=LINE, width=2 * S)
        # footer: name, site, QR
        fy = TOP + 2 * CH + GAP + 14
        d.text((LEFT * S, fy * S), "LEARN WITH IAN", font=font("Baloo2-ExtraBold.ttf", 40), fill=BERRY)
        d.text((LEFT * S, (fy + 58) * S), "learnwithian.com  ·  " + t["sub"], font=font("AtkinsonHyperlegible-Bold.ttf", 22), fill=INK)
        img.paste(qr, ((PW - LEFT - 120) * S, (fy - 4) * S))
        f2 = font("AtkinsonHyperlegible-Bold.ttf", 20)
        for li, line in enumerate(t["scan"]):
            w = d.textlength(line, font=f2)
            d.text(((PW - LEFT - 136) * S - w, (fy + 30 + li * 28) * S), line, font=f2, fill=INK)
        pages.append(img.resize((PW, PH), Image.LANCZOS))
    return pages


def make_files(st, lang, built):
    """Write the PDF and the preview picture when missing or when the set changed. Returns True if written."""
    name = st[lang]["file"]
    pdf, png = ROOT / "dl" / f"{name}.pdf", ROOT / "img" / "flashcards" / f"{name}.png"
    cards = [{k: v for k, v in c.items() if k == lang or k not in langs.NEW} for c in st["cards"]]  # a new language must not remake the other PDFs
    sig = hashlib.sha1(json.dumps([VERSION, lang, st["kind"], cards, st[lang]["topic"]], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if pdf.exists() and png.exists() and built.get(name) == sig:
        return False
    pages = render(st, lang)
    pdf.parent.mkdir(parents=True, exist_ok=True)
    png.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(pdf, "PDF", resolution=150.0, save_all=True, append_images=pages[1:], title=plain(st[lang]["h1"]), author="Learn with Ian")
    pages[0].save(png, "PNG", optimize=True)
    built[name] = sig
    return True


# ---------- the page ----------
def build(st, lang, sets):
    d, t = st[lang], T[lang]
    base = base_page(lang, st).read_text(encoding="utf-8")
    head, rest = base.split("<main", 1)
    after = rest.split("</main>", 1)[1]
    me, n = url(lang, st), len(st["cards"])
    pdf, png = f"/dl/{d['file']}.pdf", f"/img/flashcards/{d['file']}.png"
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(d['title'])}</title>", head, flags=re.S)
    head = re.sub(r'<meta name="description"[^>]*>', f'<meta name="description" content="{esc(d["desc"])}">', head)
    head = re.sub(r'<link rel="canonical"[^>]*>', f'<link rel="canonical" href="{me}">', head)
    head = re.sub(r'<meta property="og:url"[^>]*>', f'<meta property="og:url" content="{me}">', head)
    head = re.sub(r'<meta property="og:title"[^>]*>', f'<meta property="og:title" content="{esc(d["title"])}">', head)
    head = re.sub(r'<meta property="og:description"[^>]*>', f'<meta property="og:description" content="{esc(d["desc"])}">', head)
    head = re.sub(r'<meta property="og:image(?::width|:height)?"[^>]*>\s*', "", head)
    head = re.sub(r'<link rel="alternate" hreflang[^>]*>\s*', "", head)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", head, flags=re.S)
    head = re.sub(r"<!--X:(WORDCSS|FCCSS)-->.*?<!--/X:\1-->", "", head, flags=re.S)
    alts = "".join(f'<link rel="alternate" hreflang="{l}" href="{url(l, st)}">' for l in avail(st))
    alts += f'<link rel="alternate" hreflang="x-default" href="{url("en", st)}">'
    og = (f'<meta property="og:image" content="{SITE}{png}"><meta property="og:image:width" content="{PW}">'
          f'<meta property="og:image:height" content="{PH}">')
    head = head.replace("</head>", og + alts + CSS + "</head>", 1)
    ld = {"@context": "https://schema.org", "@type": "LearningResource", "name": plain(d["h1"]), "description": d["desc"], "inLanguage": lang,
          "learningResourceType": "Flashcards", "educationalLevel": "Preschool", "typicalAgeRange": "2-6", "isAccessibleForFree": True,
          "url": me, "image": SITE + png, "teaches": "English vocabulary", "dateModified": st.get("updated") or st.get("live_from"),
          "encoding": {"@type": "MediaObject", "contentUrl": SITE + pdf, "encodingFormat": "application/pdf"},
          "provider": {"@type": "Organization", "name": "Learn with Ian", "url": SITE + "/"}}
    head += f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    bar = '<!--X:LANG--><div class="langbar noprint"><span aria-hidden="true">🌎</span> ' + " · ".join(
        f"<b>{LABEL[l]}</b>" if l == lang else f'<a href="/{DIR[l]}/{st[l]["slug"]}.html" hreflang="{l}" lang="{l}">{LABEL[l]}</a>' for l in avail(st)
    ) + "</div><!--/X:LANG-->"
    after = re.sub(r"<!--X:LANG-->.*?<!--/X:LANG-->", "", after, flags=re.S)
    head = re.sub(r"<!--X:LANG-->.*?<!--/X:LANG-->", lambda m: bar, head, flags=re.S)
    yt = re.search(r"embed/([A-Za-z0-9_-]{11})", base)
    eplink = ("/ep/" if lang == "en" else f"/{lang}/ep/") + st["episode"] + ".html"
    rows = "".join(f'<li><span class="en" lang="en">{esc(c["en"])}</span>{"" if lang == "en" else esc(c[lang])}</li>' for c in st["cards"])
    links = []
    if lang in WDIR and st.get("words"):
        import words  # the word page of the same topic
        for e in words.live_entries():
            if e["es"]["slug"] == st["words"] and lang in words.avail(e):
                links.append(f'<a href="/{WDIR[lang]}/{e[lang]["slug"]}.html">{t["wordpage"]}: {esc(e[lang]["topic"])}</a>')
    links += [f'<a href="/{DIR[lang]}/{o[lang]["slug"]}.html">{esc(plain(o[lang]["h1"]))}</a>' for o in sets if o is not st and lang in avail(o)]
    if langs.first_ready(lang):
        links.append(f'<a href="{t["also"][0]}">{t["also"][1]}</a>')
    sm = re.search(r'<section class="signup noprint">.*?</section>', base, re.S)
    video = (f'''<section class="sbox"><h2>{t["h_watch"]}</h2>
    <div class="player"><iframe src="https://www.youtube-nocookie.com/embed/{yt.group(1)}?rel=0" title="Learn with Ian" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>
    <p style="margin-top:10px"><a href="https://www.youtube.com/watch?v={yt.group(1)}">{t["watch"]}</a></p></section>''' if yt else "")
    main = f'''<main class="wrap xpage">
  <p class="crumbs"><a href="{t["homeurl"]}">{t["home"]}</a> › <a href="{eplink}">{esc(d["topic"])}</a></p>
  <span class="badge-free">{t["free"]}</span>
  <h1>{esc(d["h1"])}</h1>
  <p class="lead">{esc(d["lead"])}</p>
  <p>{clean(d["answer"])}</p>
  <p style="margin-top:10px"><span class="badge-free">{t["age"]}</span></p>
  <section class="sbox fcget"><h2>{t["h_get"]}</h2>
    <a class="fcprev" href="{pdf}"><img src="{png}" alt="{esc(t["alt"].format(h1=plain(d["h1"])))}" width="{PW}" height="{PH}" loading="lazy"></a>
    <p><a class="btn btn-green" href="{pdf}">{t["btn"]}</a></p>
    <p style="font-size:15px;color:var(--ink-soft)">{t["note"]}</p></section>
  <section class="sbox"><h2>{t["h_cards"].format(n=n)}</h2><ul class="fclist">{rows}</ul></section>
  <section class="sbox"><h2>{t["h_play"]}</h2><ul>{"".join(f"<li>{clean(x)}</li>" for x in d["tips"])}</ul></section>
  {video}
  <section class="sbox"><h2>{t["more"]}</h2><ul>{"".join(f"<li>{x}</li>" for x in links)}</ul>
  <p style="font-size:13px;color:var(--ink-soft)">{t["upd"]}: {esc(st.get("updated") or st.get("live_from"))}</p></section>
  {sm.group(0) if sm else ""}
</main>'''
    return head + main + after


# ---------- Pinterest ----------
PLAN = ROOT / "data" / "pins_auto.json"
PIN_BOARD = {"es": "es-ingles", "pt": "pt-ingles"}  # a translated language gets Pins once it has a board (langs.CFG "board")
PIN_BOARD.update({l: langs.CFG[l]["board"] for l in langs.SHOWN if langs.CFG[l].get("board")})


def make_pin(st, lang, dest):
    """A 1000x1500 Pinterest picture: the title, a FREE label and the first page of the set."""
    from PIL import Image, ImageDraw
    t, d0 = T[lang], st[lang]
    page = Image.open(ROOT / "img" / "flashcards" / f"{d0['file']}.png").convert("RGB")
    W, H = 1000, 1500
    img = Image.new("RGB", (W * S, H * S), "#fff9ef")
    d = ImageDraw.Draw(img)
    words, lines, cur = plain(d0["h1"]).split(), [], ""
    f = font("Baloo2-ExtraBold.ttf", 62)
    for w in words:
        if d.textlength((cur + " " + w).strip(), font=f) > (W - 100) * S and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    y = 36
    for line in lines[:3]:
        text_c(d, W / 2, y, line, f, INK)
        y += 70
    pill = (f'{t["free"]} PDF' if lang == "en" else f'PDF {t["free"]}') + f'  ·  {t["age"]}'
    fp = font("AtkinsonHyperlegible-Bold.ttf", 30)
    pw = d.textlength(pill, font=fp) / S + 60
    d.rounded_rectangle([(W / 2 - pw / 2) * S, (y + 14) * S, (W / 2 + pw / 2) * S, (y + 70) * S], radius=28 * S, fill="#3fae5a", outline=INK, width=4 * S)
    text_c(d, W / 2, y + 22, pill, fp, "#ffffff")
    top = y + 96
    ph = H - top - 30
    pwid = int(ph * PW / PH)
    small = page.resize((pwid * S, ph * S), Image.LANCZOS)
    x0 = (W - pwid) // 2
    img.paste(small, (x0 * S, top * S))
    d.rounded_rectangle([x0 * S, top * S, (x0 + pwid) * S, (top + ph) * S], radius=6 * S, outline=INK, width=5 * S)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.resize((W, H), Image.LANCZOS).save(dest, "JPEG", quality=88)


def plan_pins(sets):
    """One Pin per set and language, one a day per language, after the Pins already planned."""
    if not PLAN.exists():
        return 0
    doc = json.loads(PLAN.read_text(encoding="utf-8"))
    have = {p["id"] for p in doc["pins"]}
    last = {}
    for p in doc["pins"]:
        last[p["lang"]] = max(last.get(p["lang"], ""), p["date"])
    start = (datetime.date.fromisoformat(today()) + datetime.timedelta(days=1)).isoformat()
    made = 0
    for st in sets:
        for lang in [l for l in avail(st) if l in LANGS or l in PIN_BOARD]:
            pid = f'flash-{st["id"]}-{lang}'
            if pid in have or not (ROOT / "img" / "flashcards" / f"{st[lang]['file']}.png").exists():
                continue
            try:
                make_pin(st, lang, ROOT / "img" / "pins" / f"{pid}.jpg")
            except Exception as ex:
                print("flashcards: pin not made", pid, "->", repr(ex))
                continue
            first = today() if lang not in LANGS else start  # a new board needs one Pin in its feed to be connected
            day = first if not last.get(lang) else max(start, (datetime.date.fromisoformat(last[lang]) + datetime.timedelta(days=1)).isoformat())
            last[lang] = day
            doc["pins"].append({"id": pid, "lang": lang, "date": day, "topic": "flashcards-" + st["id"], "episode": st["episode"],
                                "board": PIN_BOARD.get(lang) or st.get("board", "basics"), "title": plain(st[lang]["h1"])[:100],
                                "description": st[lang]["desc"][:480], "link": url(lang, st) + "?pin=flash", "img": f"/img/pins/{pid}.jpg"})
            made += 1
    if made:
        PLAN.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return made


def main():
    if PAUSE.exists():
        print("flashcards: paused (data/PAUSE_FLASHCARDS)")
        return
    sets = live_sets()
    built = json.loads(BUILT.read_text()) if BUILT.exists() else {}
    known, made, pages, urls = dict(built), 0, 0, []
    for st in sets:  # a translated language never stops the three main ones: try it first, drop it if it fails
        good = list(LANGS)
        for l in avail(st)[len(LANGS):]:
            try:
                made += make_files(st, l, built)
                if not (ROOT / "dl" / f"{st[l]['file']}.pdf").exists():
                    raise RuntimeError("no PDF yet")
                build(st, l, sets)
                good.append(l)
            except Exception as ex:
                print("flashcards: not built in", l, st.get("id"), "->", repr(ex)[:120])
        _AV[st["id"]] = good
    for st in sets:
        try:
            for l in LANGS:
                try:
                    made += make_files(st, l, built)
                except Exception as ex:  # no Pillow on this runner, or a missing picture: keep the files we have
                    print("flashcards: file not made", st["id"], l, "->", repr(ex))
                if not (ROOT / "dl" / f"{st[l]['file']}.pdf").exists():
                    raise RuntimeError("no PDF yet")
            for l in avail(st):
                out = ROOT / DIR[l] / f"{st[l]['slug']}.html"
                page = build(st, l, sets)
                out.parent.mkdir(parents=True, exist_ok=True)
                if not out.exists() or out.read_text(encoding="utf-8") != page:
                    out.write_text(page, encoding="utf-8")
                urls.append(url(l, st))
                pages += 1
        except Exception as ex:
            print("flashcards: SKIPPED", st.get("id"), "->", repr(ex))
    if built != known:
        BUILT.write_text(json.dumps(built, indent=1, sort_keys=True))
    sm = ROOT / "sitemap.xml"
    if sm.exists() and urls:
        text = sm.read_text()
        add = "".join(f"  <url><loc>{u}</loc><priority>0.8</priority></url>\n" for u in urls if f"<loc>{u}</loc>" not in text)
        if add:
            sm.write_text(text.replace("</urlset>", add + "</urlset>"))
    try:
        pins = plan_pins(sets)
    except Exception as ex:
        pins = 0
        print("flashcards: pins skipped ->", repr(ex))
    print(f"flashcards: {pages} pages for {len(sets)} sets, {made} files made, {pins} new Pins planned")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never stop the site
        print("flashcards: failed, site untouched:", repr(e))
