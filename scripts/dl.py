"""Free PDFs are served from our own site (/dl/...), never from Google Drive.

Rule from Mahmoud, 8 Dec 2026: nothing on learnwithian.com may send a visitor to
Google Drive. Drive stays the working folder between us and the Grok bots; a parent
never lands there. scripts/dl_sync.py copies every free PDF into /dl/ and keeps
data/dl_map.json (Drive file id -> file name). Pages ask local(fid) for the link;
when the file is not on the site yet the page shows NO download link at all,
never a Drive link.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "dl"
MAP = ROOT / "data" / "dl_map.json"
PACK_ID = "1v_QMRmjt9kUwq4TWjq3l_vBXLdii6hn5"
_cache = None


def load():
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(MAP.read_text(encoding="utf-8"))
        except Exception:
            _cache = {}
    return _cache


def local(fid):
    """Site path of the PDF for this Drive id, or '' when it is not on the site."""
    name = load().get(fid or "")
    return f"/dl/{name}" if name and (DIR / name).exists() else ""
