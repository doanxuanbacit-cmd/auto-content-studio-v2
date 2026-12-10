"""Sổ cảnh: danh mục template / nhạc / SFX có nguồn + giấy phép + trạng thái duyệt. File: so-canh/so-canh.csv.
Bộ chọn template: lọc vai trò + kênh + engine + trạng thái 'duyet', ưu tiên điểm cao, tránh mẫu đã dùng trong 3 ngày.
Mẫu gốc tự viết (RM-GOC-*, HF-GOC-*) luôn là lựa chọn cuối để video không bao giờ thiếu cảnh."""
from __future__ import annotations
import csv
import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "so-canh" / "so-canh.csv"
COLS = ["ma", "loai", "vai_tro", "engine", "nguon", "giay_phep", "url_nguon", "ho_tro_916", "ho_tro_tieng_viet", "tham_so",
        "thoi_luong_min", "thoi_luong_max", "kenh", "trang_thai", "ly_do_loai", "diem_giu_chan", "lan_dung_gan_nhat"]
OPEN_LICENSES = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC0", "CC0-1.0", "OFL-1.1", "noi-bo", "Remotion-License",
                 "Pixabay Content License", "tu-tao-CC0"}


def load(path: Path = PATH) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return [dict(r) for r in csv.DictReader(f)]


def save(rows: list[dict], path: Path = PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COLS})


def mood_key(hint: str) -> str:
    h = (hint or "").lower()
    if any(k in h for k in ("căng", "cang", "tense", "cảnh báo")):
        return "cang"
    if any(k in h for k in ("vui", "upbeat", "sôi", "acoustic")):
        return "vui"
    return "nhe"


def fetch_music(row: dict, cache: Path) -> Path | None:
    """Tải (hoặc tự tạo) bài nhạc của 1 dòng Sổ cảnh. Chỉ nhận giấy phép mở (CC0/miễn phí bản quyền đã ghi)."""
    if row.get("giay_phep") not in OPEN_LICENSES:
        return None
    cache.mkdir(parents=True, exist_ok=True)
    url = row.get("url_nguon", "")
    if url.startswith("tu-tao:"):
        from .assets import generate_music
        p = cache / f"{row['ma']}.wav"
        return p if p.exists() else generate_music(p, url.split(":", 1)[1])
    if url.startswith("http"):
        p = cache / f"{row['ma']}{Path(url.split('?')[0]).suffix or '.mp3'}"
        if not p.exists():
            subprocess.run(["curl", "-fsSL", "-m", "60", "-o", str(p), url], check=True)
        return p
    local = ROOT / url
    return local if url and local.exists() else None


def choose_template(vai_tro: str, kenh: str, engine: str, used_recent: set[str], goi_y: str = "", day: str = "",
                    rows: list[dict] | None = None) -> str:
    rows = load() if rows is None else rows
    ok = [r for r in rows if r.get("loai") == "template" and r.get("vai_tro") == vai_tro and r.get("engine") == engine
          and r.get("trang_thai") == "duyet" and r.get("kenh") in (kenh, "ca_hai")]
    if goi_y and any(r["ma"] == goi_y for r in ok):
        return goi_y
    ok.sort(key=lambda r: (r["ma"] in used_recent, -float(r.get("diem_giu_chan") or 0), hashlib.md5((day + r["ma"]).encode()).hexdigest()))
    if ok:
        return ok[0]["ma"]
    return f"{'RM' if engine == 'remotion' else 'HF'}-GOC-{vai_tro}"
