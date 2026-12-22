"""The layout of free.html (22 Dec 2026, Mahmoud asked for a calmer page).

extras.py writes one free page per episode and activities.py adds three games per episode.
Shown one under another they made a page of about 90 phone screens. apply() puts everything of
one episode together: the page opens with a picture for each episode, and an episode opens alone.
Safe to run many times: it collects the cards wherever they are and builds the block again.
"""
import re

CSS = """<!--X:FREECSS--><style>
.fpick { margin-top: 26px; }
.fpick h2, .fview h2 { font-size: clamp(24px, 4vw, 34px); font-weight: 800; }
.pickgrid { margin-top: 14px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.pick { display: flex; flex-direction: column; gap: 4px; background: #fff; border: 2px solid var(--line); border-radius: 18px; padding: 8px 8px 12px; text-decoration: none; color: var(--ink); }
.pick:hover { border-color: var(--ink); }
.pick img { width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 12px; background: #f3e8d2; }
.pick b { font-size: 17px; line-height: 1.25; padding: 4px 4px 0; }
.pick span { font-size: 14px; color: var(--ink-soft); padding: 0 4px; }
.morebtn, .backbtn { display: none; font: inherit; font-weight: 700; font-size: 17px; min-height: 48px; padding: 10px 20px; border-radius: 999px; border: 3px solid var(--ink); background: #fff; color: var(--ink); cursor: pointer; text-decoration: none; }
.morebtn { margin: 18px auto 0; }
.backbtn { width: fit-content; align-items: center; margin-bottom: 18px; }
.js .pickgrid:not(.all) .pick:nth-child(n+9) { display: none; }
.js .pickgrid:not(.all) + .morebtn { display: block; }
.fview { padding: 0; margin-top: 36px; }
.fview > p { margin-top: 4px; }
.fview > p a { color: var(--ink); font-weight: 700; }
.js .fview { display: none; }
.js.one > * { display: none; }
.js.one > .backbtn { display: inline-flex; }
.js.one > .fview.open { display: block; margin-top: 0; }
.fview .actgrid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 18px; }
.fview .actcard { display: flex; flex-direction: column; gap: 6px; background: #fff; border: 2px solid var(--line); border-radius: 18px; padding: 10px; }
.fview .actcard img { width: 100%; height: auto; aspect-ratio: 2 / 3; object-fit: contain; border: 0; border-radius: 10px; background: #fff9ef; }
.fview .actcard .dl { display: flex; flex-wrap: wrap; margin: auto -3px 0; font-size: 0; }
.fview .actcard .dl a { flex: 1 1 54px; margin: 3px; text-align: center; font-size: 16px; font-weight: 700; line-height: 24px; padding: 8px 6px; border-radius: 999px; border: 2px solid var(--ink); background: var(--leaf); color: #fff; text-decoration: none; }
.fpack { margin-top: 26px; }
.fpack .freecard { max-width: 760px; }
@media (min-width: 720px) {
  .pickgrid { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }
  .fview .actgrid { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }
  .fpack .freecard { display: grid; grid-template-columns: 170px 1fr; column-gap: 22px; }
  .fpack .freecard > a:not(.btn) { grid-row: 1 / 6; }
}
</style><!--/X:FREECSS-->"""

JS = """<script>
(() => {
  const main = document.querySelector('main.xpage');
  const grid = main.querySelector('.pickgrid');
  const route = (first) => {
    const id = decodeURIComponent(location.hash.slice(1));
    const el = id && document.getElementById(id);
    const view = el && el.closest('.fview');
    main.querySelectorAll('.fview.open').forEach((s) => s.classList.remove('open'));
    main.classList.toggle('one', !!view);
    if (view) view.classList.add('open');
    if (view || !first) window.scrollTo({ top: 0, behavior: 'instant' });
  };
  main.querySelector('.morebtn').addEventListener('click', () => { grid.classList.add('all'); grid.querySelectorAll('.pick')[8].focus(); });
  window.addEventListener('hashchange', () => route(false));
  route(true);
})();
</script>"""

CARD = re.compile(r'<article class="freecard">.*?</article>', re.S)
SHEET = re.compile(r'<div class="actcard" id="[^"]*page-[^"]*">.*?</div>', re.S)
GROUP = re.compile(r'<h3 class="actep"><a href="/ep/([^"]+)\.html">(.*?)</a></h3>\s*<div class="actgrid">((?:<div class="actcard".*?</div>)+)</div>', re.S)


def sheet_card(card, slug):
    """extras.py's big card -> the same small card as the games."""
    a = re.search(r'<a href="([^"]+)" tabindex="-1"', card)
    img = re.search(r"<img [^>]*>", card)
    if not (a and img):
        return ""
    return (f'<div class="actcard" id="page-{slug}">{img.group(0)}<b>Free worksheet</b><span class="how">1 page to print</span>'
            f'<span class="dl"><a href="{a.group(1)}">PDF</a></span></div>')


def apply(s, episodes):
    """episodes: [(slug, youtube id, title)] in the order to show. Returns the new page."""
    head, rest = s.split("<main", 1)
    main, after = rest.split("</main>", 1)
    pack, sheets, games = "", {}, {}
    for c in CARD.findall(main):
        m = re.search(r'href="/ep/([^"]+)\.html"', c)
        if m:
            sheets[m.group(1)] = sheet_card(c, m.group(1))
        else:
            pack = c
    for c in SHEET.findall(main):
        sheets.setdefault(re.search(r'id="page-([^"]+)"', c).group(1), c)
    for slug, _, cards in GROUP.findall(main):
        # ids must be unique on this page (the episode page keeps free-story, free-puzzle ...)
        games[slug] = re.sub(r'id="free-([a-z]+)"', lambda m: f'id="{m.group(1)}-{slug}"', cards)
    for m in re.finditer(r'<section class="fview" id="print-([^"]+)">.*?</section>', main, re.S):
        if m.group(1) not in games:
            games[m.group(1)] = "".join(re.findall(r'<div class="actcard" id="(?!page-).*?</div>', m.group(0), re.S))
    tiles, views = "", ""
    for slug, vid, title in episodes:
        cards = sheets.get(slug, "") + games.get(slug, "")
        n = cards.count('class="actcard"')
        if not n:
            continue
        short = re.sub(r"^Ian(?:['\u2019]|&#x27;|&#39;)s\s+", "", title)
        tiles += (f'<a class="pick" href="#print-{slug}"><img src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" alt="" width="320" height="180" loading="lazy">'
                  f'<b>{short}</b><span>{n} free printable{"s" if n > 1 else ""}</span></a>')
        views += (f'\n  <section class="fview" id="print-{slug}"><h2>{title}: free printables</h2>'
                  f'<p><a href="/ep/{slug}.html">Watch the episode and get the lesson plan</a></p><div class="actgrid">{cards}</div></section>')
    if not tiles:
        return s
    main = re.sub(r"<!--X:ACTS-->.*?<!--/X:ACTS-->", "", main, flags=re.S)
    main = re.sub(r"<!--FREE-->.*?<!--/FREE-->", "", main, flags=re.S)
    main = re.sub(r'<div class="freegrid">.*?</article>\s*</div>', "<!--HERE-->", main, count=1, flags=re.S)
    block = (f'<!--FREE--><section class="fpick" id="free-activities"><h2>Pick an episode</h2><div class="pickgrid">{tiles}</div>'
             f'<button type="button" class="morebtn">Show all episodes</button></section>\n  <div class="fpack">{pack}</div>{views}\n  {JS}<!--/FREE-->')
    if "<!--HERE-->" in main:
        main = main.replace("<!--HERE-->", block, 1)
    else:
        main = re.sub(r'(<section class="signup)', lambda m: block + "\n  " + m.group(1), main, count=1)
    if 'class="backbtn"' not in main:
        main = main.replace(">", ">\n<script>document.currentScript.parentNode.classList.add('js');</script>\n"
                            '<a class="backbtn" href="#free-activities">&larr; All free printables</a>', 1)
    head = re.sub(r"<!--X:FREECSS-->.*?<!--/X:FREECSS-->", "", head, flags=re.S).replace("</head>", CSS + "</head>", 1)
    return head + "<main" + main + "</main>" + after
