"""Lesson plans for learnwithian.com.

Claude writes one row per episode in a Google Sheet (shared as view-only).
This file reads that sheet, keeps a copy in data/lessons.csv (used if the
sheet can't be reached), and builds:
  * the 3 newest plans on the homepage (between the AUTO:LESSONS markers),
  * lessons.html with every plan, filters by topic, and closed cards.
"""
import csv
import html
import io
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHEET_ID = "1V-YSnoaUe914XP_q7KkBomrd-eHaqAfbPvl5x3cBeRU"
SHEET_CSV = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"
CACHE = ROOT / "data" / "lessons.csv"
NEED = ["episode", "youtube_id", "title", "topic", "goal", "before", "pause", "after", "activity"]
TOPIC_BG = ["#dff3e3", "#e8f6d9", "#e4f1fd", "#fff1d6", "#fde4ec", "#efe6fd"]


def esc(s):
    return html.escape(str(s), quote=True)


def parse(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or any(k not in rows[0] for k in NEED):
        raise ValueError("lesson sheet has the wrong columns")
    out = []
    for r in rows:
        r = {k: (v or "").strip() for k, v in r.items() if k}
        if not (r.get("episode", "").isdigit() and r.get("youtube_id") and r.get("title") and r.get("goal")):
            continue
        out.append(r)
    if not out:
        raise ValueError("lesson sheet is empty")
    # One plan per episode: if an episode was replaced on YouTube, the newest row wins.
    by_ep = {}
    for r in out:
        by_ep[int(r["episode"])] = r
    return [by_ep[k] for k in sorted(by_ep)]


def load():
    try:
        req = urllib.request.Request(SHEET_CSV, headers={"User-Agent": "learnwithian-site-updater"})
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8-sig")
        lessons = parse(text)
        CACHE.write_text(text)
        return lessons
    except Exception as e:  # sheet not reachable: use the saved copy
        print("lesson sheet not used:", e)
        return parse(CACHE.read_text()) if CACHE.exists() else []


def items(s):
    return "".join(f"<li>{esc(x.strip())}</li>" for x in s.split("|") if x.strip())


def body(l, pid):
    vid = esc(l["youtube_id"])
    return f'''
          <p><b>Goal:</b> {esc(l["goal"])}</p>
          <h4>Before you press play</h4>
          <ul>{items(l["before"])}</ul>
          <h4>Pause and ask</h4>
          <ul>{items(l["pause"])}</ul>
          <h4>After the episode</h4>
          <ul>{items(l["after"])}</ul>
          <h4>Activity</h4>
          <p>{esc(l["activity"])}</p>
          <p><a href="https://www.youtube.com/watch?v={vid}">Open the episode on YouTube</a></p>
          <button class="printbtn" type="button" data-plan="{pid}">Print this plan</button>'''


def top(l):
    vid = esc(l["youtube_id"])
    mins = f' · {esc(l["minutes"])} min' if l.get("minutes") else ""
    return (f'<div class="plan-top"><img src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" alt="" loading="lazy" width="320" height="180">'
            f'<div><h3>{esc(l["title"])}</h3><p class="plan-meta">Episode {esc(l["episode"])}{mins} · ages 2 to 6 · {esc(l["topic"])}</p></div></div>')


def card(l):
    return f'''
      <details class="plan lplan" id="plan-{esc(l["episode"])}" data-topic="{esc(l["topic"])}">
        <summary>{top(l)}<span class="open"><span class="o1">Open plan</span><span class="o2">Close plan</span></span></summary>{body(l, "plan-" + esc(l["episode"]))}
      </details>'''


def home_block(lessons):
    """Homepage: the 3 newest plans (closed), then a button to the full list."""
    newest = list(reversed(lessons))[:3]
    cards = "".join(card(l) for l in newest)
    more = (f'      <div class="all"><a class="btn btn-white" href="lessons.html">See all {len(lessons)} lesson plans</a></div>\n'
            if len(lessons) > 3 else "")
    return f'      <div class="llist">{cards}\n      </div>\n{more}'


def activity(s):
    """The activity starts with its short name ("Cozy corner. Spread a blanket..."): show the name in bold."""
    name, dot, rest = s.partition(". ")
    if dot and rest and len(name) <= 40:
        return f"<p><b>{esc(name)}.</b> {esc(rest)}</p>"
    return f"<p>{esc(s)}</p>"


def view(l):
    """One plan on lessons.html: opens alone on the page and prints on its own."""
    vid = esc(l["youtube_id"])
    mins = f' &middot; {esc(l["minutes"])} min' if l.get("minutes") else ""
    return f'''
    <section class="lview" id="plan-{esc(l["episode"])}">
      <div class="lvhead">
        <img src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" alt="" loading="lazy" width="320" height="180">
        <div>
          <span class="kicker">Lesson plan {esc(l["episode"])}</span>
          <h2>{esc(l["title"])}</h2>
          <p class="lvmeta">{esc(l["topic"])}{mins} &middot; ages 2 to 6</p>
          <button class="printbtn" type="button">Print this plan</button>
        </div>
      </div>
      <p class="lvgoal"><b>Goal</b> {esc(l["goal"])}</p>
      <ol class="lvsteps">
        <li><h3>Before you press play</h3><ul>{items(l["before"])}</ul></li>
        <li><h3>Pause and ask</h3><ul>{items(l["pause"])}</ul></li>
        <li><h3>After the episode</h3><ul>{items(l["after"])}</ul></li>
        <li><h3>Activity</h3>{activity(l["activity"])}</li>
      </ol>
      <p><a href="https://www.youtube.com/watch?v={vid}">Open the episode on YouTube</a></p>
    </section>'''


def tile(l):
    return (f'<a class="pick" href="#plan-{esc(l["episode"])}" data-topic="{esc(l["topic"])}">'
            f'<img src="https://i.ytimg.com/vi/{esc(l["youtube_id"])}/mqdefault.jpg" alt="" width="320" height="180" loading="lazy">'
            f'<b>{esc(re.sub("^Ian[\u2019\']s ", "", l["title"]))}</b><span>{esc(l["topic"])}</span></a>')


def render_page(lessons, style):
    topics = sorted({l["topic"] for l in lessons if l["topic"]})
    opts = '<option value="">All topics</option>' + "".join(f'<option>{esc(t)}</option>' for t in topics)
    tiles = "".join(tile(l) for l in reversed(lessons))
    views = "".join(view(l) for l in reversed(lessons))
    css = """
.lwrap { padding: 24px 0 48px; }
.lhead h1 { font-size: clamp(32px, 6vw, 52px); font-weight: 800; }
.lhead p { margin-top: 8px; color: var(--ink-soft); font-size: 18px; }
.nav a[aria-current] { color: var(--berry); }
.topicpick { display: none; margin-top: 18px; font-weight: 700; }
.js .topicpick { display: flex; align-items: center; gap: 10px; }
.topicpick select { font: inherit; font-weight: 700; min-height: 48px; padding: 8px 14px; border-radius: 14px; border: 3px solid var(--ink); background: #fff; color: var(--ink); flex: 1; max-width: 260px; }
.pickgrid { margin-top: 16px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.pick { display: flex; flex-direction: column; gap: 4px; background: #fff; border: 2px solid var(--line); border-radius: 18px; padding: 8px 8px 12px; text-decoration: none; color: var(--ink); }
.pick:hover { border-color: var(--ink); }
.pick[hidden] { display: none; }
.pick img { width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 12px; background: #f3e8d2; }
.pick b { font-size: 17px; line-height: 1.25; padding: 4px 4px 0; }
.pick span { font-size: 14px; color: var(--ink-soft); padding: 0 4px; }
.morebtn, .backbtn { display: none; font: inherit; font-weight: 700; font-size: 17px; min-height: 48px; padding: 10px 20px; border-radius: 999px; border: 3px solid var(--ink); background: #fff; color: var(--ink); cursor: pointer; text-decoration: none; }
.morebtn { margin: 18px auto 0; }
.backbtn { width: fit-content; align-items: center; margin-bottom: 18px; }
.js .pickgrid:not(.all) .pick:nth-child(n+9) { display: none; }
.js .pickgrid:not(.all) + .morebtn { display: block; }
.js .lview { display: none; }
.js.one > * { display: none; }
.js.one > .backbtn { display: inline-flex; }
.js.one > .lview.open { display: block; margin-top: 0; }
.lview { padding: 0; margin-top: 36px; max-width: 760px; }
.lvhead { display: grid; gap: 14px; }
.lvhead img { width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 18px; border: 3px solid var(--ink); }
.lvhead h2 { font-size: clamp(28px, 5vw, 40px); }
.lvmeta { color: var(--ink-soft); font-size: 16px; margin-top: 2px; }
.lview .printbtn { font: inherit; font-weight: 700; font-size: 17px; min-height: 48px; padding: 10px 22px; margin-top: 12px; border-radius: 999px; border: 3px solid var(--ink); background: var(--sun); color: var(--ink); cursor: pointer; }
.lvgoal { max-width: none; margin-top: 20px; background: #fff1d6; border-radius: 18px; padding: 16px 18px; font-size: 18px; }
.lvgoal b { display: block; font-family: var(--display); font-weight: 800; font-size: 20px; }
.lvsteps { list-style: none; counter-reset: step; margin: 24px 0; padding: 0; display: grid; gap: 22px; }
.lvsteps > li { counter-increment: step; position: relative; padding-left: 54px; }
.lvsteps > li::before { content: counter(step); position: absolute; left: 0; top: 0; width: 38px; height: 38px; border-radius: 50%; background: var(--ink); color: #fff; font-family: var(--display); font-weight: 800; font-size: 20px; display: grid; place-items: center; }
.lvsteps h3 { font-size: 22px; line-height: 38px; }
.lvsteps ul { list-style: none; margin: 4px 0 0; padding: 0; }
.lvsteps li li { padding: 8px 0; font-size: 18px; border-top: 2px solid var(--line); }
.lvsteps li li:first-child { border-top: 0; }
.lvsteps p { font-size: 18px; margin-top: 6px; }
@media (min-width: 720px) {
  .pickgrid { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }
  .lvhead { grid-template-columns: 300px 1fr; gap: 24px; align-items: center; }
}
@media print {
  body > header, body > footer, .langbar, .backbtn, .lview .printbtn, .lvsteps + p { display: none !important; }
  .lwrap { padding: 0; }
  .lvhead { grid-template-columns: 170px 1fr; gap: 16px; align-items: center; }
  .lvsteps { gap: 10px; margin: 14px 0; }
  .lvsteps > li { break-inside: avoid; }
  .lvgoal { border: 2px solid #000; }
  .lvsteps > li::before { background: #fff; color: #000; border: 2px solid #000; }
}
"""
    script = """
<script>
(() => {
  const main = document.querySelector('.lwrap');
  const grid = document.querySelector('.pickgrid');
  const topic = document.querySelector('.topicpick select');
  const route = (first) => {
    const id = decodeURIComponent(location.hash.slice(1));
    const el = id && document.getElementById(id);
    const plan = el && el.closest('.lview');
    document.querySelectorAll('.lview.open').forEach((s) => s.classList.remove('open'));
    main.classList.toggle('one', !!plan);
    if (plan) plan.classList.add('open');
    if (plan || !first) window.scrollTo({ top: 0, behavior: 'instant' });
  };
  document.querySelector('.morebtn').addEventListener('click', () => {
    grid.classList.add('all');
    grid.querySelectorAll('.pick')[8].focus();
  });
  topic.addEventListener('change', () => {
    grid.classList.toggle('all', !!topic.value);
    grid.querySelectorAll('.pick').forEach((p) => { p.hidden = !!topic.value && p.dataset.topic !== topic.value; });
  });
  document.querySelectorAll('.printbtn').forEach((b) => b.addEventListener('click', () => window.print()));
  window.addEventListener('hashchange', () => route(false));
  route(true);
  document.querySelectorAll('a[href^="http"]').forEach((a) => { if (a.host !== location.host) { a.target = '_blank'; a.rel = 'noopener'; } });
})();
</script>"""
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Free lesson plans for every Learn with Ian episode</title>
<meta name="description" content="Free preschool lesson plans for every Learn with Ian episode: a goal, questions to ask, and one hands-on activity. Print the one you need.">
<meta property="og:title" content="Free lesson plans for every Learn with Ian episode">
<meta property="og:url" content="https://learnwithian.com/lessons.html">
<link rel="canonical" href="https://learnwithian.com/lessons.html">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%23ffb321'/%3E%3Cpath d='M26 46V18M20 18h12M20 46h12' stroke='%231d2b45' stroke-width='6' stroke-linecap='round'/%3E%3Ccircle cx='44' cy='22' r='5' fill='%23ec4f7b'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Baloo+2:wght@700;800&family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
<style>
{style}
{css}
</style>
</head>
<body>
<header class="topbar scrolled" id="topbar">
  <div class="wrap bar">
    <a class="logo rainbow" translate="no" href="./" aria-label="Learn with Ian, home"><span class="w"><span>L</span><span>E</span><span>A</span><span>R</span><span>N</span></span> <span class="w"><span>W</span><span>I</span><span>T</span><span>H</span></span> <span class="w"><span>I</span><span>A</span><span>N</span></span></a>
    <nav class="nav" aria-label="Main">
      <a href="./#episodes">Episodes</a>
      <a href="lessons.html" aria-current="page">Lesson plans</a>
      <a href="shop.html">Shop</a>
      <a href="./#contact">Contact</a>
    </nav>
    <a class="subnow" href="https://www.youtube.com/@LearnWithIanKids?sub_confirmation=1">Subscribe</a>
  </div>
</header>
<main class="wrap lwrap">
  <script>document.currentScript.parentNode.classList.add('js');</script>
  <a class="backbtn" href="#all">&larr; All lesson plans</a>
  <div class="lhead" id="all">
    <h1>Free lesson plans</h1>
    <p>Pick an episode. Each plan has a goal, questions to ask and one easy activity.</p>
    <label class="topicpick">Topic <select>{opts}</select></label>
  </div>
  <div class="picker">
    <div class="pickgrid">{tiles}</div>
    <button type="button" class="morebtn">Show all {len(lessons)} plans</button>
  </div>
  {views}
</main>
<footer>
  <div class="wrap">
    <span>&copy; 2026 Learn with Ian &middot; <a href="https://www.youtube.com/@LearnWithIanKids">YouTube</a></span>
    <nav class="foot-nav" aria-label="Footer">
      <a href="free.html">Free printables</a>
      <a href="lessons.html">Lesson plans</a>
      <a href="shop.html">Shop</a>
      <a href="es/">Español</a>
      <a href="pt/">Português</a>
      <a href="fr/">Français</a>
      <a href="de/">Deutsch</a>
      <a href="it/">Italiano</a>
      <a href="./#contact">Contact</a>
    </nav>
    <span>hello@learnwithian.com</span>
  </div>
</footer>
{script}
</body>
</html>
'''
