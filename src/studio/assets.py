"""Tài nguyên: B-roll Pixabay (secret PIXABAY_API_KEY – không in, không ghi log), nhạc nền CC0 từ Sổ cảnh (xoay vòng),
bản đồ VN đã duyệt, khung tên Founder (chỉ BMA)."""
from __future__ import annotations
import hashlib
import os
import subprocess
from pathlib import Path

from .log import get_logger
from . import so_canh

log = get_logger("assets")
ROOT = Path(__file__).resolve().parents[2]
CACHE = Path(os.environ.get("STUDIO_ASSET_CACHE", Path.home() / ".cache" / "xuong-video"))
MAP_SVG = ROOT / "assets" / "ban-do-vn-da-duyet.svg"
FOUNDER = ROOT / "assets" / "khung-ten-founder.png"


def pixabay_key() -> str | None:
    k = os.environ.get("PIXABAY_API_KEY", "").strip()
    return k or None


def broll(query: str, http=None) -> dict | None:
    """Tìm 1 video Pixabay cho từ khoá. Thiếu khoá / lỗi mạng → None (bỏ lớp B-roll, không lỗi)."""
    key = pixabay_key()
    if not key or not query:
        return None
    try:
        import requests
        http = http or requests
        r = http.get("https://pixabay.com/api/videos/", params={"key": key, "q": query[:100], "safesearch": "true", "per_page": 5,
                                                                "video_type": "film"}, timeout=20)
        if r.status_code != 200:
            log.warning("Pixabay trả mã %s cho từ khoá %r (bỏ B-roll)", r.status_code, query); return None
        hits = r.json().get("hits") or []
        hits.sort(key=lambda h: (-(h.get("videos", {}).get("medium", {}).get("height", 0) >= 720), h.get("duration", 99)))
        for h in hits:
            v = (h.get("videos") or {}).get("medium") or (h.get("videos") or {}).get("small")
            if not v or not v.get("url"):
                continue
            dst = CACHE / "broll" / f"pixabay_{h['id']}.mp4"
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                with http.get(v["url"], timeout=60, stream=True) as d:
                    if d.status_code != 200:
                        continue
                    with open(dst, "wb") as f:
                        for ch in d.iter_content(1 << 16):
                            f.write(ch)
            return {"path": dst, "id": h["id"], "user": h.get("user", ""), "page": h.get("pageURL", ""),
                    "nguon": "Pixabay", "giay_phep": "Pixabay Content License"}
    except Exception as e:   # không đưa chuỗi lỗi gốc ra log vì có thể chứa URL kèm khoá
        log.warning("Pixabay lỗi (%s) – bỏ B-roll", type(e).__name__)
    return None


def generate_music(path: Path, mood: str, seconds: float = 120.0) -> Path:
    """Nhạc nền tự tạo bằng ffmpeg (dự án sở hữu, phát hành CC0): pad hợp âm êm + nhịp nhẹ. Dùng khi Sổ cảnh chưa có bài tải về."""
    prog = {"nhe": [(220.0, 277.18, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)],
            "vui": [(261.63, 329.63, 392.0), (293.66, 369.99, 440.0), (246.94, 311.13, 369.99), (261.63, 329.63, 392.0)],
            "cang": [(220.0, 261.63, 329.63), (207.65, 246.94, 311.13), (196.0, 233.08, 293.66), (207.65, 246.94, 311.13)]}
    chords = prog.get(mood, prog["nhe"])
    bar = 2.4 if mood != "vui" else 2.0
    terms = []
    for k, ch in enumerate(chords):
        gate = f"between(mod(t,{bar * 4:.2f}),{k * bar:.2f},{(k + 1) * bar:.2f})"
        tone = "+".join(f"sin(2*PI*{f}*t)+0.4*sin(2*PI*{f * 2}*t)" for f in ch)
        terms.append(f"{gate}*({tone})")
    pulse = f"(0.55+0.45*pow(sin(PI*t*{2 / bar * 2:.3f}),8))"
    expr = f"0.06*{pulse}*(" + "+".join(terms) + ")"
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc=exprs='{expr}':s=48000:d={seconds}",
                    "-af", "lowpass=f=2400,aecho=0.8:0.7:60|120:0.25|0.15,afade=t=in:d=1", "-ac", "2", str(path)], check=True)
    return path


def music_for(group: str, mood_hint: str, day: str, recent: list[str]) -> tuple[Path | None, dict]:
    """Chọn bài trong Sổ cảnh (loai=nhac, có nguồn), không lặp bài đã dùng gần đây của kênh."""
    rows = [r for r in so_canh.load() if r.get("loai") == "nhac" and r.get("trang_thai") in ("duyet", "moi")
            and r.get("kenh") in (group, "ca_hai")]
    if not rows:
        return None, {}
    want = so_canh.mood_key(mood_hint)
    rows.sort(key=lambda r: (r["ma"] in recent, want not in (r.get("tham_so") or ""), hashlib.md5((day + r["ma"]).encode()).hexdigest()))
    for r in rows:
        try:
            p = so_canh.fetch_music(r, CACHE / "nhac")
            if p:
                return p, r
        except Exception as e:
            log.warning("Không lấy được nhạc %s: %s", r["ma"], type(e).__name__)
    return None, {}


def map_svg() -> Path | None:
    return MAP_SVG if MAP_SVG.exists() else None


def founder_png() -> Path | None:
    for p in (FOUNDER, ROOT / "assets" / "KHUNG-TEN_Founder_MauA.png"):
        if p.exists():
            return p
    return None
