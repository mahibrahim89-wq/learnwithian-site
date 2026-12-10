"""Pinterest pins that lead straight to our videos on YouTube.

Mahmoud's decision, 9 Dec 2026: keep every existing pin exactly as it is (they lead to
our own site) and ADD one pin for every video on the channel that opens YouTube
directly: long episodes, bedtime stories, compilations, Shorts and letter Shorts.
Rules that do not change: a pin leads to something free on learnwithian.com or to a
video on our own YouTube channel; never to a store, a paid product or a sale.

For every video in data/videos_all.json (new ones are added from the channel feed):
  1. makes one picture (1000x1500) in img/pins/yt-<video id>.jpg from the video's own
     YouTube picture, in the channel's colours and fonts;
  2. adds it to data/pins_auto.json with today's date, board "youtube" (long videos)
     or "youtube-shorts" (Shorts). scripts/pins.py puts it in that board's feed.
Safe to run many times. Pause file: data/PAUSE_PINS_VIDEOS. Never stops the site update.
"""
import datetime
import io
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pins_auto as P  # noqa: E402  (fonts, colours and drawing helpers)

LIST = ROOT / "data" / "videos_all.json"
FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=UCTdYL-ETh08kmCHDQEFk2Ag"
UA = {"User-Agent": "Mozilla/5.0 (learnwithian.com site builder)"}
MAX_PER_RUN = 120


def fetch(url, timeout=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def title_of(vid):
    d = json.loads(fetch(f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={vid}"))
    return (d.get("title") or "").strip()


def picture_of(vid, short):
    """The video's own picture: a tall frame for a Short, the thumbnail for a long video."""
    names = (["oar2.jpg", "maxres2.jpg"] if short else []) + ["maxresdefault.jpg", "sddefault.jpg", "hqdefault.jpg"]
    for n in names:
        try:
            im = Image.open(io.BytesIO(fetch(f"https://i.ytimg.com/vi/{vid}/{n}"))).convert("RGB")
            if im.width >= 320:
                return im
        except Exception:
            continue
    return None


def tall(im):
    """Cut a 9:16 middle out of a wide picture (used when a Short has no tall picture)."""
    if im.height >= im.width:
        return im
    w = round(im.height * 9 / 16)
    x = (im.width - w) // 2
    return im.crop((x, 0, x + w, im.height))


def clean(title):
    t = re.sub(r"#\w+", "", title)
    t = re.sub(r"[^\w\s|,.!?'&:()\-+]", "", t)  # the fonts have no emoji
    return re.sub(r"\s+", " ", t).strip(" |-")


def play_mark(im, cx, cy, r):
    o = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(236, 79, 123, 235))
    d.polygon([(cx - r * 0.32, cy - r * 0.48), (cx - r * 0.32, cy + r * 0.48), (cx + r * 0.52, cy)], fill=(255, 255, 255, 255))
    return Image.alpha_composite(im.convert("RGBA"), o).convert("RGB")


def draw(title, pic, short, spare=0):
    parts = [p.strip() for p in clean(title).split("|") if p.strip()]
    head = parts[0] if parts else "Learn with Ian"
    second = parts[1] if len(parts) > 1 and parts[1].lower() != "learn with ian" else ""
    im = Image.new("RGB", (P.W, P.H), P.RGB["cream"])
    d = ImageDraw.Draw(im)
    P.centre(d, 22, "Learn with Ian", P.B(40), P.RGB["pink"])
    lines, size = P.fit_lines(d, head, 92 if not short else 80, P.W - 90, 2)
    y = 84 + round(spare * 0.25)
    for i, line in enumerate(lines):
        P.centre(d, y, line, P.B(size), P.RGB["navy"] if i == 0 else P.RGB["blue"])
        y += size
    y += 26
    if second and not short:
        P.centre(d, y, second, P.B(52), P.RGB["blue"])
        y += 70
    P.centre(d, y, ("Short learning video" if short else "Free cartoon for toddlers") + "  ·  ages 2 to 6", P.A(36), P.RGB["navy"])
    y += 60 + round(spare * 0.2)
    if short:
        pic = tall(pic)
        room = P.H - 250 - y
        w = max(300, min(700, int(room * pic.width / pic.height)))
    else:
        w = 900
    pic = pic.resize((w, round(pic.height * w / pic.width)), Image.LANCZOS)
    pic = play_mark(pic, pic.width // 2, pic.height // 2, 78 if short else 92)
    c = P.card(pic, w)
    im.paste(c, (int(P.W / 2 - c.width / 2), y), c)
    y += c.height - 6 + round(spare * 0.25)
    f = P.A(40)
    t = "WATCH FREE ON YOUTUBE"
    tw = d.textlength(t, font=f)
    d.rounded_rectangle((P.W / 2 - tw / 2 - 40, y, P.W / 2 + tw / 2 + 40, y + 76), 38, fill=P.RGB["yel"])
    d.text((P.W / 2 - tw / 2, y + 16), t, font=f, fill=P.RGB["navy"])
    P.centre(d, P.H - 86, "YouTube  ·  Learn with Ian", P.B(44), P.RGB["pink"])
    return im, y + 76


def make(title, pic, short, dest):
    _, end = draw(title, pic, short)
    im, end = draw(title, pic, short, max(0, (P.H - 118) - end))
    if end > P.H - 96:
        raise ValueError("picture too tall")
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "JPEG", quality=88, optimize=True)


GO = ROOT / "v"  # one tiny page per video on our own site that sends the visitor straight to YouTube
GO_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>{title} | Learn with Ian</title>
<meta name="robots" content="noindex,follow">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="canonical" href="{yt}">
<meta http-equiv="refresh" content="0;url={yt}">
<script>location.replace("{yt}");</script>
</head><body style="font-family:sans-serif;text-align:center;padding:40px">
<p><a href="{yt}">Watch free on YouTube: {title}</a></p>
</body></html>
"""


def yt_url(vid, short):
    return f"https://www.youtube.com/shorts/{vid}" if short else f"https://www.youtube.com/watch?v={vid}"


def go_pages(plan, vids):
    """Pinterest only takes feed links on our own domain (10 Dec 2026), so each pin links to /v/<id>.html,
    which forwards to the video on YouTube at once. Mahmoud chose this on 10 Dec 2026."""
    GO.mkdir(exist_ok=True)
    changed = 0
    for p in plan["pins"]:
        if p.get("topic") != "youtube-video":
            continue
        vid = p["id"][3:-3]
        short = bool(vids.get(vid, {}).get("short")) or p.get("board") == "youtube-shorts"
        page = GO_HTML.format(title=html.escape(p["title"], quote=True), yt=yt_url(vid, short))
        f = GO / f"{vid}.html"
        if not f.exists() or f.read_text(encoding="utf-8") != page:
            f.write_text(page, encoding="utf-8")
        link = f"https://learnwithian.com/v/{vid}.html"
        if p.get("link") != link:
            p["link"] = link
            changed += 1
    return changed


def main():
    if (ROOT / "data" / "PAUSE_PINS_VIDEOS").exists():
        print("pins_videos: paused (data/PAUSE_PINS_VIDEOS)")
        return
    doc = json.loads(LIST.read_text(encoding="utf-8"))
    vids = doc["videos"]
    try:  # new uploads: the channel feed lists the newest 15, and this runs every hour
        for vid in re.findall(r"<yt:videoId>([A-Za-z0-9_-]{11})</yt:videoId>", fetch(FEED).decode("utf-8", "ignore")):
            if vid not in vids:
                vids[vid] = {"short": "#shorts" in title_of(vid).lower()}
                print("pins_videos: new video", vid)
    except Exception as e:
        print("pins_videos: channel feed not read:", e)
    LIST.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    plan = json.loads(P.PLAN.read_text(encoding="utf-8")) if P.PLAN.exists() else {"boards": {}, "pins": []}
    # scripts/pins.py tells pins apart by the id without its last "-xx" part, so every id ends in "-en"
    fixed = 0
    for p in plan["pins"]:
        if p.get("topic") == "youtube-video" and not p["id"].endswith("-en"):
            p["id"] += "-en"
            fixed += 1
    have = {p["id"] for p in plan["pins"]}
    today = P.today().isoformat()
    made = 0
    for vid, v in sorted(vids.items(), key=lambda kv: kv[1]["short"]):  # long videos first
        pid = f"yt-{vid}-en"
        if pid in have or made >= MAX_PER_RUN:
            continue
        short = bool(v.get("short"))
        try:
            title = title_of(vid)
            pic = picture_of(vid, short)
            if not title or pic is None:
                raise ValueError("no title or picture")
            make(title, pic, short, P.IMG / f"yt-{vid}.jpg")
        except Exception as e:
            print(f"pins_videos: could not make {pid}: {e!r}")
            continue
        name = clean(title)
        plan["pins"].append({
            "id": pid, "lang": "en", "date": today, "topic": "youtube-video", "episode": "",
            "board": "youtube-shorts" if short else "youtube",
            "title": name[:100],
            "description": ((f"{name}. A short free learning video for toddlers and preschoolers, ages 2 to 6, from the Learn with Ian YouTube channel. Simple English words, calm and friendly."
                             if short else
                             f"{name}. A free learning cartoon for toddlers and preschoolers, ages 2 to 6, on the Learn with Ian YouTube channel. Calm, simple English words to say together."))[:480],
            "link": f"https://learnwithian.com/v/{vid}.html",
            "img": f"/img/pins/yt-{vid}.jpg"})
        have.add(pid)
        made += 1
    moved = go_pages(plan, vids)
    if made or fixed or moved:
        P.PLAN.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"pins_videos: {made} new, {sum(1 for p in plan['pins'] if p.get('topic') == 'youtube-video')} YouTube pins in all, {len(vids)} videos known")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never stop the site update
        print("pins_videos: skipped:", repr(e))
