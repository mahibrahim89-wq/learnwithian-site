"""Builds the guide pages from data/guides.json (scripts/guides_write.py writes them).

/guides/<slug>.html, /es/guias/<slug>.html, /pt/guias/<slug>.html. Made from a real activity page so
they look like the rest of the site. Linked from the activities page (scripts/weave.py, inside the
existing topic list) or, for general questions, from the first 100 words page. Never stops the site.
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
GDIR = {l: langs.guides_dir(l) for l in langs.ALL}
LABEL = langs.NAME
T = {
    "en": dict(home="Home", hub="Activities", steps="Step by step", tips="Tips", watch="Watch the free episode",
               faq="Questions parents ask", src="Source", upd="Updated", age="Ages 2 to 6", free="FREE"),
    "es": dict(home="Inicio", hub="Actividades", steps="Paso a paso", tips="Consejos", watch="Mira el episodio gratis",
               faq="Preguntas frecuentes", src="Fuente", upd="Actualizado", age="De 2 a 6 años", free="GRATIS"),
    "pt": dict(home="Início", hub="Atividades", steps="Passo a passo", tips="Dicas", watch="Assista ao episódio grátis",
               faq="Perguntas frequentes", src="Fonte", upd="Atualizado", age="De 2 a 6 anos", free="GRÁTIS"),
}


T = langs.ui("guides", T)
_AV = {}


def avail(g):
    """Languages this guide exists in: English, Spanish, Portuguese, plus each translated language that is ready."""
    k = g.get("id") or id(g)
    if k not in _AV:
        _AV[k] = ["en", "es", "pt"] + [l for l in langs.SHOWN if l in T and isinstance(g.get(l), dict) and g[l].get("slug") and base_page(l)]
    return _AV[k]


def esc(s):
    return html.escape(html.unescape(s or ""), quote=True)


def plain(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or ""))


def rich(s):
    """Text with only <b> kept (the writer may bold the English words)."""
    return esc(s).replace("&lt;b&gt;", "<b>").replace("&lt;/b&gt;", "</b>")


def url(lang, g):
    return f"/{GDIR[lang]}/{g[lang]['slug']}.html"


def load():
    try:
        return json.loads((ROOT / "data" / "guides.json").read_text(encoding="utf-8"))
    except Exception:
        return []


def base_page(lang):
    for f in sorted((ROOT / PREFIX[lang] / "play").glob("*.html")):
        if f.name != "index.html":
            return f.read_text(encoding="utf-8")
    return None


def build(g, lang, base):
    d, t = g[lang], T[lang]
    head, rest = base.split("<main", 1)
    after = rest.split("</main>", 1)[1]
    me = SITE + url(lang, g)
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(d['title'])}</title>", head, flags=re.S)
    for k, v in (('name="description"', d["desc"]), ('property="og:description"', d["desc"]), ('property="og:title"', d["title"]), ('property="og:url"', me), ('property="og:type"', "article")):
        head = re.sub(rf'<meta {k}[^>]*>', f'<meta {k} content="{esc(v)}">', head)
    head = re.sub(r'<link rel="canonical"[^>]*>', f'<link rel="canonical" href="{me}">', head)
    head = re.sub(r'<link rel="alternate" hreflang[^>]*>\s*', "", head)
    head = head.replace("</head>", "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{url(l, g)}">' for l in avail(g))
                        + f'<link rel="alternate" hreflang="x-default" href="{SITE}{url("en", g)}">' + "</head>", 1)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", head, flags=re.S)
    graph = [{"@type": "Article", "headline": d["h1"], "description": d["desc"], "inLanguage": lang, "url": me,
              "datePublished": g.get("written", ""), "dateModified": g.get("written", ""),
              "author": {"@type": "Organization", "name": "Learn with Ian", "url": SITE + "/about.html"},
              "publisher": {"@type": "Organization", "name": "Learn with Ian", "url": SITE + "/"},
              "audience": {"@type": "Audience", "audienceType": "Parents and preschool teachers of children ages 2 to 6"}},
             {"@type": "FAQPage", "inLanguage": lang, "mainEntity": [
                 {"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in d["faq"]]}]
    if g.get("ytid"):
        graph.append({"@type": "VideoObject", "name": g.get("ep_title", ""), "description": d["desc"],
                      "thumbnailUrl": f"https://i.ytimg.com/vi/{g['ytid']}/hqdefault.jpg", "uploadDate": g.get("written", ""),
                      "embedUrl": f"https://www.youtube-nocookie.com/embed/{g['ytid']}"})
    head += f'<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)}</script>\n'
    bar = '<!--X:LANG--><div class="langbar noprint"><span aria-hidden="true">🌎</span> ' + " · ".join(
        f"<b>{LABEL[l]}</b>" if l == lang else f'<a href="{url(l, g)}" hreflang="{l}" lang="{l}">{LABEL[l]}</a>' for l in avail(g)) + "</div><!--/X:LANG-->"
    head = re.sub(r"<!--X:LANG-->.*?<!--/X:LANG-->", lambda m: bar, head, flags=re.S).replace(' aria-current="page"', "")
    fact = ""
    if d.get("fact") and d.get("fact_src"):
        fact = f'<p style="margin-top:8px">{rich(d["fact"])} ({t["src"]}: <a href="{esc(d["fact_src"]["url"])}" rel="noopener">{esc(d["fact_src"]["name"])}</a>)</p>'
    video = ""
    if g.get("ytid"):
        video = (f'<section class="sbox"><h2>{t["watch"]}</h2><div class="player"><iframe src="https://www.youtube-nocookie.com/embed/{g["ytid"]}?rel=0" '
                 f'title="{esc(g.get("ep_title", ""))}" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
                 f'<p style="margin-top:10px"><a href="/{PREFIX[lang] if (ROOT / PREFIX[lang] / "ep" / (g["episode"] + ".html")).exists() else ""}ep/{g["episode"]}.html">{esc(g.get("ep_title", ""))}</a></p></section>')
    sm = re.search(r'<section class="signup noprint">.*?</section>', base, re.S)
    main = f'''<main class="wrap xpage">
  <p class="crumbs"><a href="/{PREFIX[lang]}">{t["home"]}</a> › <a href="/{PREFIX[lang]}play/">{t["hub"]}</a></p>
  <span class="badge-free">{t["free"]}</span> <span class="badge-free" style="background:var(--sun);color:var(--ink)">{t["age"]}</span>
  <h1>{esc(d["h1"])}</h1>
  <p class="lead">{rich(d["answer"])}</p>
  {fact}
  <p style="margin-top:6px;font-size:.85em;opacity:.75">{t["upd"]}: {g.get("written", "")}</p>
  <section class="sbox"><h2>{t["steps"]}</h2><ol>{"".join(f"<li>{rich(x)}</li>" for x in d["steps"])}</ol></section>
  <section class="sbox"><h2>{t["tips"]}</h2><ul>{"".join(f"<li>{rich(x)}</li>" for x in d["tips"])}</ul></section>
  {video}
  <section class="sbox"><h2>{t["faq"]}</h2>{"".join(f"<h3>{rich(q)}</h3><p>{rich(a)}</p>" for q, a in d["faq"])}</section>
  {sm.group(0) if sm else ""}
</main>'''
    return head + main + after


def main():
    guides = load()
    if not guides:
        print("guides: none yet")
        return
    sm = ROOT / "sitemap.xml"
    smt = sm.read_text() if sm.exists() else ""
    n = 0
    for g in guides:  # a translated language never stops the three main ones: try it first, drop it if it fails
        good = avail(g)[:3]
        for l in avail(g)[3:]:
            try:
                build(g, l, base_page(l))
                good.append(l)
            except Exception as e:
                print("guides: not built in", l, g.get("id"), repr(e)[:120])
        _AV[g.get("id") or id(g)] = good
    for lang in PREFIX:
        base = base_page(lang)
        if not base:
            continue
        for g in guides:
            if lang not in avail(g):
                continue
            try:
                page = build(g, lang, base)
            except Exception as e:
                print("guides: skipped", g.get("id"), lang, repr(e)[:120])
                continue
            out = ROOT / url(lang, g).lstrip("/")
            out.parent.mkdir(parents=True, exist_ok=True)
            if not out.exists() or out.read_text(encoding="utf-8") != page:
                out.write_text(page, encoding="utf-8")
            n += 1
            u = SITE + url(lang, g)
            if smt and f"<loc>{u}</loc>" not in smt:
                smt = smt.replace("</urlset>", f"  <url><loc>{u}</loc><priority>0.7</priority></url>\n</urlset>")
    if smt:
        sm.write_text(smt)
    print(f"guides: built {n} pages")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("guides: failed, site untouched:", repr(e))
