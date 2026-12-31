"""The permission register. Nothing is clipped without an entry here, and every entry needs proof."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import time
from pathlib import Path

from channelcrew_core.config import resolve
from channelcrew_core.db import DB
from channelcrew_core.safety import clean_text, file_hash, make_private, safe_id

KINDS = {"campaign": "you joined the creator's paid clipping campaign",
         "written": "the creator said yes in writing (email, message)",
         "policy": "the creator publicly allows clipping",
         "own": "it is your own video"}
PLATFORMS = ("youtube", "instagram")
SCHEMA = """
CREATE TABLE IF NOT EXISTS clip_permits (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, proof TEXT NOT NULL, credit TEXT NOT NULL,
  platforms TEXT NOT NULL, hashtags TEXT NOT NULL, overlay TEXT NOT NULL DEFAULT '', until TEXT NOT NULL DEFAULT '',
  added REAL NOT NULL, ended INTEGER NOT NULL DEFAULT 0
);
"""


class NotAllowed(RuntimeError):
    """There is no valid permission for this."""


def _keep(cfg: dict, pid: str, path: Path, what: str) -> str:
    """Copy a proof or logo into the private evidence folder, so it can't get lost."""
    if not path.is_file():
        raise ValueError(f"{what} not found: {path}")
    folder = resolve(cfg, "evidence")
    folder.mkdir(parents=True, exist_ok=True)
    make_private(folder)
    target = folder / f"{pid}-{file_hash(path)[:10]}{path.suffix.lower()}"
    if not target.exists():
        shutil.copyfile(path, target)
        make_private(target)
    return str(target)


def add(db: DB, cfg: dict, pid: str, name: str, kind: str, proof: str, credit: str = "", platforms=PLATFORMS,
        hashtags=(), overlay: str = "", until: str = "", replace: bool = False) -> None:
    if pid != safe_id(pid) or not pid:
        raise ValueError("the short name may only use letters, numbers, - and _")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of: {', '.join(KINDS)}")
    if db.one("SELECT 1 FROM clip_permits WHERE id=?", (pid,)) and not replace:
        raise ValueError(f"'{pid}' already exists. Add --replace to change it")
    proof = proof.strip()
    if not proof:
        raise ValueError("proof is required: a link, or a file such as a screenshot of the creator's yes")
    if kind == "campaign" and not proof.startswith("https://"):
        raise ValueError("for a campaign, the proof is the campaign's link")
    if not proof.startswith("https://"):
        proof = _keep(cfg, pid, Path(proof).expanduser(), "proof file")
    if until:
        until = dt.date.fromisoformat(until).isoformat()
    unknown = set(platforms) - set(PLATFORMS)
    if unknown or not platforms:
        raise ValueError(f"platforms must be from: {', '.join(PLATFORMS)}")
    if overlay:
        overlay = _keep(cfg, pid, Path(overlay).expanduser(), "logo file")
    name = clean_text(name, 60)
    db.x("INSERT OR REPLACE INTO clip_permits VALUES (?,?,?,?,?,?,?,?,?,?,0)",
         (pid, name, kind, proof, clean_text(credit or name, 60), ",".join(platforms),
          json.dumps([tag.lstrip("#") for tag in hashtags]), overlay, until, time.time()))


def end(db: DB, pid: str) -> None:
    if not db.one("SELECT 1 FROM clip_permits WHERE id=?", (pid,)):
        raise ValueError(f"no permission called '{pid}'")
    db.x("UPDATE clip_permits SET ended=1 WHERE id=?", (pid,))


def problem(row, today: dt.date | None = None) -> str:
    """Empty string = valid."""
    if row["ended"]:
        return "permission was ended"
    if row["until"] and (today or dt.date.today()) > dt.date.fromisoformat(row["until"]):
        return f"permission ended on {row['until']}"
    if not row["proof"].startswith("https://") and not Path(row["proof"]).is_file():
        return "the proof file is missing"
    return ""


def need(db: DB, pid: str, platform: str = "", today: dt.date | None = None) -> dict:
    """The valid permission, or NotAllowed. Called again at every step, because permissions end."""
    row = db.one("SELECT * FROM clip_permits WHERE id=?", (pid,))
    if not row:
        raise NotAllowed(f"no permission called '{pid}'. Add it first: channelcrew-clips permit add")
    why = problem(row, today)
    if why:
        raise NotAllowed(f"{row['name']}: {why}")
    if platform and platform not in row["platforms"].split(","):
        raise NotAllowed(f"{row['name']}: the permission does not cover {platform}")
    return {**dict(row), "platforms": row["platforms"].split(","), "hashtags": json.loads(row["hashtags"])}
