"""QA sau dựng (v3): âm lượng -14 LUFS & đỉnh ≤ -1 dBTP, khung đen/đứng hình, tương phản bảng màu, nhãn bản đồ,
Whisper so lời đọc với kịch bản, ảnh tờ soát (contact sheet) để người xem nhanh. Chữ tràn được chặn từ khâu dựng (tự co cỡ chữ)
và soát bằng tờ soát."""
from __future__ import annotations
import re
import subprocess
from pathlib import Path

from .audio_mix import loudness_full
from .storyboard import NHAN_BAN_DO, contrast
from .voice import norm_tokens, score_take


def _ff(args: list[str]) -> str:
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args], capture_output=True, text=True).stderr


def contact_sheet(video: Path, out: Path, every: float = 2.0) -> Path | None:
    out.parent.mkdir(parents=True, exist_ok=True)
    _ff(["-y", "-i", str(video), "-vf", f"fps=1/{every},scale=270:-1,tile=6x4", "-frames:v", "1", str(out)])
    return out if out.exists() else None


def qa_v3(video: Path, sb: dict, whisper, workdir: Path) -> dict:
    errs, warns = [], list(sb.get("warnings") or [])
    ld = loudness_full(video)
    if ld["lufs"] is None or abs(ld["lufs"] + 14) > 1.0:
        errs.append(f"Âm lượng {ld['lufs']} LUFS (cần -14 ±1)")
    if ld["true_peak"] is not None and ld["true_peak"] > -1.0:
        errs.append(f"Đỉnh {ld['true_peak']} dBTP > -1")
    err = _ff(["-i", str(video), "-vf", "blackdetect=d=0.5:pix_th=0.05,freezedetect=n=0.001:d=4", "-an", "-f", "null", "-"])
    if "black_start" in err:
        errs.append("Có đoạn khung đen ≥ 0,5 s")
    if "freeze_start" in err:
        warns.append("Có đoạn hình đứng yên ≥ 4 s")
    c = sb["props"]["bang_mau"]
    for a, b in (("chu", "nen"), ("chu", "be_mat")):
        r = contrast(c[a], c[b])
        if r < 4.5:
            errs.append(f"Tương phản {a}/{b} = {r:.1f} < 4,5")
    for s in sb["props"]["shots"]:
        if s["vai_tro"] == "ban_do_vn":
            nb = (s.get("tham_so") or {}).get("nhan_bat_buoc") or []
            if not all(x in nb for x in NHAN_BAN_DO) or not sb["props"].get("map_src"):
                errs.append("Bản đồ thiếu nhãn Hoàng Sa/Trường Sa hoặc thiếu tệp bản đồ đã duyệt")
    # lời đọc: điểm khớp từng đoạn (đã chấm lúc chọn bản) + nghe lại cả video nếu có Whisper
    seg_scores = [s.score for s in sb["segments"]]
    low = [i + 1 for i, s in enumerate(sb["segments"]) if s.score < 0.6 and s.transcript]
    if low:
        warns.append(f"Đoạn đọc khớp kém (Whisper < 0,6): {low}")
    en = sorted({t for s in sb["segments"] for t in s.english_missed})
    if en:
        warns.append("Từ tiếng Anh có thể đọc lệch: " + ", ".join(en[:10]))
    full_score = None
    if whisper:
        try:
            heard = whisper.words(video)
            full_score = round(max(score_take(" ".join(s.text for s in sb["segments"]), heard),
                                   score_take(" ".join(s.caption for s in sb["segments"]), heard)), 3)
            if full_score < 0.5:   # cả video có nhạc nền nên Whisper khớp thấp hơn từng đoạn
                errs.append(f"Whisper nghe lại cả video khớp kịch bản thấp ({full_score})")
        except Exception as e:
            warns.append(f"Không nghe lại được bằng Whisper: {type(e).__name__}")
    sheet = contact_sheet(video, workdir / "to-soat.jpg")
    return {"ok": not errs, "loi": errs, "canh_bao": warns, "lufs": ld["lufs"], "true_peak": ld["true_peak"],
            "khop_tung_doan": seg_scores, "khop_ca_video": full_score, "to_soat": str(sheet) if sheet else None}
