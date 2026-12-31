import builtins

import pytest

from channelcrew_clips import cli, games, page, permits, video, work
from channelcrew_clips.permits import NotAllowed
from channelcrew_core import instagram


def test_nothing_happens_without_permission_and_accepted_rules(db, cfg, stream):
    with pytest.raises(NotAllowed, match="no permission"):
        work.find(db, cfg, stream, "friend", "minecraft")
    permits.add(db, cfg, "friend", "F", "own", "https://example.com")
    with pytest.raises(NotAllowed, match="accept the rules"):
        work.find(db, cfg, stream, "friend", "minecraft")
    assert db.q("SELECT * FROM clips") == []


def test_from_video_to_kit(db, cfg, stream, allowed, monkeypatch):
    ids = work.find(db, cfg, stream, "friend", "minecraft")
    starts = [work.get(db, n)["start_s"] for n in ids]
    assert len(ids) == 2 and 15 < starts[0] < 23 and 40 < starts[1] < 48
    assert work.find(db, cfg, stream, "friend", "minecraft") == []
    with pytest.raises(ValueError, match="make this clip first"):
        work.approve(db, cfg, ids[0])

    monkeypatch.setattr(video, "hear", lambda *a: [{"text": "wow", "start": 1.0, "end": 2.0}])
    clip = work.make(db, cfg, ids[0], "He fell again", "Watch this", "My thoughts.")
    assert clip["status"] == "ready" and "very little speech" in clip["notes"][0]
    text = clip["texts"]["description"]
    for part in ("My thoughts.", "twitch.tv/example", "public clipping rules", "NOT AN OFFICIAL MINECRAFT", "#Minecraft"):
        assert part in text
    review = page.write(db, cfg).read_text(encoding="utf-8")
    assert f"approve {ids[0]}" in review and f"make {ids[1]}" in review

    kit = work.approve(db, cfg, ids[0])
    assert (kit / "title.txt").read_text(encoding="utf-8") == "He fell again"
    permits.end(db, "friend")
    with pytest.raises(NotAllowed, match="was ended"):
        work.ready_to_post(db, cfg, ids[0], "youtube")


def test_failed_cut_leaves_nothing_behind(db, cfg, stream, allowed, monkeypatch):
    def fail(*args):
        raise RuntimeError("disk full")
    monkeypatch.setattr(video, "cut", fail)
    with pytest.raises(RuntimeError):
        work.find(db, cfg, stream, "friend", "minecraft")
    assert db.q("SELECT * FROM clips") == []


def test_texts(cfg):
    permit = {"kind": "campaign", "credit": "@example", "hashtags": ["Brand", "GTA6"]}
    out = work.texts(permit, games.get(cfg, "gta6"), "Title", "")
    assert out["tags"] == ["Brand", "GTA6", "GTAVI", "Gaming"] and "paid clipping campaign" in out["caption"]
    assert out["caption"].startswith("Title")
    with pytest.raises(ValueError, match="hashtags"):
        work.texts({**permit, "hashtags": list("abcdef")}, games.get(cfg, "gta6"), "Title", "")
    with pytest.raises(ValueError, match="100 characters"):
        work.texts(permit, games.get(cfg, "gta6"), "x" * 101, "")


def test_spoiler_words_need_whole_words(db, cfg, stream, monkeypatch):
    permits.add(db, cfg, "me", "Me", "own", "https://example.com")
    games.accept(db, "gta6", games.get(cfg, "gta6"))
    clip_id = work.find(db, cfg, stream, "me", "gta6", 1)[0]
    monkeypatch.setattr(video, "hear", lambda *a: None)
    monkeypatch.setattr(video, "render", lambda *a: None)
    monkeypatch.setattr(video, "quality", lambda *a: ["much of it is silent"])
    clip = work.make(db, cfg, clip_id, "Spending it all", "Hook")
    assert clip["status"] == "blocked" and not any("spoiler" in note for note in clip["notes"])
    assert any("spoiler" in note for note in work.make(db, cfg, clip_id, "The ENDING!", "Hook")["notes"])
    with pytest.raises(ValueError, match="silent"):
        work.approve(db, cfg, clip_id)


def test_commands(tmp_path, stream, monkeypatch, capsys):
    monkeypatch.setenv("CHANNELCREW_HOME", str(tmp_path))
    (tmp_path / "config.yaml").write_text("channels: {main: {}}\nclips: {seconds_before: 2, seconds_after: 3, count: 1}\n", encoding="utf-8")
    monkeypatch.setattr(video, "hear", lambda *a: None)
    answers = []
    monkeypatch.setattr(builtins, "input", lambda question: answers.pop(0))
    posted = []
    monkeypatch.setattr(instagram, "publish_reel", lambda cfg, account, path, caption, ai: posted.append(caption) or ("M", "https://www.instagram.com/reel/x/"))

    def run(*args, code=0):
        assert cli.main(list(args)) == code
        out = capsys.readouterr()
        return out.out + out.err
    link = "https://contentrewards.com/c/campaigns/a0000000-0000-4000-8000-000000000000"
    monkeypatch.setattr(cli, "_campaign_warning", lambda db, permit: None)
    run("permit", "add", "camp", "--name", "Example", "--kind", "campaign", "--proof", link, "--hashtags", "#Brand")
    answers[:] = ["n"]
    assert "Not accepted" in run("games", "accept", "gta6")
    assert "accept the rules" in run("find", str(stream), "--permit", "camp", "--game", "gta6", code=1)
    answers[:] = ["y"]
    run("games", "accept", "gta6")
    assert "Found 1: 1" in run("find", str(stream), "--permit", "camp", "--game", "gta6")
    assert "approve this clip first" in run("reel", "1", code=1)
    assert "make this clip first" in run("approve", "1", code=1)      # refused before any question
    assert "captions extra" in run("make", "1", "--title", "My title", "--hook", "Oh no")
    answers[:] = ["n"]
    assert "Not approved" in run("approve", "1")
    answers[:] = ["y"]
    assert "paid promotion" in run("approve", "1")
    answers[:] = ["n"]
    assert "Nothing was posted" in run("reel", "1") and not posted
    answers[:] = ["y"]
    assert "within 30 minutes" in run("reel", "1") and len(posted) == 1
    assert "remind https://youtu.be/abcdefghijk" in run("posted", "1", "https://youtu.be/abcdefghijk")
    assert "instagram" in run("list") and "valid" in run("permit", "list")
