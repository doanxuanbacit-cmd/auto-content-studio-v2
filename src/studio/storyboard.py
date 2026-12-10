"""Storyboard v3: chuyển Script (khuôn GOI-VIDEO v2 hoặc v3) thành danh sách shot có mốc frame cho Remotion/HyperFrames.
- v3: đọc scenes[].shots, phu_de, bang_mau, lop_phu... (giữ trong Scene.extra / Script.extra).
- v2: tự suy shot từ on_screen/voice theo luật skill xuong-video-tu-dong (đổi hình 1,5–3 s, không lặp vai trò liền kề).
Nhận diện kênh luôn bị khoá cứng ở đây (không tin JSON): BMA nhấn #00D9F5 nền #0B1220 có khung Founder; CN nhấn #EE4D2D, không khung Founder, có nhãn tiếp thị liên kết."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Any

from .models import Scene, Script

ROLES = ["hook_kinetic", "teaser_cai_moc", "headline_tin", "the_so_lieu", "bieu_do", "so_sanh_chia_doi", "quy_trinh_buoc",
         "checklist_pop", "man_hinh_thao_tac", "code_lenh", "so_do_khoi", "an_du_doi_thuong", "highlight_tu_khoa", "canh_bao",
         "dung_sai", "broll_chu_lon", "san_pham_hero", "thong_so_san_pham", "ban_do_vn", "cta_ket"]
CN_ONLY = {"san_pham_hero", "thong_so_san_pham"}
TRANSITIONS = ["cat", "whip", "zoom_xuyen", "phong_to_vat", "doi_mau_nen", "morph"]
NHAN_BAN_DO = ["QĐ. Hoàng Sa (Việt Nam)", "QĐ. Trường Sa (Việt Nam)"]

BRAND = {
    "bma": {"nhan_kenh": "#00D9F5", "nen": "#0B1220"},
    "cn": {"nhan_kenh": "#EE4D2D"},
}
DEFAULT_PALETTE = {
    "bma": {"chu_de": "mặc định BMA", "nen": "#0B1220", "be_mat": "#16213A", "chu": "#F8FAFC", "chu_phu": "#94A3B8",
            "nhan_noi_dung": "#FFC53D", "nhan_kenh": "#00D9F5"},
    "cn": {"chu_de": "mặc định Deal Ngon", "nen": "#FFF8EE", "be_mat": "#FFFFFF", "chu": "#1F2937", "chu_phu": "#6B7280",
           "nhan_noi_dung": "#166534", "nhan_kenh": "#EE4D2D"},
}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _lum(h: str) -> float:
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted([_lum(a), _lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def palette_for(sc: Script) -> dict:
    g = "bma" if sc.group == "bma" else "cn"
    base = dict(DEFAULT_PALETTE[g])
    bm = (sc.extra or {}).get("bang_mau") or {}
    for k in ("nen", "be_mat", "chu", "chu_phu", "nhan_noi_dung"):
        if isinstance(bm.get(k), str) and HEX.match(bm[k]):
            base[k] = bm[k]
    if bm.get("chu_de"):
        base["chu_de"] = str(bm["chu_de"])[:60]
    base["nhan_kenh"] = BRAND[g]["nhan_kenh"]          # khoá cứng
    # tương phản chữ/nền tối thiểu 4,5:1 – sai thì quay về bảng mặc định của kênh
    if contrast(base["chu"], base["nen"]) < 4.5 or contrast(base["chu"], base["be_mat"]) < 4.5:
        base = dict(DEFAULT_PALETTE[g]) | {"chu_de": base.get("chu_de", "")}
    return base


def overlays_for(sc: Script) -> dict:
    lp = dict((sc.extra or {}).get("lop_phu") or {})
    out = {"phu_de_karaoke": lp.get("phu_de_karaoke", True) is not False, "thanh_tien_trinh": True}
    if sc.group == "bma":
        out.update(khung_founder=lp.get("khung_founder", True) is not False, nhan_tiep_thi=False)
    else:
        out.update(khung_founder=False, nhan_tiep_thi=True)
    return out


def _words(s: str) -> list[str]:
    return [w for w in re.split(r"\s+", s or "") if w]


def short_text(s: str, n: int = 7) -> str:
    w = _words(s)
    return " ".join(w[:n]) + ("…" if len(w) > n else "")


def _guess_keyword(text: str) -> str:
    m = re.search(r"\d[\d.,%]*\s*\S*", text)
    if m:
        return m.group(0).strip()
    ws = sorted(_words(re.sub(r"[^\w\sÀ-ỹ]", " ", text)), key=len, reverse=True)
    return ws[0] if ws else ""


def _guess_role(i: int, n: int, s: Scene, sc: Script, prev: str | None) -> str:
    t = f"{s.on_screen} {s.voice}".lower()
    if i == 0:
        return "san_pham_hero" if sc.group == "cn" and sc.products else "hook_kinetic"
    if i == n - 1:
        return "cta_ket"
    cands = []
    if re.search(r"lát nữa|cuối video|chút nữa", t): cands.append("teaser_cai_moc")
    if re.search(r"\d", s.on_screen or ""): cands.append("the_so_lieu")
    if re.search(r"bước|→|->", t): cands.append("quy_trinh_buoc")
    if re.search(r"điểm trừ|lưu ý|cẩn thận|đừng|cảnh báo|rủi ro", t): cands.append("canh_bao")
    if re.search(r"prompt|câu lệnh|gõ|lệnh", t): cands.append("code_lenh")
    if re.search(r"giống như|như là|ví như", t): cands.append("an_du_doi_thuong")
    if re.search(r"hợp|không hợp|nên|không nên", t): cands.append("checklist_pop")
    if sc.group == "cn" and sc.products and re.search(r"đánh giá|thông số|pin|công suất|sao", t): cands.append("thong_so_san_pham")
    cands += ["highlight_tu_khoa", "broll_chu_lon", "headline_tin" if sc.group == "bma" else "checklist_pop", "highlight_tu_khoa"]
    for r in cands:
        if r != prev:
            return r
    return "highlight_tu_khoa" if prev != "highlight_tu_khoa" else "broll_chu_lon"


def _derive_params(role: str, s: Scene, sc: Script) -> dict:
    t = s.on_screen or s.voice
    p0 = sc.products[0] if sc.products else None
    day = (p0.checked_at if p0 else "")[:10]
    dmy = f"{day[8:10]}/{day[5:7]}" if len(day) == 10 else ""
    if role == "the_so_lieu":
        m = re.search(r"[\d.,]+", t)
        return {"so": m.group(0) if m else "", "nhan": short_text(re.sub(r"[\d.,]+", "", t, 1).strip(), 6), "tai_ngay": dmy if sc.group == "cn" else ""}
    if role == "quy_trinh_buoc":
        parts = [x.strip() for x in re.split(r"→|->|,", t) if x.strip()]
        return {"buoc": parts[:4] if len(parts) > 1 else [short_text(t, 4)]}
    if role == "checklist_pop":
        parts = [x.strip() for x in re.split(r"[,;·]", t) if x.strip()]
        return {"muc": [{"chu": short_text(x, 6), "dau": "dung"} for x in parts[:3]]}
    if role == "canh_bao":
        return {"muc_do": "manh" if re.search(r"đừng|cảnh báo|nguy", t.lower()) else "nhe"}
    if role == "headline_tin":
        src = sc.sources[0] if sc.sources else ""
        host = re.sub(r"^https?://(www\.)?", "", src).split("/")[0]
        return {"nguon": host}
    if role == "code_lenh":
        return {"noi_dung": t, "kieu": "prompt"}
    if role == "san_pham_hero" and p0:
        return {"ma_sp": p0.item_id, "ten": p0.name[:60], "gia": f"{int(p0.price):,}đ".replace(",", ".") if p0.price else "", "tai_ngay": dmy, "nhan_tiep_thi": True}
    if role == "thong_so_san_pham" and p0:
        rows = []
        if p0.rating: rows.append({"nhan": "Đánh giá", "gia_tri": f"{p0.rating:g}/5"})
        if p0.sales: rows.append({"nhan": "Đã bán", "gia_tri": f"{p0.sales:,}".replace(",", ".")})
        if p0.price: rows.append({"nhan": "Giá", "gia_tri": f"{int(p0.price):,}đ".replace(",", ".")})
        return {"ma_sp": p0.item_id, "dong": rows, "tai_ngay": dmy}
    if role == "cta_ket":
        return {"hanh_dong": short_text(sc.cta or t, 6), "nhan_tiep_thi": sc.group == "cn"}
    return {}


@dataclass
class ShotPlan:
    vai_tro: str
    weight: float
    chu: str
    tu_khoa: str = ""
    tham_so: dict = field(default_factory=dict)
    chuyen_canh: str = "cat"
    broll_tu_khoa: str = ""
    sfx: list = field(default_factory=list)
    bien_the: str = ""
    template_goi_y: str = ""
    scene_index: int = 0


def scenes_with_cta(sc: Script) -> list[Scene]:
    scenes = list(sc.scenes)
    if sc.cta and sc.cta not in scenes[-1].voice:
        scenes.append(Scene(on_screen=sc.cta[:60], voice=sc.cta, extra={"_cta": True}))
    return scenes


def plan_shots(sc: Script, scenes: list[Scene] | None = None) -> list[ShotPlan]:
    """Danh sách shot (chưa có mốc thời gian). Sửa vi phạm: vai trò lạ, CN-only ở BMA, trùng liền kề, bản đồ thiếu nhãn."""
    scenes = scenes or scenes_with_cta(sc)
    out: list[ShotPlan] = []
    prev = None
    trans_cycle = ["whip", "zoom_xuyen", "cat", "phong_to_vat", "morph", "cat", "doi_mau_nen"]
    for i, s in enumerate(scenes):
        raw = (s.extra or {}).get("shots") or []
        shots = []
        for r in raw:
            if not isinstance(r, dict):
                continue
            role = r.get("vai_tro") or r.get("canh") or ""
            if role not in ROLES or (role in CN_ONLY and sc.group != "cn"):
                role = ""
            shots.append(ShotPlan(vai_tro=role, weight=float(r.get("thoi_luong") or 2.2), chu=short_text(str(r.get("chu") or s.on_screen), 7),
                                  tu_khoa=str(r.get("tu_khoa") or ""), tham_so=dict(r.get("tham_so") or {}),
                                  chuyen_canh=r.get("chuyen_canh") if r.get("chuyen_canh") in TRANSITIONS else "",
                                  broll_tu_khoa=str(r.get("broll_tu_khoa") or "")[:80], sfx=list(r.get("sfx") or []),
                                  bien_the=str(r.get("bien_the") or ""), template_goi_y=str(r.get("template_goi_y") or ""), scene_index=i))
        if not shots:   # khuôn v2 hoặc scene thiếu shots
            est = max(1.5, len(_words(s.voice)) / 3.7)
            role = "cta_ket" if (s.extra or {}).get("_cta") else _guess_role(i, len(scenes), s, sc, prev)
            text = short_text(sc.hook_text if i == 0 and sc.hook_text else s.on_screen, 7)
            shots = [ShotPlan(vai_tro=role, weight=min(est, 3.0), chu=text, tu_khoa=_guess_keyword(text), scene_index=i)]
            if est > 3.4 and role not in ("cta_ket",):
                r2 = "highlight_tu_khoa" if role != "highlight_tu_khoa" else "broll_chu_lon"
                second = short_text(s.voice.split(".")[-2] if s.voice.count(".") > 1 else s.voice, 7)
                shots.append(ShotPlan(vai_tro=r2, weight=est - min(est, 3.0), chu=second, tu_khoa=_guess_keyword(second), scene_index=i))
        for sp in shots:
            if not sp.vai_tro:
                sp.vai_tro = _guess_role(i, len(scenes), s, sc, prev)
            if not sp.tham_so:
                sp.tham_so = _derive_params(sp.vai_tro, s, sc)
            if sp.vai_tro == prev:      # luật cứng: không 2 shot liền kề cùng vai trò
                sp.vai_tro = "highlight_tu_khoa" if prev != "highlight_tu_khoa" else "broll_chu_lon"
                sp.tham_so = sp.tham_so or _derive_params(sp.vai_tro, s, sc)
            if sp.vai_tro == "ban_do_vn":
                sp.tham_so["nhan_bat_buoc"] = list(NHAN_BAN_DO)
            if not sp.chuyen_canh:
                sp.chuyen_canh = trans_cycle[len(out) % len(trans_cycle)] if out else "cat"
            prev = sp.vai_tro
            out.append(sp)
    return out


def caption_text(s: Scene) -> str:
    return str((s.extra or {}).get("phu_de") or s.voice)


def all_keywords(shots: list[ShotPlan]) -> list[str]:
    ks = []
    for sp in shots:
        for w in _words(sp.tu_khoa):
            w = re.sub(r"[.,!?:;]", "", w).lower()
            if len(w) >= 2 and w not in ks:
                ks.append(w)
    return ks[:30]


def check_rules(sc: Script, shots: list[ShotPlan]) -> list[str]:
    """Kiểm luật đạo diễn sau khi chuẩn hoá (cảnh báo, không chặn)."""
    warn = []
    roles = [s.vai_tro for s in shots]
    if any(a == b for a, b in zip(roles, roles[1:])):
        warn.append("Có 2 shot liền kề trùng vai trò")
    if len(set(roles)) < 5 and len(shots) >= 5:
        warn.append(f"Chỉ {len(set(roles))} vai trò (< 5)")
    for s in shots:
        if len(_words(s.chu)) > 8:
            warn.append(f"Chữ quá 7 từ: {s.chu}")
    if sc.has_map and "ban_do_vn" not in roles:
        warn.append("has_map=true nhưng không có cảnh ban_do_vn")
    return warn
