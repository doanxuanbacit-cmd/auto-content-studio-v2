"""Dựng video: TTS từng cảnh -> khung hình template -> FFmpeg ghép -> chuẩn hóa -14 LUFS.
Dùng FFmpeg + Pillow (miễn phí). Đây là lớp dự phòng cuối của engines.render_any (Remotion → HyperFrames → FFmpeg).
Remotion miễn phí cho công ty ≤ 3 người – công ty anh Bắc 1 người nên đủ điều kiện (kiểm lại khi tăng nhân sự)."""
from __future__ import annotations
import json
import re
import subprocess
import tempfile
from pathlib import Path

from .log import get_logger
from .models import Script
from .templates import pick_fonts, render_frame

log = get_logger("render")


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg lỗi: {p.stderr[-800:]}")
    return p.stderr


def render_script(cfg, sc: Script, tts, out: Path) -> dict:
    rc = cfg.settings["render"]
    brand = cfg.settings["brand"][sc.group]
    f = pick_fonts(cfg)
    voice = brand.get("voice", "")
    if hasattr(tts, "resolve_voice"):
        voice = tts.resolve_voice(voice, 0 if sc.group == "bma" else 1)
    scenes = list(sc.scenes)
    if sc.cta and sc.cta not in scenes[-1].voice:
        from .models import Scene
        scenes.append(Scene(on_screen=sc.cta[:60], voice=sc.cta))
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        img_list, wav_list = [], []
        for i, s in enumerate(scenes):
            wav = tdp / f"s{i}.wav"
            dur = tts.synth(s.voice, wav, voice)
            png = tdp / f"s{i}.png"
            render_frame(sc.template, i, len(scenes), s, sc, brand, f, png)
            img_list.append((png, dur + 0.25)); wav_list.append(wav)
        (tdp / "img.txt").write_text("".join(f"file '{p}'\nduration {d:.3f}\n" for p, d in img_list)
                                     + f"file '{img_list[-1][0]}'\n", encoding="utf-8")
        # mỗi wav thêm 0.25s im lặng cho khớp khung hình
        (tdp / "aud.txt").write_text("".join(f"file '{w}'\nfile '{tdp / 'gap.wav'}'\n" for w in wav_list), encoding="utf-8")
        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "0.25", str(tdp / "gap.wav")])
        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(tdp / "aud.txt"),
              "-ar", "48000", "-ac", "1", str(tdp / "voice.wav")])
        _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(tdp / "img.txt"),
              "-i", str(tdp / "voice.wav"),
              "-vf", f"fps={rc['fps']},scale={rc['width']}:{rc['height']},format=yuv420p",
              "-af", f"loudnorm=I={rc['target_lufs']}:TP=-1.5:LRA=11,aresample=48000",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k",
              "-movflags", "+faststart", "-shortest", str(out)])
    return probe(out)


def probe(path: Path) -> dict:
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format",
                                   str(path)], capture_output=True, text=True, check=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    return {"duration": float(j["format"]["duration"]), "width": v["width"], "height": v["height"],
            "has_audio": any(s["codec_type"] == "audio" for s in j["streams"]), "lufs": loudness(path)}


def loudness(path: Path) -> float | None:
    err = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-filter_complex", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return float(m[-1]) if m else None


def qa_video(cfg, info: dict) -> list[str]:
    """8.5A kỹ thuật."""
    rc = cfg.settings["render"]
    errs = []
    if (info["width"], info["height"]) != (rc["width"], rc["height"]):
        errs.append(f"Sai khung {info['width']}x{info['height']}")
    if not (rc["min_seconds"] <= info["duration"] <= rc["max_seconds"]):
        errs.append(f"Độ dài {info['duration']:.1f}s ngoài khoảng {rc['min_seconds']}-{rc['max_seconds']}s")
    if not info["has_audio"]:
        errs.append("Không có tiếng")
    if info["lufs"] is None or abs(info["lufs"] - rc["target_lufs"]) > rc["lufs_tolerance"]:
        errs.append(f"Âm lượng {info['lufs']} LUFS lệch mục tiêu {rc['target_lufs']}")
    return errs
