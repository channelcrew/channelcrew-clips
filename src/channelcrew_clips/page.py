"""A local web page to watch the clips. It opens from the user's own disk and contacts nothing."""

from __future__ import annotations

import html
from pathlib import Path

from channelcrew_core.config import resolve
from channelcrew_core.db import DB

from .work import get

STYLE = ("body{font:16px system-ui;margin:24px;background:#141414;color:#eee}article{display:flex;gap:20px;flex-wrap:wrap;"
         "background:#222;border-radius:10px;padding:16px;margin:0 0 20px}video{height:440px;max-width:100%;border-radius:8px}"
         "section{flex:1;min-width:260px}pre{white-space:pre-wrap;font:inherit;background:#1a1a1a;padding:10px;border-radius:6px}"
         ".bad{color:#ff8f7a}.note{color:#ffd166}code{background:#111;padding:3px 6px;border-radius:4px}")


def write(db: DB, cfg: dict) -> Path:
    cards = []
    for row in db.q("SELECT id FROM clips WHERE status<>'approved' ORDER BY id DESC LIMIT 60"):
        clip = get(db, row["id"])
        shown = Path(clip["video"] or clip["raw"])
        texts = clip["texts"]
        todo = f"approve {clip['id']}" if clip["status"] == "ready" else f'make {clip["id"]} --title "..." --hook "..."'
        cards.append(
            f"<article><video controls preload=metadata src=\"{html.escape(shown.as_uri())}\"></video><section>"
            f"<h2>Clip {clip['id']}: {html.escape(clip['status'])}</h2>"
            f"<p>{html.escape(clip['permit'])} | {html.escape(clip['game'])} | {clip['start_s']:.0f}-{clip['end_s']:.0f} s</p>"
            + "".join(f"<p class=bad>{html.escape(p)}</p>" for p in clip["problems"])
            + "".join(f"<p class=note>{html.escape(n)}</p>" for n in clip["notes"])
            + (f"<h3>{html.escape(texts['title'])}</h3><pre>{html.escape(texts['description'])}</pre>" if texts else "")
            + f"<p><code>channelcrew-clips {html.escape(todo)}</code></p></section></article>")
    page = resolve(cfg, cfg["paths"]["reports"]) / "clips.html"
    page.write_text("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                    f"<title>Your clips</title><style>{STYLE}</style><h1>Your clips</h1>"
                    + ("".join(cards) or "<p>Nothing to review.</p>"), encoding="utf-8")
    return page
