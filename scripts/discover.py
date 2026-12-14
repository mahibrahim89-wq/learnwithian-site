"""Google Discover + Google Images extras (2 Dec 2026). Nothing here changes how a page looks.

Google Discover (the feed on Android phones and in the Google app) only shows a page with a big
picture when the page (1) allows large previews and (2) names a picture at least 1200 px wide.
Google Images needs to know which pictures belong to which page.

For every page of the site this script:
1. adds <meta name="robots" content="max-image-preview:large"> (never touches a noindex page);
2. adds og:image (the 1280 px picture of the page's own video, else the home picture), its size,
   and the large Twitter card, when the page has none;
3. adds "image" to the page's structured data when it has none;
4. on Spanish and Portuguese pages, describes the free worksheet picture in that language;
5. adds <link rel="canonical"> with the page's own address when the page has none;
6. lists every picture hosted on the site (worksheets, games, flashcards) in sitemap.xml under its page.

Runs last in every site workflow. Safe to run many times. Off switch: data/PAUSE_DISCOVER.
Never stops the site.
"""
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://learnwithian.com"
PAUSE = ROOT / "data" / "PAUSE_DISCOVER"
CACHE = ROOT / "data" / "thumbs.json"
ROBOTS = '<meta name="robots" content="max-image-preview:large">'
LD_TYPES = {"LearningResource", "Article", "AboutPage", "WebPage", "CollectionPage", "WebSite", "ItemList", "Organization"}
ALT = {"es": "Hoja para imprimir gratis: {t} (inglés para niños de 2 a 6 años)",
       "pt": "Folha para imprimir grátis: {t} (inglês para crianças de 2 a 6 anos)"}
sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402

ALT = langs.ui("discover", ALT)  # the translated languages: data/ui/discover.json (lang_fill.py)


def pages():
    skip = {".git", "node_modules", "scripts", "data", "program"}
    return [p for p in sorted(ROOT.rglob("*.html"))
            if not skip & set(p.relative_to(ROOT).parts) and p.name[:6] != "google"]


def best_thumb(ytid, cache):
    """The biggest picture YouTube has for this video: (url, width, height)."""
    if ytid in cache:
        return tuple(cache[ytid])
    big = f"https://i.ytimg.com/vi/{ytid}/maxresdefault.jpg"
    try:
        req = urllib.request.Request(big, headers={"User-Agent": "Mozilla/5.0 (learnwithian-site-updater)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            ok = r.status == 200 and len(r.read()) > 5000
        cache[ytid] = [big, 1280, 720] if ok else [f"https://i.ytimg.com/vi/{ytid}/hqdefault.jpg", 480, 360]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            cache[ytid] = [f"https://i.ytimg.com/vi/{ytid}/hqdefault.jpg", 480, 360]
        else:
            return (big, 1280, 720)  # could not check now: keep the usual one, do not remember it
    except Exception:
        return (big, 1280, 720)
    return tuple(cache[ytid])


def add_head(s, tag):
    return s.replace("</head>", tag + "\n</head>", 1)


def fix_ld(s, image):
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    if not m:
        return s
    try:
        data = json.loads(m.group(1))
    except Exception:
        return s
    node = data["@graph"][0] if isinstance(data, dict) and isinstance(data.get("@graph"), list) and data["@graph"] else data
    if not isinstance(node, dict) or node.get("image"):
        return s
    t = node.get("@type")
    types = set(t) if isinstance(t, list) else {t}
    if not types & LD_TYPES:
        return s
    node["image"] = image
    return s[:m.start(1)] + json.dumps(data, ensure_ascii=False) + s[m.end(1):]


def fix_page(p, default, cache):
    s = p.read_text(encoding="utf-8")
    before = s
    if "</head>" not in s:
        return False
    rob = re.search(r'<meta name="robots" content="([^"]*)"\s*/?>', s)
    if rob and "noindex" in rob.group(1).lower():
        return False
    if not rob:
        s = add_head(s, ROBOTS)
    elif "max-image-preview" not in rob.group(1):
        s = s.replace(rob.group(0), f'<meta name="robots" content="{rob.group(1)}, max-image-preview:large">', 1)

    # every page names its own address, so Google never has to pick between copies of it
    # (/ and /index.html, or the same page with ?pin=...). 14 Dec 2026: Search Console reported
    # "Duplicate without user-selected canonical" for pages that had no canonical tag.
    if 'rel="canonical"' not in s:
        rel = p.relative_to(ROOT).as_posix()
        rel = rel[:-len("index.html")] if rel.endswith("index.html") else rel
        s = add_head(s, f'<link rel="canonical" href="{SITE}/{rel}">')

    og = re.search(r'<meta property="og:image" content="([^"]+)"', s)
    if og:
        image, w, h = og.group(1), None, None
        if "maxresdefault" in image:
            w, h = 1280, 720
    else:
        yt = re.search(r"embed/([A-Za-z0-9_-]{11})", s)
        image, w, h = best_thumb(yt.group(1), cache) if yt else default
        s = add_head(s, f'<meta property="og:image" content="{image}">')
    if w and "og:image:width" not in s:
        s = add_head(s, f'<meta property="og:image:width" content="{w}"><meta property="og:image:height" content="{h}">')
    if 'name="twitter:card"' not in s:
        s = add_head(s, '<meta name="twitter:card" content="summary_large_image">')
    s = fix_ld(s, image)

    lang = p.relative_to(ROOT).parts[0]
    if lang in ALT:
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        title = html.unescape(re.sub(r"<[^>]+>", "", h1.group(1))).strip() if h1 else "Learn with Ian"

        def alt(m):
            tag = m.group(0)
            if 'src="/img/free/' in tag and re.search(r'alt="Free printable worksheet', tag):
                return re.sub(r'alt="[^"]*"', 'alt="' + html.escape(ALT[lang].format(t=title), quote=True) + '"', tag, count=1)
            return tag
        s = re.sub(r"<img\b[^>]*>", alt, s)
    if s != before:
        p.write_text(s, encoding="utf-8")
        return True
    return False


def image_sitemap():
    sm = ROOT / "sitemap.xml"
    if not sm.exists():
        return 0
    text = re.sub(r"<image:image>.*?</image:image>", "", sm.read_text(), flags=re.S)
    if "xmlns:image=" not in text:
        text = text.replace('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
                            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">', 1)
    count = 0

    def add(m):
        nonlocal count
        rel = m.group(1)[len(SITE):].lstrip("/") or "index.html"
        if rel.endswith("/"):
            rel += "index.html"
        page = ROOT / rel
        if not page.exists():
            return m.group(0)
        pics = sorted(set(re.findall(r'<img\b[^>]*\bsrc="(/img/(?:free|activities|flashcards)/[^"]+)"', page.read_text(encoding="utf-8"))))[:30]
        pics = [x for x in pics if (ROOT / x.lstrip("/")).exists()]
        count += len(pics)
        imgs = "".join(f"<image:image><image:loc>{SITE}{x}</image:loc></image:image>" for x in pics)
        return m.group(0).replace("</url>", imgs + "</url>", 1) if imgs else m.group(0)

    text = re.sub(r"<url><loc>([^<]+)</loc>.*?</url>", add, text)
    sm.write_text(text)
    return count


def main():
    if PAUSE.exists():
        print("discover: paused (data/PAUSE_DISCOVER)")
        return
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    known = dict(cache)
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    og = re.search(r'<meta property="og:image" content="([^"]+)"', home)
    default = (og.group(1), 1280, 720) if og and "maxresdefault" in og.group(1) else ((og.group(1), None, None) if og else None)
    changed = 0
    for p in pages():
        try:
            if default or re.search(r"embed/[A-Za-z0-9_-]{11}", p.read_text(encoding="utf-8")):
                changed += fix_page(p, default, cache)
        except Exception as e:
            print("discover: skipped", p.relative_to(ROOT), "->", repr(e))
    if cache != known:
        CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True))
    pics = image_sitemap()
    print(f"discover: {changed} pages updated, {pics} pictures in the sitemap")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never stop the site
        print("discover: failed, site untouched:", repr(e))
