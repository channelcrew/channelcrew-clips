import subprocess

import pytest

from channelcrew_clips import games, permits, work
from channelcrew_core.config import load_config, resolve
from channelcrew_core.db import DB

# a quiet minute with two loud moments, at 20 s and 45 s
SOUND = "aevalsrc='(0.01+0.6*between(t,20,23)+0.4*between(t,45,48))*sin(2*PI*300*t)':d=60:s=16000"


@pytest.fixture(scope="session")
def stream(tmp_path_factory):
    path = tmp_path_factory.mktemp("source") / "my stream's file.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=15:d=60", "-f", "lavfi", "-i", SOUND,
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


@pytest.fixture
def cfg(tmp_path):
    cfg = load_config(tmp_path, work.DEFAULTS)
    cfg["clips"].update(seconds_before=2, seconds_after=3, min_gap=5)
    cfg["channels"] = {"main": {}}
    return cfg


@pytest.fixture
def db(cfg):
    with DB(resolve(cfg, cfg["paths"]["db"])) as database:
        database.add_schema(work.SCHEMA)
        yield database


@pytest.fixture
def allowed(db, cfg):
    permits.add(db, cfg, "friend", "Example Creator", "policy", "https://example.com/clips", credit="twitch.tv/example")
    games.accept(db, "minecraft", games.get(cfg, "minecraft"))
