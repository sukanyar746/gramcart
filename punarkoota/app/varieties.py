"""Pictures for the 'which variety?' question.

Each variety has an image in data/images/<variety_id>.png (or .jpg). scripts/make_variety_images.py draws simple
generic illustrations; drop a real product photo with the same file name into data/images/ to replace one.
The console shows the pictures as a small web page opened in the browser; WhatsApp sends each image with its caption.
"""
from __future__ import annotations

import base64
import html
import tempfile
import webbrowser
from pathlib import Path

IMG_DIR = Path(__file__).resolve().parent.parent / "data" / "images"


def image_path(variety_id: str) -> Path | None:
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        p = IMG_DIR / f"{variety_id}{ext}"
        if p.exists():
            return p
    return None


_PHOTO_EXT = (".jpg", ".jpeg", ".webp")


def fetch_photos(log=print) -> int:
    """Download the photo linked for each item in data/image_urls.json (the team's Excel) into data/images/.
    Items that already have a downloaded photo are skipped; a link that fails keeps the drawn illustration.
    Only links from that trusted file are used. Returns how many photos were saved."""
    import json
    import urllib.request
    try:
        urls = json.loads((IMG_DIR.parent / "image_urls.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    saved = 0
    for vid, url in urls.items():
        if any((IMG_DIR / f"{vid}{e}").exists() for e in _PHOTO_EXT) or not str(url).startswith("http"):
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data, kind = r.read(2_000_000), r.headers.get("Content-Type", "")
            if not kind.startswith("image/") or len(data) < 1500:
                raise ValueError("not an image")
            ext = ".webp" if "webp" in kind else ".jpg"
            if "png" in kind:
                ext = ".jpg"       # keep a distinct name from the drawn .png; browsers sniff the real type
            (IMG_DIR / f"{vid}{ext}").write_bytes(data)
            saved += 1
        except Exception as e:     # offline, blocked or the link has expired: keep the illustration
            log(f"photo skipped for {vid}: {e}")
    return saved


def menu_html(title: str, cards: list[tuple[int, str, str, str | None]]) -> str:
    """cards: (number, name, price line, variety_id). Images are embedded so the page works anywhere."""
    out = []
    for n, name, price, vid in cards:
        p = image_path(vid) if vid else None
        img = ""
        if p:
            mime = "image/jpeg" if p.suffix in (".jpg", ".jpeg") else f"image/{p.suffix[1:]}"
            img = f'<img src="data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}" alt="">'
        out.append(f'<div class="c"><div class="n">{n}</div>{img}<b>{html.escape(name)}</b>'
                   f'<span>{html.escape(price)}</span></div>')
    return ("<!doctype html><meta charset=utf-8><title>PunarKoota</title><style>"
            "body{font-family:system-ui,sans-serif;margin:24px;background:#faf7f0}h2{margin:0 0 16px}"
            ".g{display:flex;gap:16px;flex-wrap:wrap}.c{background:#fff;border-radius:12px;padding:12px;width:220px;"
            "box-shadow:0 1px 4px #0002;position:relative;display:flex;flex-direction:column;gap:6px}"
            ".c img{width:100%;border-radius:8px}.n{position:absolute;top:8px;left:8px;background:#2f7d32;color:#fff;"
            "border-radius:50%;width:32px;height:32px;display:flex;align-items:center;justify-content:center;"
            "font-weight:700;font-size:18px}span{color:#555;font-size:14px}</style>"
            f"<h2>{html.escape(title)}</h2><div class=g>{''.join(out)}</div>")


def show_menu(title: str, cards) -> Path:
    path = Path(tempfile.gettempdir()) / "punarkoota_varieties.html"
    path.write_text(menu_html(title, cards), encoding="utf-8")
    try:
        webbrowser.open(path.as_uri())
    except Exception:
        pass
    return path
