"""Everything that touches video files. All through ffmpeg, with argument lists and no shell."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

WIDTH, HEIGHT, FPS = 1080, 1920, 30


def _tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"{name} is not installed. See docs/setup.md")
    return found


def _run(name: str, args: list[str], cwd: Path | None = None, timeout: int = 1800) -> subprocess.CompletedProcess:
    res = subprocess.run([_tool(name), *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                         encoding="utf-8", errors="replace", timeout=timeout)
    if res.returncode:
        raise RuntimeError(f"{name} failed: " + " ".join(res.stderr.strip().splitlines()[-4:])[:500])
    return res


def probe(path: Path) -> dict:
    info = json.loads(_run("ffprobe", ["-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                                       "-of", "json", str(path)]).stdout)
    streams = info.get("streams", [])
    picture = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not picture:
        raise ValueError(f"{Path(path).name} has no picture")
    return {"seconds": float(info["format"].get("duration") or 0), "width": picture["width"],
            "height": picture["height"], "sound": any(s.get("codec_type") == "audio" for s in streams)}


def loudness(path: Path) -> np.ndarray:
    """Loudness of every second. Read as a stream, so hours of video need little memory."""
    proc = subprocess.Popen([_tool("ffmpeg"), "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000",
                             "-f", "s16le", "-"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out = []
    with proc:
        while chunk := proc.stdout.read(16000):
            samples = np.frombuffer(chunk[:len(chunk) // 2 * 2], dtype=np.int16).astype(np.float64)
            out.append(float(np.sqrt(np.mean(samples ** 2))) if samples.size else 0.0)
    if proc.returncode:
        raise RuntimeError("could not read the sound of this video")
    return np.array(out)


def pick(levels: np.ndarray, count: int, before: float, after: float, gap: float, taken=()) -> list[tuple[float, float, float]]:
    """The loudest moments (start, end, score), far enough apart and not overlapping `taken` sections."""
    if levels.size < 5:
        return []
    padded = np.pad(levels, (2, 3), mode="edge")        # even out over 6 s without a false dip at both ends
    smooth = np.convolve(padded, np.ones(6) / 6, mode="valid")
    spread = smooth.std()
    if spread < 1e-6:
        return []
    score = (smooth - smooth.mean()) / spread
    length, found = float(levels.size), []
    for second in np.argsort(-score, kind="stable"):
        if len(found) >= count or score[second] < 1:    # at least clearly louder than usual
            break
        start = max(0.0, float(second) - before)
        end = min(length, start + before + after)
        start = max(0.0, end - before - after)
        if any(start < b + gap and end > a - gap for a, b, _ in found) or any(start < b and end > a for a, b in taken):
            continue
        found.append((start, end, round(float(score[second]), 2)))
    return sorted(found)


def cut(source: Path, start: float, end: float, out: Path) -> None:
    _run("ffmpeg", ["-y", "-v", "error", "-ss", f"{start:.2f}", "-i", str(source), "-t", f"{end - start:.2f}",
                    "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])


def hear(path: Path, model: str, language: str = "") -> list[dict] | None:
    """Spoken words with times, on this computer. None if the captions extra is not installed."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    raw = subprocess.run([_tool("ffmpeg"), "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], stdin=subprocess.DEVNULL, capture_output=True, timeout=600).stdout
    segments, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(
        np.frombuffer(raw, dtype=np.float32), word_timestamps=True, vad_filter=True, language=language or None)
    return [{"text": w.word.strip(), "start": float(w.start), "end": float(w.end)}
            for s in segments for w in (s.words or []) if w.word.strip()]


def _plain(text: str) -> str:
    """Text can never carry subtitle commands."""
    return " ".join(text.replace("\\", "").replace("{", "(").replace("}", ")").split())


def _time(seconds: float) -> str:
    hundredths = max(0, round(seconds * 100))
    return f"{hundredths // 360000}:{hundredths // 6000 % 60:02d}:{hundredths // 100 % 60:02d}.{hundredths % 100:02d}"


def subtitles(words: list[dict], hook: str, credit: str, brand: str, seconds: float, hook_seconds: float, font: str) -> str:
    font = re.sub(r"[^\w \-]", "", font) or "Noto Sans"

    def style(name, size, colour, border, outline, align, margin, back="&H00101010"):
        return (f"Style: {name},{font},{size},{colour},&H00FFFFFF,&H00000000,{back},1,0,0,0,100,100,0,0,{border},"
                f"{outline},0,{align},70,70,{margin},1")
    head = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {WIDTH}", f"PlayResY: {HEIGHT}", "WrapStyle: 0", "",
            "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
            "MarginL, MarginR, MarginV, Encoding",
            style("Hook", 84, "&H00FFFFFF", 3, 22, 8, 250), style("Words", 78, "&H00FFFFFF", 1, 7, 2, 560),
            style("Credit", 38, "&H20FFFFFF", 1, 3, 2, 150), style("Brand", 36, "&H40FFFFFF", 1, 3, 9, 60), "",
            "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    lines = []

    def show(start, end, name, text):
        if text and end > start:
            lines.append(f"Dialogue: 0,{_time(start)},{_time(min(end, seconds))},{name},,0,0,0,,{text}")
    show(0, hook_seconds, "Hook", _plain(hook))
    show(0, seconds, "Credit", _plain(credit))
    show(0, seconds, "Brand", _plain(brand))
    for n in range(0, len(words), 3):
        group = words[n:n + 3]
        for i, word in enumerate(group):
            end = group[i + 1]["start"] if i + 1 < len(group) else word["end"]
            if word["start"] < seconds:
                show(word["start"], end, "Words", " ".join(
                    "{\\c&H00F7FF&}" + _plain(w["text"]) + "{\\r}" if k == i else _plain(w["text"])
                    for k, w in enumerate(group)))
    return "\n".join(head + lines) + "\n"


def render(raw: Path, out: Path, subs: str, seconds: float, face: list[float] | None = None, overlay: str = "") -> None:
    """Vertical video: the full picture over a blurred copy, or the face camera above the game."""
    out.parent.mkdir(parents=True, exist_ok=True)
    (out.parent / "subs.ass").write_text(subs, encoding="utf-8")
    if face:
        x, y, w, h = (float(v) for v in face)
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 - x + 1e-9 and 0 < h <= 1 - y + 1e-9):
            raise ValueError("face_box needs four numbers from 0 to 1: left, top, width, height")
        top = HEIGHT * 2 // 5
        picture = (f"[0:v]split=2[c][g];[c]crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale={WIDTH}:{top}:"
                   f"force_original_aspect_ratio=increase,crop={WIDTH}:{top},setsar=1[cam];[g]scale={WIDTH}:{HEIGHT - top}:"
                   f"force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT - top},setsar=1[game];[cam][game]vstack")
    else:
        picture = (f"[0:v]split=2[a][b];[a]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
                   f"crop={WIDTH}:{HEIGHT},boxblur=28:2,eq=brightness=-0.14,setsar=1[bg];[b]scale={WIDTH}:{HEIGHT}:"
                   "force_original_aspect_ratio=decrease,setsar=1[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
    inputs, info = ["-i", str(raw.resolve())], probe(raw)
    if not info["sound"]:
        inputs += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    if overlay:
        picture += f"[base];[{inputs.count('-i')}:v]scale=700:-1,format=rgba[logo];[base][logo]overlay=(W-w)/2:1130"
        inputs += ["-loop", "1", "-i", overlay]
    # the subtitle file is named relative to the working folder: no path to escape, also on Windows
    graph = f"{picture},fps={FPS},format=yuv420p,ass=subs.ass[v]"
    graph += (";[0:a]" if info["sound"] else ";[1:a]")
    graph += ("loudnorm=I=-14:TP=-1.5:LRA=11," if info["sound"] else "") + f"afade=t=out:st={max(0, seconds - 0.5):.2f}:d=0.5[a]"
    _run("ffmpeg", ["-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
                    "-t", f"{seconds:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart",
                    str(out.resolve())], cwd=out.parent)


def quality(path: Path, longest: float) -> list[str]:
    """Technical problems that make a clip unfit to post."""
    info, problems = probe(path), []
    if not 3 <= info["seconds"] <= longest + 0.5:
        problems.append(f"it is {info['seconds']:.0f} seconds long (allowed: 3 to {longest:.0f})")
    if (info["width"], info["height"]) != (WIDTH, HEIGHT):
        problems.append(f"the size is {info['width']}x{info['height']}, not {WIDTH}x{HEIGHT}")
    log = _run("ffmpeg", ["-hide_banner", "-i", str(path), "-vf", "blackdetect=d=0.5:pix_th=0.10", "-af",
                          "silencedetect=n=-45dB:d=2", "-f", "null", "-"]).stderr
    if sum(map(float, re.findall(r"black_duration:([\d.]+)", log))) > 0.3 * info["seconds"]:
        problems.append("much of it is a black screen")
    if sum(map(float, re.findall(r"silence_duration: ([\d.]+)", log))) > 0.4 * info["seconds"]:
        problems.append("much of it is silent")
    return problems
