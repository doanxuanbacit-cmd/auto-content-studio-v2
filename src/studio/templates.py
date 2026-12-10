"""6 template dựng bằng Pillow (khung 1080x1920). Vùng an toàn: tránh ~15% trên của UI nền tảng
cho nội dung chính, phụ đề nằm trên 20% dưới, chừa lề phải cho nút bấm.
BMA: khung tên Doãn Xuân Bắc ở trên. CN: nhãn "TIẾP THỊ LIÊN KẾT" cố định suốt video, không có dấu hiệu BMA."""
from __future__ import annotations
import textwrap
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SAFE_L, SAFE_R = 70, 1080 - 150      # chừa cạnh phải cho nút like/share
SUB_TOP, SUB_BOTTOM = 1180, 1500     # phụ đề: trên vùng 20% đáy (1536)


@lru_cache(maxsize=16)
def font(path: str, size: int):
    return ImageFont.truetype(path, size)


class Fonts:
    def __init__(self, regular: str, bold: str):
        self.r, self.b = regular, bold

    def reg(self, size): return font(self.r, size)
    def bold(self, size): return font(self.b, size)


def pick_fonts(cfg) -> Fonts:
    rc = cfg.settings["render"]
    reg = cfg.resolve(rc["font_regular"]); bold = cfg.resolve(rc["font_bold"])
    if reg.exists() and bold.exists():
        return Fonts(str(reg), str(bold))
    return Fonts(rc["font_fallback"], rc["font_fallback_bold"])


def hex2rgb(h: str):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def wrap(draw, text: str, fnt, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def block(draw, text, fnt, box, fill, align="center", spacing=14, max_lines=8):
    x0, y0, x1, y1 = box
    lines = wrap(draw, text, fnt, x1 - x0)[:max_lines]
    lh = fnt.size + spacing
    y = y0 + max(0, ((y1 - y0) - lh * len(lines)) // 2)
    for ln in lines:
        tw = draw.textlength(ln, font=fnt)
        x = x0 + ((x1 - x0 - tw) // 2 if align == "center" else 0)
        draw.text((x, y), ln, font=fnt, fill=fill, stroke_width=2, stroke_fill=(0, 0, 0))
        y += lh


def subtitle(draw, f: Fonts, text: str):
    fnt = f.bold(50)
    lines = wrap(draw, text, fnt, SAFE_R - SAFE_L)[-4:]
    lh = 64
    y = SUB_BOTTOM - lh * len(lines)
    draw.rounded_rectangle((SAFE_L - 20, y - 20, SAFE_R + 20, SUB_BOTTOM + 10), 24, fill=(0, 0, 0, 170))
    for ln in lines:
        tw = draw.textlength(ln, font=fnt)
        draw.text((SAFE_L + (SAFE_R - SAFE_L - tw) / 2, y), ln, font=fnt, fill=(255, 235, 59))
        y += lh


def bma_header(draw, f: Fonts, brand: dict, accent):
    draw.rounded_rectangle((SAFE_L - 20, 140, SAFE_R + 20, 270), 28, fill=accent + (235,))
    block(draw, brand["name_bar"], f.bold(40), (SAFE_L, 150, SAFE_R, 260), (255, 255, 255))
    draw.text((SAFE_L, 290), brand["logo_text"], font=f.bold(34), fill=(255, 255, 255, 200))


def cn_header(draw, f: Fonts, brand: dict, accent):
    draw.rounded_rectangle((SAFE_L - 20, 140, 640, 230), 24, fill=(255, 255, 255, 240))
    draw.text((SAFE_L + 10, 158), brand["label"], font=f.bold(44), fill=accent)
    draw.text((SAFE_L, 250), brand["logo_text"], font=f.bold(38), fill=(255, 255, 255))


def render_frame(template: str, scene_idx: int, n_scenes: int, scene, script, brand: dict, f: Fonts, out: Path):
    acc_list = brand["accent"]
    accent = hex2rgb(acc_list[sum(map(ord, script.pillar)) % len(acc_list)])
    bg = Image.new("RGBA", (W, H), (15, 18, 28, 255))
    d = ImageDraw.Draw(bg, "RGBA")
    # nền chuyển màu nhẹ
    for y in range(0, H, 8):
        a = int(60 * y / H)
        d.rectangle((0, y, W, y + 8), fill=accent + (a,))
    is_bma = template.startswith("BMA")
    (bma_header if is_bma else cn_header)(d, f, brand, accent)
    big = scene.on_screen or script.hook_text
    if template == "BMA-T1":       # toàn khung: chữ lớn giữa
        block(d, big, f.bold(84), (SAFE_L, 420, SAFE_R, 1120), (255, 255, 255))
    elif template == "BMA-T2":     # chia đôi: trên chữ lớn, dưới "màn hình" thao tác
        block(d, big, f.bold(72), (SAFE_L, 380, SAFE_R, 700), (255, 255, 255))
        d.rounded_rectangle((SAFE_L - 10, 730, SAFE_R + 10, 1130), 20, fill=(30, 41, 59, 255), outline=accent, width=4)
        d.text((SAFE_L + 20, 750), "● ● ●", font=f.reg(30), fill=(148, 163, 184))
        block(d, scene.voice, f.reg(40), (SAFE_L + 30, 800, SAFE_R - 30, 1110), (226, 232, 240), align="left", max_lines=6)
    elif template == "BMA-T3":     # thẻ đánh số nối tiếp
        d.ellipse((SAFE_L, 420, SAFE_L + 150, 570), fill=accent + (255,))
        block(d, str(scene_idx + 1), f.bold(90), (SAFE_L, 420, SAFE_L + 150, 570), (255, 255, 255))
        block(d, big, f.bold(76), (SAFE_L, 620, SAFE_R, 1120), (255, 255, 255))
    elif template == "CN-T1":      # thẻ sản phẩm + ô ưu/nhược
        p = script.products[0] if script.products else None
        d.rounded_rectangle((SAFE_L - 10, 380, SAFE_R + 10, 760), 28, fill=(255, 255, 255, 245))
        title = p.name if p else script.topic
        block(d, title, f.bold(50), (SAFE_L + 20, 400, SAFE_R - 20, 600), (17, 24, 39), max_lines=3)
        if p:
            info = f"{p.rating}★ · {p.sales:,} đã bán · ~{int(p.price):,}đ".replace(",", ".")
            block(d, info, f.reg(40), (SAFE_L + 20, 610, SAFE_R - 20, 690), accent)
            block(d, f"Số liệu ngày {p.checked_at}", f.reg(30), (SAFE_L + 20, 690, SAFE_R - 20, 745), (100, 116, 139))
        block(d, big, f.bold(66), (SAFE_L, 800, SAFE_R, 1120), (255, 255, 255))
    elif template == "CN-T2":      # so sánh 3 cột
        cols = script.products[:3] or []
        cw = (SAFE_R - SAFE_L) // 3
        for i in range(3):
            x0 = SAFE_L + i * cw
            on = i == min(scene_idx, 2)
            d.rounded_rectangle((x0 + 8, 400, x0 + cw - 8, 820), 22, fill=(255, 255, 255, 245 if on else 120))
            p = cols[i] if i < len(cols) else None
            block(d, f"#{i + 1}", f.bold(56), (x0, 410, x0 + cw, 490), accent)
            if p:
                block(d, p.name, f.reg(30), (x0 + 16, 500, x0 + cw - 16, 720), (17, 24, 39), max_lines=5)
                block(d, f"{p.rating}★", f.bold(36), (x0, 730, x0 + cw, 800), (17, 24, 39))
        block(d, big, f.bold(64), (SAFE_L, 860, SAFE_R, 1130), (255, 255, 255))
    elif template == "CN-T3":      # đếm ngược 3-2-1
        num = max(1, 3 - scene_idx) if scene_idx < 3 else "✓"
        block(d, str(num), f.bold(300), (SAFE_L, 360, SAFE_R, 760), accent)
        block(d, big, f.bold(70), (SAFE_L, 780, SAFE_R, 1130), (255, 255, 255))
    else:
        raise ValueError(f"Template lạ: {template}")
    subtitle(d, f, scene.voice)
    # thanh tiến độ
    d.rectangle((0, H - 12, int(W * (scene_idx + 1) / n_scenes), H), fill=accent + (255,))
    bg.convert("RGB").save(out, "PNG", optimize=False)
