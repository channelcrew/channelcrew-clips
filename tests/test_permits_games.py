import datetime as dt
import os
import stat
from pathlib import Path

import pytest

from channelcrew_clips import games, permits
from channelcrew_clips.permits import NotAllowed


def test_proof_is_required_and_kept(db, cfg, tmp_path):
    with pytest.raises(ValueError, match="proof is required"):
        permits.add(db, cfg, "a", "A", "written", " ")
    with pytest.raises(ValueError, match="not found"):
        permits.add(db, cfg, "a", "A", "written", str(tmp_path / "missing.png"))
    with pytest.raises(ValueError, match="campaign's link"):
        permits.add(db, cfg, "a", "A", "campaign", "they said ok")
    shot = tmp_path / "yes.PNG"
    shot.write_bytes(b"picture")
    permits.add(db, cfg, "a", "A", "written", str(shot))
    shot.unlink()
    kept = Path(permits.need(db, "a")["proof"])
    assert kept.read_bytes() == b"picture"
    if os.name == "posix":
        assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    kept.unlink()
    with pytest.raises(NotAllowed, match="proof file is missing"):
        permits.need(db, "a")


def test_permission_limits(db, cfg):
    permits.add(db, cfg, "a", "A", "policy", "https://example.com", platforms=["youtube"], until="2026-06-30")
    assert permits.need(db, "a", "youtube", dt.date(2026, 6, 30))["platforms"] == ["youtube"]
    for args, text in ((("a", "youtube", dt.date(2026, 7, 1)), "ended on"), (("a", "instagram", dt.date(2026, 6, 1)), "does not cover"),
                       (("nobody",), "no permission")):
        with pytest.raises(NotAllowed, match=text):
            permits.need(db, *args)
    with pytest.raises(ValueError, match="already exists"):
        permits.add(db, cfg, "a", "A", "own", "https://example.com")
    permits.add(db, cfg, "a", "A", "own", "https://example.com", replace=True)
    permits.end(db, "a")
    with pytest.raises(NotAllowed, match="was ended"):
        permits.need(db, "a")


@pytest.mark.parametrize("change", [{"pid": "../x"}, {"kind": "maybe"}, {"until": "soon"}, {"platforms": ["tiktok"]}])
def test_bad_entries(db, cfg, change):
    with pytest.raises(ValueError):
        permits.add(db, cfg, **{"pid": "a", "name": "A", "kind": "own", "proof": "https://example.com", **change})


def test_every_game_profile_is_complete(cfg):
    for game in games.load(cfg).values():
        assert game["policy"].startswith("https://") and game["checked"] and game["money"] and game["rules"]
        assert game["name"] in games.describe(game)


def test_changed_rules_must_be_accepted_again(db, cfg):
    game = games.get(cfg, "gta6")
    assert not games.accepted(db, "gta6", game)
    games.accept(db, "gta6", game)
    assert games.accepted(db, "gta6", game)
    assert not games.accepted(db, "gta6", {**game, "rules": ["new rule"]})


def test_own_games(cfg):
    cfg["games"] = {"mygame": {"name": "My Game", "policy": "https://example.com/rules"}}
    assert games.get(cfg, "mygame")["checked"] == "added by you"
    cfg["games"] = {"mygame": {"name": "My Game"}}
    with pytest.raises(ValueError, match="policy link"):
        games.load(cfg)
