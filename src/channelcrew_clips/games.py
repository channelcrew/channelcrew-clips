"""Game profiles: what each publisher says about videos of its game. Users must accept them first."""

from __future__ import annotations

import hashlib
import json
from importlib.resources import files

import yaml

from channelcrew_core.db import DB


def load(cfg: dict) -> dict[str, dict]:
    """Built-in games, plus the user's own under `games:` in config.yaml."""
    games = yaml.safe_load((files(__package__) / "games.yaml").read_text(encoding="utf-8"))
    for key, own in (cfg.get("games") or {}).items():
        if not isinstance(own, dict) or not own.get("name") or not str(own.get("policy", "")).startswith("https://"):
            raise ValueError(f"game '{key}' in config.yaml needs a name and a policy link (https://...)")
        games[str(key)] = {"publisher": "not given", "checked": "added by you", "money": "Read the publisher's page.",
                           "rules": [], "spoilers": [], "hashtags": [], **own}
    return games


def get(cfg: dict, key: str) -> dict:
    games = load(cfg)
    if key not in games:
        raise ValueError(f"unknown game '{key}'. Known: {', '.join(games)}. Add others under `games:` in config.yaml")
    return games[key]


def _version(game: dict) -> str:
    return hashlib.sha256(json.dumps(game, sort_keys=True, default=str).encode()).hexdigest()[:16]


def accept(db: DB, key: str, game: dict) -> None:
    db.set_state(f"clips.game.{key}", _version(game))


def accepted(db: DB, key: str, game: dict) -> bool:
    """False again when the rules in the profile change."""
    return db.get_state(f"clips.game.{key}") == _version(game)


def describe(game: dict) -> str:
    lines = [f"{game['name']} ({game['publisher']})", f"Official rules: {game['policy']}",
             f"Checked: {'NOT READ BY US. Read it yourself.' if game['checked'] == 'unread' else game['checked']}",
             f"Money: {game['money']}", *(f"- {rule}" for rule in game["rules"])]
    if game.get("notice"):
        lines.append(f"Notice: {game['notice']}")
    return "\n".join(lines)
