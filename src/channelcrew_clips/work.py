"""From a permitted video to a clip that is ready to post."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from channelcrew_core import instagram, youtube_kit
from channelcrew_core.config import resolve
from channelcrew_core.db import DB
from channelcrew_core.safety import clean_text

from . import games, permits, video

PROJECT = "clips"
DEFAULTS = {"clips": {"count": 6, "seconds_before": 8, "seconds_after": 20, "min_gap": 30, "max_seconds": 59,
                      "layout": "blur", "face_box": [0.0, 0.0, 0.3, 0.3], "hook_seconds": 2.8, "font": "Noto Sans",
                      "branding": "", "captions_model": "base"}}
SCHEMA = permits.SCHEMA + """
CREATE TABLE IF NOT EXISTS clips (
  id INTEGER PRIMARY KEY AUTOINCREMENT, permit TEXT NOT NULL, game TEXT NOT NULL, source TEXT NOT NULL,
  source_key TEXT NOT NULL, start_s REAL NOT NULL, end_s REAL NOT NULL, score REAL NOT NULL, raw TEXT NOT NULL,
  video TEXT NOT NULL DEFAULT '', texts TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'found',
  problems TEXT NOT NULL DEFAULT '[]', notes TEXT NOT NULL DEFAULT '[]', created REAL NOT NULL
);
"""


def get(db: DB, clip_id: int) -> dict:
    row = db.one("SELECT * FROM clips WHERE id=?", (clip_id,))
    if not row:
        raise ValueError(f"there is no clip {clip_id}")
    return {**dict(row), **{key: json.loads(row[key]) for key in ("texts", "problems", "notes")}}


def _allowed(db: DB, cfg: dict, permit_id: str, game_id: str, platform: str = "") -> tuple[dict, dict]:
    permit, game = permits.need(db, permit_id, platform), games.get(cfg, game_id)
    if not games.accepted(db, game_id, game):
        raise permits.NotAllowed(f"read and accept the rules for {game['name']} first: channelcrew-clips games accept {game_id}")
    return permit, game


def _key(path: Path) -> str:
    """Recognises the same video again without reading hours of it."""
    size = path.stat().st_size
    digest = hashlib.sha256(str(size).encode())
    with open(path, "rb") as fh:
        digest.update(fh.read(1 << 20))
        fh.seek(max(0, size - (1 << 20)))
        digest.update(fh.read(1 << 20))
    return digest.hexdigest()


def find(db: DB, cfg: dict, source: Path, permit_id: str, game_id: str, count: int | None = None) -> list[int]:
    """Cut out the loudest moments. Running it again gives the next best ones."""
    _allowed(db, cfg, permit_id, game_id)
    source = Path(source).expanduser().resolve()
    if not source.is_file():
        raise ValueError(f"video not found: {source}")
    if not video.probe(source)["sound"]:
        raise ValueError("this video has no sound, and moments are found by sound")
    settings, key = cfg["clips"], _key(source)
    before, after = float(settings["seconds_before"]), float(settings["seconds_after"])
    if not 3 <= before + after <= float(settings["max_seconds"]):
        raise ValueError("seconds_before + seconds_after must be between 3 and max_seconds")
    taken = [(r["start_s"], r["end_s"]) for r in db.q("SELECT start_s, end_s FROM clips WHERE source_key=?", (key,))]
    ids = []
    for start, end, score in video.pick(video.loudness(source), count or settings["count"], before, after,
                                        float(settings["min_gap"]), taken):
        clip_id = db.x("INSERT INTO clips (permit,game,source,source_key,start_s,end_s,score,raw,created) "
                       "VALUES (?,?,?,?,?,?,?,'',?)", (permit_id, game_id, str(source), key, start, end, score, time.time()))
        raw = resolve(cfg, "clips") / str(clip_id) / "raw.mp4"
        raw.parent.mkdir(parents=True, exist_ok=True)
        try:
            video.cut(source, start, end, raw)
        except BaseException:
            db.x("DELETE FROM clips WHERE id=?", (clip_id,))
            raise
        db.x("UPDATE clips SET raw=? WHERE id=?", (str(raw), clip_id))
        ids.append(clip_id)
    return ids


def _tags(*groups) -> list[str]:
    seen: dict[str, str] = {}
    for tag in (re.sub(r"\W", "", str(t)) for group in groups for t in group):
        if tag:
            seen.setdefault(tag.lower(), tag)
    return list(seen.values())


def texts(permit: dict, game: dict, title: str, caption: str) -> dict:
    """Titles and descriptions with the credit, the permission and the publisher's notice in them."""
    tags = _tags(permit["hashtags"], game["hashtags"])[:5]
    if len(_tags(permit["hashtags"])) > 5:
        raise ValueError("this permission needs more than the 5 hashtags Instagram allows")
    said = {"campaign": "Clipped with permission. This clip is part of a paid clipping campaign.",
            "written": "Clipped with the creator's permission.",
            "policy": "Clipped under the creator's public clipping rules.", "own": ""}[permit["kind"]]
    credit = "" if permit["kind"] == "own" else f"Original video: {permit['credit']}"
    body = "\n".join(part for part in (credit, said, game.get("notice", "")) if part)
    end = " ".join(f"#{tag}" for tag in tags)
    result = {"title": title, "tags": tags, "description": "\n\n".join(p for p in (caption, body, end) if p),
              "caption": "\n\n".join(p for p in (caption or title, body, end) if p)}
    youtube_kit.check(result["title"], result["description"], result["tags"])
    instagram.check_caption(result["caption"])
    return result


def make(db: DB, cfg: dict, clip_id: int, title: str, hook: str, caption: str = "", language: str = "") -> dict:
    clip = get(db, clip_id)
    if clip["status"] == "approved":
        raise ValueError("this clip is already approved")
    permit, game = _allowed(db, cfg, clip["permit"], clip["game"])
    title, hook = clean_text(title, 200), clean_text(hook, 60)
    words_out = texts(permit, game, title, clean_text(caption, 1500))
    settings, raw = cfg["clips"], Path(clip["raw"])
    seconds = min(video.probe(raw)["seconds"], float(settings["max_seconds"]))
    if settings["layout"] not in ("blur", "face"):
        raise ValueError("clips.layout in config.yaml must be blur or face")
    words = video.hear(raw, settings["captions_model"], language)
    credit = "" if permit["kind"] == "own" else f"Clip: {permit['credit']}"
    out = raw.parent / "video.mp4"
    video.render(raw, out, video.subtitles(words or [], hook, credit, settings["branding"], seconds,
                                           float(settings["hook_seconds"]), settings["font"]),
                 seconds, settings["face_box"] if settings["layout"] == "face" else None, permit["overlay"])
    problems, notes = video.quality(out, float(settings["max_seconds"])), []
    spoken = " ".join(w["text"] for w in words or [])
    if words is None:
        notes.append("no captions: the captions extra is not installed")
    elif len(words) < 8 and permit["kind"] != "own":
        notes.append("very little speech: check that it is not just a cutscene, and that you added something of your own")
    everything = f"{title} {hook} {caption} {spoken}".lower()
    hits = [w for w in game["spoilers"] if re.search(rf"(?<!\w){re.escape(str(w).lower())}(?!\w)", everything)]
    if hits:
        notes.append(f"possible spoiler or banned content, because of: {', '.join(hits)}")
    if permit["overlay"]:
        notes.append("check that the campaign logo is clearly visible")
    db.x("UPDATE clips SET video=?, texts=?, status=?, problems=?, notes=? WHERE id=?",
         (str(out), json.dumps(words_out), "blocked" if problems else "ready", json.dumps(problems), json.dumps(notes), clip_id))
    return get(db, clip_id)


def can_approve(db: DB, cfg: dict, clip_id: int) -> tuple[dict, dict, dict]:
    clip = get(db, clip_id)
    if clip["status"] not in ("ready", "approved"):
        raise ValueError("fix its problems first: " + "; ".join(clip["problems"]) if clip["problems"]
                         else "make this clip first: channelcrew-clips make")
    return clip, *_allowed(db, cfg, clip["permit"], clip["game"])


def approve(db: DB, cfg: dict, clip_id: int) -> Path | None:
    """The user has watched it. Returns the YouTube kit, or None if YouTube is not covered."""
    clip, permit, _ = can_approve(db, cfg, clip_id)
    kit = None
    if "youtube" in permit["platforms"]:
        t = clip["texts"]
        kit = youtube_kit.build(cfg, PROJECT, clip_id, Path(clip["video"]), t["title"], t["description"], t["tags"])
    db.x("UPDATE clips SET status='approved' WHERE id=?", (clip_id,))
    return kit


def ready_to_post(db: DB, cfg: dict, clip_id: int, platform: str) -> tuple[dict, dict]:
    """Checks the permission again right before posting."""
    clip = get(db, clip_id)
    if clip["status"] != "approved":
        raise ValueError("watch and approve this clip first: channelcrew-clips approve")
    return clip, _allowed(db, cfg, clip["permit"], clip["game"], platform)[0]
