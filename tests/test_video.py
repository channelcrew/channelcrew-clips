import subprocess

import numpy as np
import pytest

from channelcrew_clips import video


def test_pick_finds_loud_moments_without_overlap():
    levels = np.full(300, 10.0)
    levels[100:104], levels[200:204] = 100, 80
    first, second = video.pick(levels, 5, 8, 20, 30)
    assert first[0] < 100 < first[1] and second[0] < 200 < second[1]
    assert all(end - start == 28 for start, end, _ in (first, second))
    assert [m[0] for m in video.pick(levels, 5, 8, 20, 30, taken=[first[:2]])] == [second[0]]
    assert len(video.pick(levels, 1, 8, 20, 30)) == 1


def test_pick_at_the_edges_and_when_nothing_happens():
    levels = np.full(60, 10.0)
    levels[58:] = 100
    assert video.pick(levels, 3, 8, 20, 30)[0][:2] == (32.0, 60.0)
    assert video.pick(np.full(60, 10.0), 3, 8, 20, 30) == [] == video.pick(np.array([]), 3, 8, 20, 30)


def test_subtitles_cannot_carry_commands():
    subs = video.subtitles([{"text": "{\\b1}hey", "start": 1, "end": 2}], "Hook\\N{x}", "C", "", 5, 2, "Bad{font},x")
    events = subs.split("[Events]")[1]
    assert "(b1)hey" in events and "HookN(x)" in events.replace("Hook,,0,0,0,,", "") and "Style: Hook,Badfontx," in subs
    assert video._time(3661.999) == "1:01:02.00"


@pytest.mark.parametrize("face, sound", [(None, True), ([0, 0, 0.3, 0.3], False)])
def test_render(tmp_path, face, sound):
    raw, logo, out = tmp_path / "raw.mp4", tmp_path / "logo.png", tmp_path / "it's: a [clip]" / "video.mp4"
    if ":" in str(out) and subprocess.os.name == "nt":
        out = tmp_path / "it's a [clip]" / "video.mp4"
    audio = ["-f", "lavfi", "-i", "sine=d=4"] if sound else []
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=4", *audio, str(raw)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=80x40", "-frames:v", "1", str(logo)], check=True)
    video.render(raw, out, video.subtitles([], "Hook", "Credit", "", 4, 2, "Noto Sans"), 4, face, str(logo))
    info = video.probe(out)
    assert (info["width"], info["height"], info["sound"]) == (1080, 1920, True) and abs(info["seconds"] - 4) < 0.2
    assert video.quality(out, 59) == ([] if sound else ["much of it is silent"])
    assert "long" in video.quality(out, 3)[0]


def test_black_video_is_a_problem(tmp_path):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=1080x1920:d=4:r=5", "-f", "lavfi", "-i", "sine=d=4",
                    str(tmp_path / "b.mp4")], check=True)
    assert video.quality(tmp_path / "b.mp4", 59) == ["much of it is a black screen"]


def test_bad_face_box(tmp_path):
    with pytest.raises(ValueError, match="face_box"):
        video.render(tmp_path / "x.mp4", tmp_path / "o.mp4", "", 4, [0.9, 0, 0.3, 0.3])
