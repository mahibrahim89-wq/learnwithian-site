"""GEO radar (Mahmoud, 1 Dec 2026): are we named by AI assistants?

Every Monday it asks Claude, WITH web search, the questions parents and teachers really ask
(English, Spanish, Portuguese) and records whether learnwithian.com appears in the sources or
in the answer. Writes data/geo_report.json (latest run + short history). Reads only.
Off switch: data/PAUSE_GEO_RADAR. No money cap (Mahmoud).
"""
import datetime
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "geo_report.json"
PAUSE = ROOT / "data" / "PAUSE_GEO_RADAR"
MODEL = os.environ.get("RADAR_MODEL", "claude-sonnet-5-5")
FALLBACK = "claude-haiku-5-5"
DOMAIN = "learnwithian"

QUESTIONS = [
    ("en", "free printable activities to teach a 3 year old colors in English"),
    ("en", "free cartoon to teach toddlers English words"),
    ("en", "christmas activities for preschoolers free printable"),
    ("en", "shape hunt activity for toddlers"),
    ("en", "story sequencing cards for preschool free"),
    ("en", "Learn with Ian kids cartoon"),
    ("es", "dibujos animados para que mi hijo de 3 años aprenda inglés gratis"),
    ("es", "juego de colores en inglés para niños de preescolar"),
    ("pt", "desenho para criança aprender inglês grátis"),
    ("pt", "atividades em inglês para educação infantil grátis"),
]


def today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=4)).date().isoformat()


def ask(q, model=MODEL):
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    body = json.dumps({
        "model": model, "max_tokens": 1500,
        "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}],
        "messages": [{"role": "user", "content": q + "\n\nAnswer like you would for a parent, and name the best websites or videos."}],
    }).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")[:300]
        if e.code in (400, 404) and "model" in msg.lower() and model != FALLBACK:
            return ask(q, FALLBACK)
        raise RuntimeError(f"API error {e.code}: {msg}")


def check(res):
    urls, text = [], ""
    for b in res.get("content", []):
        if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):
            urls += [x.get("url", "") for x in b["content"]]
        if b.get("type") == "text":
            text += b.get("text", "")
            for c in b.get("citations") or []:
                urls.append(c.get("url", ""))
    in_sources = any(DOMAIN in u for u in urls)
    in_answer = DOMAIN in text.lower().replace(" ", "") or "learn with ian" in text.lower()
    top = []
    for u in urls:
        d = u.split("/")[2] if "//" in u else u
        if d and d not in top:
            top.append(d)
    return {"in_sources": in_sources, "in_answer": in_answer, "top_sites": top[:5]}


def main():
    if PAUSE.exists():
        print("radar: paused")
        return
    rows = []
    for lang, q in QUESTIONS:
        try:
            r = check(ask(q))
            rows.append({"lang": lang, "q": q, **r})
            print("radar:", "YES" if (r["in_sources"] or r["in_answer"]) else "no ", "|", q)
        except Exception as e:
            rows.append({"lang": lang, "q": q, "error": str(e)[:200]})
            print("radar: error |", q, str(e)[:120])
    named = sum(1 for r in rows if r.get("in_sources") or r.get("in_answer"))
    old = {}
    try:
        old = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        pass
    hist = (old.get("history", []) + [{"date": today(), "named": named, "asked": len(rows)}])[-52:]
    OUT.write_text(json.dumps({"date": today(), "named": named, "asked": len(rows), "rows": rows, "history": hist},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"radar: named in {named}/{len(rows)} answers")
    # questions where we were not named go to the guide writer's list (once)
    try:
        plan_p = ROOT / "data" / "guide_plan.json"
        plan = json.loads(plan_p.read_text(encoding="utf-8")) if plan_p.exists() else []
        have = {q.get("radar_q") for q in plan}
        for r in rows:
            if r.get("error") or r.get("in_sources") or r.get("in_answer") or r["q"] in have or "learn with ian" in r["q"].lower():
                continue
            plan.append({"id": "radar-" + "-".join(r["q"].lower().split()[:6]).replace("'", ""), "radar_q": r["q"], "lang": r["lang"],
                         "en": r["q"] if r["lang"] == "en" else "(write the English version of the question below)",
                         "es": r["q"] if r["lang"] == "es" else "(write the Spanish version)",
                         "pt": r["q"] if r["lang"] == "pt" else "(write the Portuguese version)", "episode": "", "by": "radar"})
        plan_p.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except Exception as e:
        print("radar: could not update the guide list:", repr(e))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("radar: failed:", repr(e))
