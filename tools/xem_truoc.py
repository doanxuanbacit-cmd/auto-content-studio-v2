"""Trang xem trước để anh Bắc duyệt mẫu: dựng 20 vai trò (mẫu gốc Remotion) cho 2 kênh, chụp ảnh từng cảnh,
ghép trang HTML kèm bảng Sổ cảnh (nguồn, giấy phép, trạng thái). Duyệt = sửa cột trang_thai trong so-canh/so-canh.csv thành 'duyet'.
python tools/xem_truoc.py <thư mục ra>"""
import html, json, shutil, subprocess, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from studio import so_canh, assets
from studio.storyboard import DEFAULT_PALETTE, ROLES, CN_ONLY, NHAN_BAN_DO

ROOT = Path(__file__).resolve().parents[1]
DEMO = {
    "hook_kinetic": ("Ba dòng chặn AI nói dài", "nói dài", {"kieu": "dap"}),
    "teaser_cai_moc": ("Cuối video: 1 việc cần tắt", "1 việc", {}),
    "headline_tin": ("Tính năng mới vừa ra mắt", "mới", {"nguon": "blog chính thức", "ngay": "10/12"}),
    "the_so_lieu": ("Đánh giá trung bình", "4,8", {"so": "4,8", "don_vi": "/5", "nhan": "Đánh giá trung bình", "tai_ngay": "10/12"}),
    "bieu_do": ("So sánh thời gian dựng", "thời gian", {"du_lieu": [{"nhan": "Làm tay", "gia_tri": 180}, {"nhan": "Bán tự động", "gia_tri": 60}, {"nhan": "Tự động", "gia_tri": 15}], "nguon": "ví dụ minh hoạ"}),
    "so_sanh_chia_doi": ("Cũ và mới", "mới", {"trai": {"tieu_de": "Cách cũ", "y": "Nền một màu + chữ"}, "phai": {"tieu_de": "Cách mới", "y": "20 vai trò cảnh"}}),
    "quy_trinh_buoc": ("3 bước", "bước", {"buoc": ["Mở cài đặt", "Dán 3 dòng", "Lưu lại"]}),
    "checklist_pop": ("Hợp với ai", "Hợp", {"muc": [{"chu": "Phòng trọ nhỏ", "dau": "dung"}, {"chu": "Bàn làm việc", "dau": "dung"}, {"chu": "Nhà rất rộng", "dau": "sai"}]}),
    "man_hinh_thao_tac": ("Bấm vào Tuỳ chỉnh", "Tuỳ chỉnh", {"khung": "dien_thoai", "zoom_vao": {"x": 0.5, "y": 0.4, "ty_le": 1.5}}),
    "code_lenh": ("Dòng lệnh mẫu", "lệnh", {"noi_dung": "Trả lời tối đa 5 câu.\nKhông mở bài.\nHỏi lại nếu đề thiếu.", "go_tung_chu": False}),
    "so_do_khoi": ("RAG hoạt động thế nào", "RAG", {"nut": ["Tìm trang", "Đọc đoạn", "Trả lời có trích"], "nut_sang": 1}),
    "an_du_doi_thuong": ("RAG = thi đề mở", "đề mở", {"icon_trai": "RAG", "icon_phai": "Thi đề mở", "dau": "="}),
    "highlight_tu_khoa": ("Sách sai thì trả lời sai", "trả lời sai", {"kieu": "to_nen"}),
    "canh_bao": ("Tắt quyền ngân hàng", "ngân hàng", {"muc_do": "manh"}),
    "dung_sai": ("", "", {"sai": "Dán vào từng cuộc chat", "dung": "Dán một lần trong cài đặt"}),
    "broll_chu_lon": ("Mỗi sáng 10 video tự ra", "10 video", {}),
    "san_pham_hero": ("Có đáng mua không?", "đáng", {"ten": "Ảnh sản phẩm từ dữ liệu affiliate", "gia": "199.000đ", "tai_ngay": "10/12"}),
    "thong_so_san_pham": ("Kênh chưa dùng thử", "chưa dùng thử", {"dong": [{"nhan": "Đánh giá", "gia_tri": "4,8/5"}, {"nhan": "Đã bán", "gia_tri": "1.200"}, {"nhan": "Pin", "gia_tri": "theo người bán"}], "tai_ngay": "10/12"}),
    "ban_do_vn": ("Làm từ Hà Nội", "Hà Nội", {"diem": [{"ten": "Hà Nội", "lat": 21.03, "lon": 105.85}, {"ten": "TP.HCM", "lat": 10.78, "lon": 106.7}], "nhan_bat_buoc": NHAN_BAN_DO}),
    "cta_ket": ("Lưu lại để dùng", "Lưu", {"hanh_dong": "Lưu video này"}),
}


def build(kenh, out_dir):
    pub = out_dir / f"_pub_{kenh}"
    shutil.rmtree(pub, ignore_errors=True)
    (pub / "a").mkdir(parents=True)
    shutil.copytree(ROOT / "remotion" / "public" / "fonts", pub / "fonts")
    if kenh == "bma" and assets.founder_png():
        shutil.copy(assets.founder_png(), pub / "a" / "khung-ten.png")
    shutil.copy(assets.MAP_SVG, pub / "a" / "ban-do-vn.svg")
    roles = [r for r in ROLES if kenh == "cn" or r not in CN_ONLY]
    shots = []
    for i, r in enumerate(roles):
        chu, kw, ts = DEMO[r]
        shots.append({"vai_tro": r, "from": i * 60, "dur": 60, "chu": chu, "tu_khoa": kw, "tham_so": ts, "chuyen_canh": "cat"})
    props = {"kenh": kenh, "fps": 30, "width": 1080, "height": 1920, "total_frames": len(roles) * 60, "bang_mau": DEFAULT_PALETTE[kenh],
             "lop_phu": {"phu_de_karaoke": False, "khung_founder": kenh == "bma", "thanh_tien_trinh": True, "nhan_tiep_thi": kenh == "cn"},
             "founder_src": "a/khung-ten.png" if kenh == "bma" else None, "map_src": "a/ban-do-vn.svg", "audio_src": None,
             "shots": shots, "words": []}
    (pub / "props.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    vid = out_dir / f"tat-ca-vai-tro_{kenh}.mp4"
    subprocess.run(["npx", "remotion", "render", "src/index.ts", "Video", str(vid.resolve()), f"--props={(pub / 'props.json').resolve()}",
                    f"--public-dir={pub.resolve()}", "--log=error", "--gl=swangle", "--crf=24"], cwd=ROOT / "remotion", check=True)
    imgs = {}
    for i, r in enumerate(roles):
        png = out_dir / "anh" / f"{kenh}_{r}.jpg"
        png.parent.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{i * 2 + 1.6:.2f}", "-i", str(vid), "-frames:v", "1", "-vf", "scale=360:-1", str(png)], check=True)
        imgs[r] = png.name
    shutil.rmtree(pub, ignore_errors=True)
    return imgs


def main(out="xem-truoc"):
    out_dir = Path(out); out_dir.mkdir(parents=True, exist_ok=True)
    imgs = {k: build(k, out_dir) for k in ("bma", "cn")}
    rows = so_canh.load()
    by_role = defaultdict(list)
    for r in rows:
        if r["loai"] == "template":
            by_role[r.get("vai_tro") or "(chưa gán vai trò)"].append(r)
    e = html.escape
    parts = ["<!doctype html><meta charset='utf-8'><title>Xem trước mẫu cảnh – Xưởng video</title><style>body{font-family:system-ui;margin:24px;background:#0B1220;color:#F8FAFC}"
             "img{width:180px;border-radius:8px;margin-right:8px}table{border-collapse:collapse;font-size:13px;margin:8px 0 28px}td,th{border:1px solid #334;padding:3px 6px}"
             "h2{color:#00D9F5}.ok{color:#2BD9A8}.wait{color:#FFC53D}.bad{color:#FF5A36}</style>",
             "<h1>Xem trước mẫu cảnh (20 vai trò) – duyệt bằng cột trang_thai trong so-canh/so-canh.csv</h1>",
             f"<p>Sổ cảnh: {len(rows)} dòng. Video gộp: tat-ca-vai-tro_bma.mp4, tat-ca-vai-tro_cn.mp4.</p>"]
    for r in ROLES + ["(chưa gán vai trò)"]:
        parts.append(f"<h2>{e(r)}</h2>")
        for k in ("bma", "cn"):
            if r in imgs[k]:
                parts.append(f"<img src='anh/{imgs[k][r]}' title='{k}'>")
        lst = by_role.get(r, [])
        parts.append(f"<table><tr><th>mã</th><th>engine</th><th>nguồn</th><th>giấy phép</th><th>9:16</th><th>trạng thái</th><th>ghi chú</th></tr>")
        for x in lst[:60]:
            cls = "ok" if x["trang_thai"] == "duyet" else "bad" if x["trang_thai"] == "loai" else "wait"
            link = f"<a href='{e(x['url_nguon'])}' style='color:#9cf'>{e(x['nguon'])}</a>" if x.get("url_nguon", "").startswith("http") else e(x["nguon"])
            parts.append(f"<tr><td>{e(x['ma'])}</td><td>{e(x['engine'])}</td><td>{link}</td><td>{e(x['giay_phep'])}</td><td>{e(x['ho_tro_916'])}</td>"
                         f"<td class='{cls}'>{e(x['trang_thai'])}</td><td>{e(x.get('ly_do_loai') or x.get('tham_so', ''))[:90]}</td></tr>")
        if len(lst) > 60:
            parts.append(f"<tr><td colspan=7>… còn {len(lst) - 60} mẫu nữa trong so-canh.csv</td></tr>")
        parts.append("</table>")
    (out_dir / "index.html").write_text("".join(parts), encoding="utf-8")
    print("Đã tạo", out_dir / "index.html")


if __name__ == "__main__":
    main(*sys.argv[1:])
