"""Nhập / làm mới Sổ cảnh (so-canh/so-canh.csv). Không ghi đè cột trang_thai, diem_giu_chan của dòng đã có.
Nguồn:
  1. Mẫu gốc tự viết: RM-GOC-<vai_tro> (Remotion, remotion/src/Scenes.tsx), HF-GOC-<vai_tro> (HyperFrames, engines.hyperframes_html)
  2. Danh mục HyperFrames (Apache 2.0): npx hyperframes catalog --json
  3. LumReels (MIT): templates/catalog.json của github.com/lumtekvn/lumreels
  4. Mẫu chính thức Remotion: remotion.dev/templates (khung dự án – chỉ tham khảo)
  5. Thư viện bên thứ ba: chỉ nhận khi có file LICENSE mở (reactvideoeditor/remotion-templates hiện KHÔNG có LICENSE → loại)
  6. Nhạc nền CC0 tự tạo (NHAC-TT-*) + SFX tự tạo (SFX-TT-*)
Chạy: python tools/so_canh_nhap.py   (cần node/npx, git, mạng)"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from studio import so_canh
from studio.storyboard import ROLES, CN_ONLY

# đoán vai trò từ tag/tên (để bộ chọn lọc; người duyệt sửa lại khi chuẩn hoá)
ROLE_HINTS = [
    ("hook_kinetic", r"kinetic|title|slam|headline-hook|typograph|hook"), ("teaser_cai_moc", r"teaser|countdown|coming|next"),
    ("headline_tin", r"news|headline|tweet|article|press|quote-card"), ("the_so_lieu", r"stat|counter|number|metric|kpi"),
    ("bieu_do", r"chart|graph|bar|pie|data"), ("so_sanh_chia_doi", r"compare|versus|before-after|split|vs"),
    ("quy_trinh_buoc", r"step|process|timeline|flow"), ("checklist_pop", r"list|checklist|bullet|rank"),
    ("man_hinh_thao_tac", r"cursor|browser|ui|app|screen|phone|mock"), ("code_lenh", r"code|terminal|prompt|typing|chat"),
    ("so_do_khoi", r"diagram|network|node|architecture"), ("an_du_doi_thuong", r"icon|metaphor|emoji"),
    ("highlight_tu_khoa", r"highlight|underline|marker|caption"), ("canh_bao", r"alert|warning|glitch|error"),
    ("dung_sai", r"wrong|right|myth|fact"), ("broll_chu_lon", r"broll|footage|video-bg|ken-burns|photo"),
    ("san_pham_hero", r"product|shop|ecommerce|sale|price"), ("thong_so_san_pham", r"spec|table|feature"),
    ("ban_do_vn", r"map|geo|location"), ("cta_ket", r"cta|outro|end|subscribe|follow|button"),
]

def guess_role(text):
    t = text.lower()
    for role, pat in ROLE_HINTS:
        if re.search(pat, t):
            return role
    return ""

def row(**k):
    base = {c: "" for c in so_canh.COLS}
    base.update({k2: str(v) for k2, v in k.items()})
    return base

def goc_rows():
    out = []
    for r in ROLES:
        kenh = "cn" if r in CN_ONLY else "ca_hai"
        out.append(row(ma=f"RM-GOC-{r}", loai="template", vai_tro=r, engine="remotion", nguon="tu-viet (remotion/src/Scenes.tsx)",
                       giay_phep="noi-bo", ho_tro_916="co", ho_tro_tieng_viet="co", thoi_luong_min=1.5, thoi_luong_max=4, kenh=kenh,
                       trang_thai="cho_duyet"))
        out.append(row(ma=f"HF-GOC-{r}", loai="template", vai_tro=r, engine="hyperframes", nguon="tu-viet (engines.hyperframes_html)",
                       giay_phep="noi-bo", ho_tro_916="co", ho_tro_tieng_viet="co", thoi_luong_min=1.5, thoi_luong_max=4, kenh=kenh,
                       trang_thai="cho_duyet"))
    for m in ("nhe", "vui", "cang"):
        out.append(row(ma=f"NHAC-TT-{m}", loai="nhac", nguon="tự tạo bằng ffmpeg (assets.generate_music) – phát hành CC0",
                       giay_phep="tu-tao-CC0", url_nguon=f"tu-tao:{m}", tham_so=f"cam_xuc={m}", kenh="ca_hai", trang_thai="duyet"))
    for k in ("whoosh", "pop", "click", "tick", "riser_impact"):
        out.append(row(ma=f"SFX-TT-{k}", loai="sfx", nguon="tự tạo (audio_mix.make_sfx) – CC0", giay_phep="tu-tao-CC0",
                       url_nguon=f"tu-tao:{k}", tham_so=f"loai={k}", kenh="ca_hai", trang_thai="duyet"))
    return out

def hyperframes_rows():
    try:
        cat = json.loads(subprocess.run(["npx", "-y", "hyperframes@latest", "catalog", "--json"], capture_output=True, text=True, timeout=300).stdout)
    except Exception as e:
        print("Không đọc được catalog HyperFrames:", type(e).__name__); return []
    out = []
    for it in cat:
        dims = it.get("dimensions") or {}
        tags = " ".join(it.get("tags") or [])
        vertical = "co" if dims.get("height", 0) > dims.get("width", 1) else "can_chuan_hoa"
        out.append(row(ma=f"HF-{it['name']}", loai="template", vai_tro=guess_role(f"{it['name']} {tags}"), engine="hyperframes",
                       nguon=f"hyperframes catalog ({it.get('type', '')})", giay_phep="Apache-2.0",
                       url_nguon=f"https://hyperframes.heygen.com/catalog#{it['name']}", ho_tro_916=vertical, ho_tro_tieng_viet="chua_kiem",
                       tham_so=tags[:200], kenh="ca_hai", trang_thai="moi"))
    return out

def lumreels_rows():
    out = []
    with tempfile.TemporaryDirectory() as td:
        if subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/lumtekvn/lumreels", td + "/lr"]).returncode:
            return out
        lic = Path(td, "lr", "LICENSE").read_text(errors="ignore")[:40]
        if "MIT" not in lic:
            print("LumReels: không thấy giấy phép MIT – bỏ"); return out
        cat = json.loads(Path(td, "lr", "templates", "catalog.json").read_text())
        items = cat if isinstance(cat, list) else (cat.get("templates") or list(cat.values()))
        for it in items:
            if not isinstance(it, dict):
                continue
            tid = str(it.get("id") or it.get("code") or it.get("slug") or "")
            name = str(it.get("name") or it.get("title") or tid)
            desc = " ".join(str(it.get(k, "")) for k in ("name", "title", "category", "tags", "description", "style", "blurb", "genre", "technique"))
            out.append(row(ma=f"LR-{tid}", loai="template", vai_tro=guess_role(desc), engine="hyperframes", nguon=f"LumReels: {name}"[:120],
                           giay_phep="MIT", url_nguon="https://github.com/lumtekvn/lumreels", ho_tro_916="co", ho_tro_tieng_viet="co",
                           tham_so="mau-phong-cach -> can chuyen thanh tham so co dinh", kenh="ca_hai", trang_thai="moi"))
    return out

def remotion_official_rows():
    html = subprocess.run(["curl", "-s", "-m", "30", "https://www.remotion.dev/templates"], capture_output=True, text=True).stdout
    names = sorted(set(re.findall(r'href="/templates/([a-z0-9-]+)"', html)))
    return [row(ma=f"RO-{n}", loai="template", engine="remotion", nguon="remotion.dev/templates (khung dự án)", giay_phep="Remotion-License",
                url_nguon=f"https://www.remotion.dev/templates/{n}", kenh="ca_hai", trang_thai="tham_khao",
                ly_do_loai="Khung dự án, không phải cảnh; một số mẫu có thể bán riêng – kiểm giá trước khi dùng") for n in names]

def third_party_rows():
    out = []
    with tempfile.TemporaryDirectory() as td:
        if subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/reactvideoeditor/remotion-templates", td + "/r"]).returncode == 0:
            has = any(Path(td, "r").glob("LICENSE*"))
            out.append(row(ma="TP-reactvideoeditor", loai="template", engine="remotion", nguon="github.com/reactvideoeditor/remotion-templates",
                           giay_phep="MIT" if has else "khong-ro", url_nguon="https://github.com/reactvideoeditor/remotion-templates", kenh="ca_hai",
                           trang_thai="moi" if has else "loai", ly_do_loai="" if has else "Repo không có file LICENSE (kiểm 10/12/2026)"))
    out.append(row(ma="TP-ali-abassi", loai="template", engine="remotion", nguon="github.com/ali-abassi/remotion-templates", giay_phep="khong-ro",
                   kenh="ca_hai", trang_thai="loai", ly_do_loai="Không có LICENSE – chỉ tham khảo ý tưởng"))
    return out

def main():
    old = {r["ma"]: r for r in so_canh.load()}
    new = goc_rows() + hyperframes_rows() + lumreels_rows() + remotion_official_rows() + third_party_rows()
    for r in new:
        if r["ma"] in old:
            for k in ("trang_thai", "diem_giu_chan", "lan_dung_gan_nhat", "vai_tro", "ly_do_loai"):
                if old[r["ma"]].get(k):
                    r[k] = old[r["ma"]][k]
    seen = {r["ma"] for r in new}
    rows = new + [r for m, r in old.items() if m not in seen]
    so_canh.save(rows)
    from collections import Counter
    print("Sổ cảnh:", len(rows), "dòng", dict(Counter(r["trang_thai"] for r in rows)), dict(Counter(r["nguon"].split(" ")[0] for r in rows)))

if __name__ == "__main__":
    main()
