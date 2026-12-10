"""Trộn âm v3: giọng + nhạc nền (hạ ~0,14 khi có giọng) + SFX có nguyên nhân → -14 LUFS, đỉnh ≤ -1 dBTP (loudnorm 2 lượt)."""
from __future__ import annotations
import json
import math
import random
import re
import struct
import subprocess
import wave
from pathlib import Path

from .log import get_logger

log = get_logger("audio")
SR = 48000
SFX_KINDS = ("whoosh", "pop", "click", "tick", "riser_impact")


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg lỗi: {p.stderr[-600:]}")
    return p.stderr


def _write_wav(path: Path, samples: list[float]):
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max(1e-6, max(abs(x) for x in samples))
    k = 0.89 / peak
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x * k)) * 32767)) for x in samples))


def make_sfx(kind: str, variant: int, path: Path) -> Path:
    """SFX tự tạo (CC0 – của dự án): nhiễu lọc/xung ngắn; không dùng âm 'chime/ding' tổng hợp (skill 04)."""
    rnd = random.Random(f"{kind}-{variant}")
    out: list[float] = []
    if kind == "whoosh":
        n = int(SR * (0.32 + 0.06 * variant)); lp = 0.0
        for i in range(n):
            x = i / n
            env = math.sin(math.pi * x) ** 2
            a = 0.02 + 0.25 * x                      # lọc mở dần: tiếng gió vút
            lp += a * (rnd.uniform(-1, 1) - lp)
            out.append(lp * env)
    elif kind == "pop":
        n = int(SR * 0.12); f0 = 520 + 90 * variant
        for i in range(n):
            t = i / SR
            out.append(math.sin(2 * math.pi * (f0 - 2400 * t) * t) * math.exp(-t * 38))
    elif kind in ("click", "tick"):
        n = int(SR * (0.03 if kind == "tick" else 0.05))
        for i in range(n):
            t = i / SR
            out.append(rnd.uniform(-1, 1) * math.exp(-t * (260 if kind == "tick" else 160)))
    elif kind == "riser_impact":
        n1 = int(SR * 0.9); lp = 0.0
        for i in range(n1):
            x = i / n1
            lp += (0.01 + 0.3 * x * x) * (rnd.uniform(-1, 1) - lp)
            out.append(lp * x * 0.8)
        for i in range(int(SR * 0.35)):
            t = i / SR
            out.append((math.sin(2 * math.pi * 55 * t) * 0.9 + rnd.uniform(-1, 1) * 0.3) * math.exp(-t * 9))
    _write_wav(path, out)
    return path


def sfx_file(cache: Path, kind: str, variant: int) -> Path:
    p = cache / f"sfx_{kind}_{variant}.wav"
    if not p.exists():
        make_sfx(kind, variant, p)
    return p


def auto_sfx_events(shots: list[dict], fps: int) -> list[dict]:
    """SFX chỉ khi có nguyên nhân trên hình; đặt sau hình 1 frame; tối đa 1 SFX / 1,5 s; xoay vòng bản."""
    ev = []
    for i, s in enumerate(shots):
        t0 = s["from"] / fps
        given = s.get("sfx") or []
        if given:
            for g in given:
                if g.get("loai") in SFX_KINDS:
                    ev.append({"t": max(0.0, t0 + float(g.get("luc", 0)) + 1 / fps), "kind": g["loai"], "why": g.get("nguyen_nhan", "")})
            continue
        if i > 0 and s.get("chuyen_canh") in ("whip", "zoom_xuyen", "phong_to_vat", "morph"):
            ev.append({"t": t0 + 1 / fps, "kind": "whoosh", "why": f"chuyển cảnh {s['chuyen_canh']}"})
        role = s["vai_tro"]
        if role in ("the_so_lieu", "teaser_cai_moc", "cta_ket", "san_pham_hero"):
            ev.append({"t": t0 + 0.35, "kind": "pop", "why": f"{role} đáp"})
        elif role == "man_hinh_thao_tac":
            ev.append({"t": t0 + s["dur"] / fps * 0.6, "kind": "click", "why": "con trỏ bấm"})
        elif role in ("checklist_pop", "quy_trinh_buoc"):
            ev.append({"t": t0 + 0.2, "kind": "click", "why": "mục bật ra"})
        elif role == "code_lenh":
            ev.append({"t": t0 + 0.2, "kind": "tick", "why": "chữ gõ dần"})
    ev.sort(key=lambda e: e["t"])
    kept, last, count = [], -9.0, {}
    riser_used = False
    for e in ev:
        if e["t"] - last < 1.5:
            continue
        if e["kind"] == "riser_impact":
            if riser_used:
                continue
            riser_used = True
        count[e["kind"]] = count.get(e["kind"], 0) + 1
        e["variant"] = count[e["kind"]] % (3 if e["kind"] == "whoosh" else 2)
        kept.append(e); last = e["t"]
    return kept


def _measure(inputs: list[str], fc: str) -> dict:
    err = _run(["ffmpeg", "-hide_banner", "-nostats", *inputs, "-filter_complex", fc + ",loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    return json.loads(m.group(0)) if m else {}


def mix(voice_wav: Path, total: float, out: Path, music: Path | None, speech: list[tuple[float, float]],
        sfx: list[dict], sfx_cache: Path, duck: float = 0.14, bed: float = 0.30) -> dict:
    """Trộn và chuẩn hoá. speech = các khoảng có giọng (giây) để hạ nhạc chính xác về ~0,14."""
    inputs = ["-i", str(voice_wav)]
    parts = ["[0:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur=%.3f[v]" % total]
    labels = ["[v]"]
    idx = 1
    if music and Path(music).exists():
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        cond = "+".join(f"between(t,{max(0, a - 0.15):.2f},{b + 0.25:.2f})" for a, b in speech) or "0"
        parts.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.3f},asetpts=N/SR/TB,"
                     f"volume='if({cond},{duck},{bed})':eval=frame,afade=t=in:d=0.6,afade=t=out:st={max(0, total - 1.5):.3f}:d=1.5[m]")
        labels.append("[m]"); idx += 1
    for e in sfx:
        f = sfx_file(sfx_cache, e["kind"], e.get("variant", 0))
        inputs += ["-i", str(f)]
        ms = int(e["t"] * 1000)
        parts.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.32,adelay={ms}|{ms}[s{idx}]")
        labels.append(f"[s{idx}]"); idx += 1
    fc = ";".join(parts) + ";" + "".join(labels) + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0,atrim=0:{total:.3f}"
    meas = _measure(inputs, fc)
    ln = "loudnorm=I=-14:TP=-1.5:LRA=11"
    if meas:
        ln += (f":measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:measured_LRA={meas['input_lra']}"
               f":measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:linear=true")
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc + "," + ln + ",aresample=48000",
          "-ac", "2", "-ar", "48000", str(out)])
    return {"music": str(music) if music else None, "sfx": [{k: e[k] for k in ("t", "kind", "why")} for e in sfx]}


def concat_voice(segments: list, gap: float, lead: float, out: Path) -> list[tuple[float, float]]:
    """Nối giọng: [lead] seg0 [gap] seg1 ... Trả về khoảng có giọng."""
    tmp = out.parent
    sil = lambda d, p: _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{d:.3f}", str(p)])
    sil(lead, tmp / "_lead.wav"); sil(gap, tmp / "_gap.wav")
    lst, t, spans = ["file '_lead.wav'"], lead, []
    for i, s in enumerate(segments):
        lst.append(f"file '{Path(s.wav).resolve()}'")
        spans.append((t, t + s.duration)); t += s.duration
        if i < len(segments) - 1:
            lst.append("file '_gap.wav'"); t += gap
    (tmp / "_voice.txt").write_text("\n".join(lst) + "\n", encoding="utf-8")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(tmp / "_voice.txt"),
          "-ar", "48000", "-ac", "1", str(out)])
    return spans


def loudness_full(path: Path) -> dict:
    err = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
    return {"lufs": float(i[-1]) if i else None, "true_peak": float(tp[-1]) if tp and tp[-1] != "-inf" else None}
