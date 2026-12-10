"""Tạo bản đồ Việt Nam đã duyệt: assets/ban-do-vn-da-duyet.svg
- Đường bờ/biên giới: Natural Earth 1:50m (public domain), CHỈ vẽ lãnh thổ Việt Nam (không vẽ nước khác, không vẽ đường yêu sách nào).
- Thêm 2 quần đảo của Việt Nam (chấm đảo) và 2 nhãn BẮT BUỘC: "QĐ. Hoàng Sa (Việt Nam)", "QĐ. Trường Sa (Việt Nam)".
- Phép chiếu trùng với remotion/src/Scenes.tsx (MAP): lon 101–118.5, lat 7–24 → 760×960.
Chạy: python tools/tao_ban_do_vn.py  (cần mạng 1 lần). Anh Bắc xem lại file SVG trước khi dùng thật."""
import json, sys, urllib.request
from pathlib import Path
URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
LON0, LON1, LAT0, LAT1, W, H = 101.0, 118.5, 7.0, 24.0, 760, 960
NHAN = ["QĐ. Hoàng Sa (Việt Nam)", "QĐ. Trường Sa (Việt Nam)"]
# vị trí tượng trưng các đảo (độ) – chỉ để đánh dấu vị trí quần đảo
HOANG_SA = [(111.6, 16.5), (112.3, 16.8), (111.9, 16.2), (112.6, 16.1), (111.2, 15.8), (112.0, 16.9)]
TRUONG_SA = [(114.3, 11.4), (114.1, 10.4), (114.9, 10.2), (113.8, 9.7), (115.5, 9.4), (112.9, 8.6), (114.4, 8.9), (116.0, 10.8)]

def P(lon, lat):
    return (lon - LON0) / (LON1 - LON0) * W, (LAT1 - lat) / (LAT1 - LAT0) * H

def main(out="assets/ban-do-vn-da-duyet.svg", fill="#1E3A5F", stroke="#00D9F5"):
    gj = json.load(urllib.request.urlopen(URL, timeout=60))
    vn = next(f for f in gj["features"] if f["properties"].get("ADM0_A3") == "VNM")
    g = vn["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    d = []
    for poly in polys:
        for ring in poly[:1]:
            pts = [P(x, y) for x, y in ring]
            d.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z")
    dots = "".join(f'<circle cx="{P(x,y)[0]:.1f}" cy="{P(x,y)[1]:.1f}" r="6" fill="{fill}" stroke="{stroke}" stroke-width="2"/>' for x, y in HOANG_SA + TRUONG_SA)
    hx, hy = P(112.0, 16.5); tx, ty = P(114.3, 10.0)
    lab = lambda x, y, t: (f'<text x="{x:.1f}" y="{y + 44:.1f}" text-anchor="middle" font-family="Be Vietnam Pro, sans-serif" font-weight="700" '
                           f'font-size="30" fill="#F8FAFC" stroke="#0B1220" stroke-width="6" paint-order="stroke">{t}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
           f'<path d="{" ".join(d)}" fill="{fill}" stroke="{stroke}" stroke-width="3" stroke-linejoin="round"/>{dots}'
           f'{lab(hx - 40, hy, NHAN[0])}{lab(tx - 60, ty, NHAN[1])}</svg>')
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(svg, encoding="utf-8")
    assert all(n in svg for n in NHAN)
    print("Đã ghi", out)

if __name__ == "__main__":
    main(*sys.argv[1:])
