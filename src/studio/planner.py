"""Lập kế hoạch ngày: slot từ lịch v2, gán template xoay vòng, viết kịch bản (Gemini -> dự phòng offline),
chống trùng 30 ngày, kiểm tra pháp lý. Đầu ra: items (10/ngày) + posts (từng kênh, có giờ đăng)."""
from __future__ import annotations
import json
import re
import unicodedata
from datetime import date, datetime, timedelta

from .legal import legal_check
from .llm import LLMUnavailable, extract_json
from .log import get_logger
from .models import NewsItem, Product, Scene, Script

log = get_logger("planner")

PILLAR_DESC = {
    "p1": "Mẹo dùng model AI (ChatGPT, Claude, Gemini...) – câu lệnh, tính năng ít người biết",
    "p2": "Repo/skill/công cụ AI mới – làm gì, cài/dùng thế nào",
    "p34": "AI cho công việc & học tập, hoặc giải thích khái niệm AI (agent, RAG, MCP...) bằng ví dụ đời thường",
    "p0": "Mẹo phổ thông (kho dự phòng)",
    "p5": "Agent AI cho doanh nghiệp nhỏ – case 'nhân viên AI', hậu trường hệ thống tự chạy",
}


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60]


def assign_templates(codes: list[str], group: str, day: str) -> dict[str, str]:
    """Xoay vòng T1..T3, mỗi template tối đa 2 lần/ngày/nhóm, lệch theo ngày để hôm sau khác hôm trước."""
    prefix = "BMA" if group == "bma" else "CN"
    off = date.fromisoformat(day).toordinal() % 3
    return {c: f"{prefix}-T{(i + off) % 3 + 1}" for i, c in enumerate(codes)}


def slot_pillar(slot: dict, day: str) -> str:
    """v3: trụ cột theo thứ trong tuần (pillar_days = {p5 = [0, 2, 4]}), còn lại dùng pillar mặc định."""
    wd = date.fromisoformat(day).weekday()
    for pil, days in (slot.get("pillar_days") or {}).items():
        if wd in days:
            return pil
    return slot["pillar"]


def page_for(slot: dict, day: str, pillar: str = "") -> str:
    """Page đích của slot BMA; "" = không lên Page nào (v3: V3 chỉ lên trang cá nhân, trừ ngày Hậu trường)."""
    if "page" not in slot:
        return (slot.get("page_if_pillar") or {}).get(pillar or slot_pillar(slot, day), "")
    p = slot["page"]
    if p.startswith("alt:"):
        even, odd = p[4:].split("|")
        return even if date.fromisoformat(day).day % 2 == 0 else odd
    return p


# Trường GOI-VIDEO v3 (skill xuong-video-tu-dong) – tuỳ chọn, giữ nguyên để renderer v3 dùng; v2 không có thì bỏ qua.
V3_SCRIPT_KEYS = ("phien_ban", "dang", "giong", "glossary", "bang_mau", "lop_phu", "nhac_cam_xuc", "cai_moc", "cham_diem",
                  "series", "tap")
V3_SCENE_KEYS = ("phu_de", "shots")

V3_RULES = """KHUÔN GOI-VIDEO v3 (thêm vào mỗi kịch bản, ngoài các trường cũ):
- "dang": tin | huong_dan | giai_thich | review (p1→tin, p2→huong_dan, p34→giai_thich, p5→giai_thich/huong_dan, meo→huong_dan, review/top3→review).
- Mỗi scene thêm "phu_de" (chữ hiện: dùng chữ số, viết hoa đúng) – còn "voice" viết số bằng chữ, viết tắt tiếng Anh viết thường,
  tên tiếng Anh giữ chữ gốc, không phiên âm kiểu Việt. "glossary": {"tu_thuong": "IPA"} cho từ dễ đọc lệch.
- Mỗi scene có "shots": [{"vai_tro","thoi_luong"(1.5-3, CTA 2.5-4),"chu"(≤7 từ),"tu_khoa","tham_so":{},"chuyen_canh","broll_tu_khoa"(tiếng Anh, cụ thể)}].
  vai_tro ∈ hook_kinetic, teaser_cai_moc, headline_tin, the_so_lieu, bieu_do, so_sanh_chia_doi, quy_trinh_buoc, checklist_pop,
  man_hinh_thao_tac, code_lenh, so_do_khoi, an_du_doi_thuong, highlight_tu_khoa, canh_bao, dung_sai, broll_chu_lon,
  san_pham_hero (chỉ CN), thong_so_san_pham (chỉ CN), ban_do_vn, cta_ket. chuyen_canh ∈ cat, whip, zoom_xuyen, phong_to_vat, doi_mau_nen, morph.
  Không 2 shot liền kề cùng vai_tro; ≥ 5 vai_tro/video. Câu cài "lát nữa có…" ở giây 4–7, trả trước CTA → "cai_moc":{"giay","noi_dung","tra_o_shot":"scene.shot"}.
- "bang_mau":{"chu_de","nen","be_mat","chu","chu_phu","nhan_noi_dung","nhan_kenh"} theo chủ đề, tương phản chữ/nền ≥ 4,5:1. "nhac_cam_xuc": mô tả ngắn.
- Bản đồ Việt Nam: has_map true + shot "ban_do_vn" có tham_so.nhan_bat_buoc ["QĐ. Hoàng Sa (Việt Nam)","QĐ. Trường Sa (Việt Nam)"].
- "cham_diem":{"tong":0-100,"loi_chan":[]} theo thang tự chấm (dưới 75 thì sửa trước khi trả).
- Chiến lược v3: "series" lấy 1 mã trong danh sách series của slot, "tap" là số tập (số nguyên). Mở video bằng KẾT QUẢ trước,
  cách làm sau. Series: bac_thu_roi (Bắc thử rồi), cau_lenh_so (Câu lệnh số…), repo_60_giay (Repo 60 giây),
  giai_thich_kieu_quan_ca_phe (Giải thích kiểu quán cà phê), hau_truong_nhan_vien_ai (Hậu trường nhân viên AI),
  doc_ho_1000_danh_gia (Đọc hộ 1.000 đánh giá), 3_mon_1_lua_chon (3 món 1 lựa chọn), do_nha_dung_that (Đồ nhà dùng thật),
  meo_mua_khong_ho (Mẹo mua không hớ).
"""

# ---------------- Prompt ----------------
BMA_PROMPT = """TASK:BMA
Bạn là biên kịch video ngắn tiếng Việt cho kênh "Bật Mí AI" của Doãn Xuân Bắc (Founder Việt Anh Technology).
Giọng: như Bắc chỉ cho đồng nghiệp ngồi cạnh; câu ngắn; xưng "mình", gọi "bạn". KHÔNG dùng: "trong thời đại 4.0",
"bí quyết vàng", "đột phá", "cách mạng", "hãy cùng khám phá", "nâng tầm", "tốt nhất", "số 1", "cam kết".
Không nhắc: Proton, Xuân Bắc AI, BĐS Hòa Lạc, Phú Hưng, Chọn Ngon, Deal Ngon Mỗi Ngày. Không bịa số liệu; mỗi kịch bản phải có link nguồn
lấy từ BẢN TIN (trừ trụ cột p5). Không hướng dẫn bẻ khóa/xâm nhập. Không chính trị.
Độ dài: 30-45 giây (p1,p2) hoặc 60-90 giây (p34,p5). Cấu trúc: hook 0-3s, lời hứa, làm mẫu (cảnh thao tác, câu lệnh hiện rõ),
kết quả, 1 CTA. hook_text tối đa 7 từ.
Tránh các từ khóa đã làm trong 30 ngày: {recent}
SLOTS_JSON:{slots}
BẢN TIN:
{news}
Nhận diện BMA: "bang_mau.nhan_kenh" = "#00D9F5", nền mặc định "#0B1220", "giong":"thanh_binh", "lop_phu":{{"khung_founder":true}}.
{v3}
Viết đúng 1 kịch bản cho mỗi slot + thêm 3 kịch bản dự bị (code "DU-BI", pillar p1).
Trả JSON: {{"scripts":[{{"code":"BMA-01","pillar":"p1","topic":"","keyword":"(2-4 từ, không dấu)","hook_text":"",
"scenes":[{{"on_screen":"(≤ 12 từ)","voice":"(1-2 câu)"}}],"cta":"","sources":["https://..."],
"caption_profile":"(giọng cá nhân của Bắc, ngôi thứ nhất, KHÁC caption_page)","caption_page":"","caption_tiktok":"","title_shorts":"(≤ 60 ký tự)",
"desc_shorts":"","has_map":false}}]}}
"""

CN_PROMPT = """TASK:CN
Bạn là biên kịch kênh "Deal Ngon Mỗi Ngày" – kênh TIẾP THỊ LIÊN KẾT, thương hiệu tách riêng (KHÔNG nhắc Bật Mí AI,
Doãn Xuân Bắc, Việt Anh Technology, Chọn Ngon). Bắt buộc:
- Lời nói cảnh đầu có cụm "tiếp thị liên kết".
- Số liệu (giá, điểm, lượt bán) đúng như dữ liệu dưới, nói kèm "tại ngày {day}".
- Ưu/nhược lấy theo hướng "theo đánh giá người mua"; nếu tested=false phải có câu "kênh chưa dùng thử".
- Mỗi kịch bản trả "ma_sp": danh sách item_id đúng như dữ liệu (không tự tạo link).
- Không "tốt nhất", "rẻ nhất", "số 1", "cam kết", "chính hãng 100%", không nói công dụng y tế.
- Caption (page, tiktok, desc_shorts) đều có cụm "tiếp thị liên kết".
Loại: meo (mẹo mua sắm Shopee, 30s, có thể không có sản phẩm), review (1 sản phẩm, 30-45s), top3 (3 sản phẩm, 45-60s).
Nhận diện Deal Ngon: "bang_mau.nhan_kenh" = "#EE4D2D" (chỉ màu, không logo Shopee), "giong":"truc_ly", "lop_phu":{{"khung_founder":false,"nhan_tiep_thi":true}}.
{v3}
SLOTS_JSON:{slots}
Trả JSON: {{"scripts":[{{"code":"CN-01","pillar":"meo","topic":"","keyword":"","hook_text":"(≤7 từ)",
"ma_sp":["..."],"scenes":[{{"on_screen":"","voice":""}}],"cta":"","caption_page":"","caption_tiktok":"","title_shorts":"","desc_shorts":"",
"has_map":false}}]}}
"""


def _script_from(d: dict, group: str, template: str, products: list[Product], origin: str) -> Script:
    scenes = [Scene(on_screen=str(x.get("on_screen", ""))[:120], voice=str(x.get("voice", ""))[:400],
                    extra={k: v for k, v in x.items() if k in V3_SCENE_KEYS})
              for x in d.get("scenes", []) if x.get("voice")]
    if len(scenes) < 2:
        raise ValueError("Kịch bản quá ít cảnh")
    return Script(code=d["code"], group=group, pillar=d.get("pillar", ""), topic=d.get("topic", ""),
                  keyword=slugify(d.get("keyword") or d.get("topic", "")), template=template,
                  hook_text=d.get("hook_text", scenes[0].on_screen), scenes=scenes, cta=d.get("cta", ""),
                  sources=[u for u in d.get("sources", []) if str(u).startswith("http")], products=products,
                  caption_profile=d.get("caption_profile", ""), caption_page=d.get("caption_page", ""),
                  caption_tiktok=d.get("caption_tiktok", ""), title_shorts=d.get("title_shorts", "")[:95],
                  desc_shorts=d.get("desc_shorts", ""), has_map=bool(d.get("has_map")), origin=origin,
                  extra={k: d[k] for k in V3_SCRIPT_KEYS if k in d})


# ---------------- Bộ viết dự phòng offline (khi Gemini hết hạn mức) ----------------
def offline_bma(slot: dict, news: NewsItem | None) -> dict:
    if news:
        topic = news.title[:80]
        scenes = [{"on_screen": "Tin AI đáng chú ý hôm nay", "voice": "Có một tin AI đáng chú ý hôm nay, mình tóm tắt nhanh."},
                  {"on_screen": topic[:60], "voice": f"{topic}."},
                  {"on_screen": "Tóm tắt", "voice": (news.summary or "Chi tiết có trong link nguồn.")[:300]},
                  {"on_screen": "Nguồn ở mô tả", "voice": "Link nguồn mình để ở mô tả để bạn đọc kỹ hơn."}]
        return {"code": slot["code"], "pillar": slot["pillar"], "topic": topic, "keyword": topic, "hook_text": "Tin AI đáng chú ý hôm nay",
                "scenes": scenes, "cta": "Theo dõi để xem tin AI mỗi ngày.", "sources": [news.url],
                "caption_profile": f"Tin AI mình thấy đáng chú ý: {topic}", "caption_page": topic, "caption_tiktok": topic,
                "title_shorts": topic[:60], "desc_shorts": f"Nguồn: {news.url}"}
    return {}


def offline_cn(slot: dict, products: list[Product], day: str) -> dict:
    p = products[0] if products else None
    if slot["kind"] == "meo" or not p:
        tips = [("Đọc đánh giá trước khi mua", ["Bấm lọc đánh giá có hình ảnh để xem hàng thật.", "Đọc đánh giá ba sao, thường nói rõ nhược điểm nhất."]),
                ("Chọn shop uy tín thế nào", ["Xem shop có nhãn Mall hoặc Yêu Thích không.", "Xem tỷ lệ phản hồi tin nhắn và chính sách đổi trả."]),
                ("Kiểm tra giá trước khi mua", ["So sánh cùng mẫu ở vài shop.", "Tính cả phí vận chuyển và điều kiện mã giảm giá."]),
                ("Tránh mua nhầm phân loại", ["Kiểm tra kỹ màu, kích cỡ, phiên bản trước khi đặt.", "Chụp màn hình đơn và quay video lúc mở hộp."]),
                ("Dùng mã giảm giá đúng cách", ["Đọc điều kiện đơn tối thiểu và hạn dùng của mã.", "Mã có thể hết lượt, kiểm tra lại trước khi thanh toán."])]
        k = (int(slot["code"][-2:]) + date.fromisoformat(day).toordinal()) % len(tips)
        title, steps = tips[k]
        scenes = [{"on_screen": title, "voice": f"Video có link tiếp thị liên kết. {title}, mình chỉ nhanh hai mẹo."}] + \
                 [{"on_screen": f"Mẹo {i + 1}", "voice": s} for i, s in enumerate(steps)] + \
                 [{"on_screen": "Lưu lại", "voice": "Lưu video này lại, lần sau mua sắm mở ra xem để khỏi mua nhầm nhé."}]
        return {"code": slot["code"], "pillar": "meo", "topic": title, "keyword": f"{title} {day}",
                "hook_text": title, "scenes": scenes, "cta": "Lưu lại khi đi mua sắm.",
                "caption_page": f"{title} (kênh tiếp thị liên kết)", "caption_tiktok": f"{title} – kênh tiếp thị liên kết",
                "title_shorts": title, "desc_shorts": "Kênh tiếp thị liên kết."}
    untested = "" if p.tested else " Kênh chưa dùng thử, tổng hợp từ đánh giá người mua."
    scenes = [{"on_screen": "Có đáng mua không?", "voice": f"Video có link tiếp thị liên kết. {p.name[:60]}, có đáng mua không?"},
              {"on_screen": f"{p.rating}★ · {p.sales:,} đã bán".replace(",", "."),
               "voice": f"Tại ngày {p.checked_at}, sản phẩm được {p.rating} sao, hơn {p.sales} lượt bán, giá tham khảo {int(p.price):,} đồng.".replace(",", ".")},
              {"on_screen": "Ai nên mua", "voice": f"Hợp với bạn cần {p.category or 'món này'} cho công việc hằng ngày.{untested}"}]
    return {"code": slot["code"], "pillar": slot["kind"], "topic": p.name[:80], "keyword": p.item_id, "hook_text": "Có đáng mua không?",
            "scenes": scenes, "cta": "Link ở bình luận ghim, là link tiếp thị liên kết.",
            "caption_page": f"{p.name[:80]} – có đáng mua? (tiếp thị liên kết)", "caption_tiktok": "Có đáng mua không? (link tiếp thị liên kết)",
            "title_shorts": p.name[:55], "desc_shorts": f"Link tiếp thị liên kết: {p.link}"}


# ---------------- Lập kế hoạch ----------------
def _recent_keywords(store, day: str, days: int) -> set[str]:
    since = (date.fromisoformat(day) - timedelta(days=days)).isoformat()
    return {r.get("keyword", "") for r in store.recent_published(since)}


def _used_product_ids(store, day: str, days: int) -> set[str]:
    since = (date.fromisoformat(day) - timedelta(days=days)).isoformat()
    ids = set()
    for r in store.recent_published(since):
        ids.update(r.get("product_ids", []))
    return ids


def _cn_slots(schedule: list[dict], products: list[Product]) -> list[tuple[dict, list[Product]]]:
    pool = list(products)
    out = []
    for s in schedule:
        need = {"meo": 0, "review": 1, "top3": 3}[s["kind"]]
        take, pool = pool[:need], pool[need:]
        kind = s["kind"] if len(take) == need else "meo"   # thiếu sản phẩm -> chuyển sang video mẹo
        out.append(({**s, "kind": kind}, take if kind != "meo" else []))
    return out


def attach_cn_links(s: Script) -> None:
    if s.products:
        lines = [f"• {p.name[:60]}: {p.link}" for p in s.products]
        s.comment_link = "Link tiếp thị liên kết (kênh nhận hoa hồng, giá bạn trả không đổi):\n" + "\n".join(lines)
        if "tiếp thị liên kết" not in s.desc_shorts.lower():
            s.desc_shorts = "Link tiếp thị liên kết:\n" + "\n".join(lines) + "\n\n" + s.desc_shorts
        else:
            s.desc_shorts += "\n" + "\n".join(lines)


def _norm(t: str) -> str:
    return re.sub(r"\W+", " ", (t or "").lower()).strip()


def distinct_fb_captions(s: Script) -> None:
    """v3.1: cùng video lên cả trang cá nhân và Page -> 2 caption phải khác nhau (tránh Facebook coi là trùng)."""
    if s.group != "bma":
        return
    if not s.caption_page:
        s.caption_page = s.hook_text or s.topic
    if not s.caption_profile or _norm(s.caption_profile) == _norm(s.caption_page):
        s.caption_profile = f"Mình vừa thử: {s.topic or s.hook_text}. Ghi lại để anh em dùng được ngay."
    if _norm(s.caption_profile) == _norm(s.caption_page):
        s.caption_profile += " Ai cần mình gửi thêm cách làm chi tiết."


def finalize_captions(s: Script, cfg) -> None:
    b = cfg.settings["brand"][s.group]
    distinct_fb_captions(s)
    for attr in ("caption_profile", "caption_page", "caption_tiktok", "desc_shorts"):
        v = getattr(s, attr)
        if s.group == "cn" and attr == "caption_profile":
            continue
        if v and b["hashtags"] not in v:
            setattr(s, attr, v.rstrip() + "\n" + b["hashtags"])
    if s.sources and s.group == "bma":
        s.desc_shorts += "\nNguồn: " + " ".join(s.sources)
    s.desc_shorts += "\nVideo dùng giọng đọc AI."


def _valid(sc: Script, rules: dict) -> bool:
    return legal_check(sc, rules)["verdict"] == "PASS"


def plan_day(cfg, store, llm, day: str, news: list[NewsItem], products: list[Product],
             primary: dict | None = None) -> list[Script]:
    """Thứ tự nguồn cho từng slot: (1) GOI-VIDEO json do lịch Claude 03:50 viết -> (2) Claude API, chỉ cho slot thiếu/
    không đạt -> (3) bộ viết offline. Slot nào cũng phải qua chống trùng + kiểm tra pháp lý bằng luật trong code."""
    st = cfg.settings
    rules = cfg.rules
    recent = _recent_keywords(store, day, st["general"]["dedupe_days"])
    bma_sched = [{**s, "pillar": slot_pillar(s, day)} for s in st["schedule"]["bma"]]
    cn_sched = st["schedule"].get("cn", [])   # v3.1: Deal Ngon tạm dừng -> không có suất CN
    tpl = {**assign_templates([s["code"] for s in bma_sched], "bma", day),
           **assign_templates([s["code"] for s in cn_sched], "cn", day)}
    prod_by_id = {p.item_id: p for p in products}
    primary_by_code = {d.get("code"): d for d in (primary or {}).get("scripts", [])}
    chosen: dict[str, Script] = {}

    def try_make(d: dict, slot: dict, group: str, origin: str) -> Script | None:
        try:
            pil = slot.get("pillar") or slot.get("kind")
            if group == "cn" and origin == "claude-chat" and d.get("pillar") in ("meo", "review", "top3"):
                pil = d["pillar"]          # gói 03:37 tự chọn dạng theo KHO-LINK: giữ dạng của gói nếu đủ sản phẩm
            d = {**d, "code": slot["code"], "pillar": pil}
            ps: list[Product] = []
            if group == "cn":
                ids = d.get("ma_sp") or []
                if any(i not in prod_by_id for i in ids):
                    log.warning("%s: mã sản phẩm không có trong danh sách đã duyệt -> bỏ", slot["code"]); return None
                ps = [prod_by_id[i] for i in ids]
                need = {"meo": 0, "review": 1, "top3": 3}.get(d["pillar"], 0)
                if len(ps) < need:
                    return None
            sc = _script_from(d, group, tpl[slot["code"]], ps, origin)
        except (KeyError, ValueError, TypeError) as e:
            log.warning("%s (%s) không hợp lệ: %s", slot["code"], origin, e); return None
        if sc.keyword in recent:
            log.info("%s trùng chủ đề 30 ngày: %s", slot["code"], sc.keyword); return None
        if group == "cn":
            attach_cn_links(sc)
        sc.ai_label = True
        finalize_captions(sc, cfg)
        if not _valid(sc, rules):
            store.log_event("warn", "plan", f"{slot['code']} ({origin}) không đạt pháp lý", legal_check(sc, rules))
            return None
        return sc

    def take(sc: Script | None) -> bool:
        if sc is None:
            return False
        chosen[sc.code] = sc; recent.add(sc.keyword); return True

    # (1) nguồn chính
    for s in bma_sched:
        if s["code"] in primary_by_code:
            take(try_make(primary_by_code[s["code"]], s, "bma", "claude-chat"))
    cn_slots = _cn_slots(cn_sched, products)
    for s, _ in cn_slots:
        if s["code"] in primary_by_code:
            take(try_make(primary_by_code[s["code"]], s, "cn", "claude-chat"))

    # (2) Claude API cho slot còn thiếu
    miss_bma = [s for s in bma_sched if s["code"] not in chosen]
    if miss_bma:
        slots = [{"code": s["code"], "pillar": s["pillar"], "y_nghia": PILLAR_DESC[s["pillar"]],
                  "series": s.get("series", [])} for s in miss_bma]
        news_txt = "\n".join(f"- {n.title} | {n.summary} | {n.url}" for n in news[:15])
        try:
            txt = llm.generate(BMA_PROMPT.format(v3=V3_RULES, recent=", ".join(sorted(recent)[:80]) or "(chưa có)",
                                                 slots=json.dumps(slots, ensure_ascii=False), news=news_txt),
                               st["llm"]["models_script"], day)
            raw = extract_json(txt).get("scripts", [])
            by = {d.get("code"): d for d in raw if d.get("code", "").startswith("BMA-")}
            spare = [d for d in raw if d.get("code") == "DU-BI"]
            for s in miss_bma:
                if not take(try_make(by[s["code"]], s, "bma", "claude-api") if s["code"] in by else None):
                    while spare and not take(try_make(spare.pop(0), s, "bma", "claude-api")):
                        pass
        except (LLMUnavailable, ValueError) as e:
            store.log_event("warn", "plan", "Claude API (BMA) không dùng được", {"err": str(e)[:300]})
    miss_cn = [(s, ps) for s, ps in cn_slots if s["code"] not in chosen]
    if miss_cn:
        slot_json = [{"code": s["code"], "kind": s["kind"], "series": s.get("series", []),
                      "products": [p.__dict__ for p in ps]} for s, ps in miss_cn]
        try:
            txt = llm.generate(CN_PROMPT.format(v3=V3_RULES, day=day, slots=json.dumps(slot_json, ensure_ascii=False)),
                               st["llm"]["models_script"], day)
            by = {d.get("code"): d for d in extract_json(txt).get("scripts", [])}
            for s, ps in miss_cn:
                if s["code"] in by:
                    d = by[s["code"]]
                    d.setdefault("ma_sp", [p.item_id for p in ps])
                    take(try_make(d, s, "cn", "claude-api"))
        except (LLMUnavailable, ValueError) as e:
            store.log_event("warn", "plan", "Claude API (CN) không dùng được", {"err": str(e)[:300]})

    # (3) offline
    news_pool = [n for n in news if slugify(n.title) not in recent]
    for s in bma_sched:
        while s["code"] not in chosen and news_pool:
            take(try_make(offline_bma(s, news_pool.pop(0)), s, "bma", "offline"))
    for s, ps in cn_slots:
        if s["code"] not in chosen:
            d = offline_cn(s, ps, day)
            d["ma_sp"] = [p.item_id for p in ps] if d.get("pillar") != "meo" else []
            take(try_make(d, {**s, "kind": d["pillar"]}, "cn", "offline"))

    scripts = [chosen[s["code"]] for s in bma_sched + cn_sched if s["code"] in chosen]
    use_llm = st["llm"].get("use_llm_legal_review") and not cfg.dry_run
    for sc in scripts:
        sc.legal = legal_check(sc, rules, llm if use_llm else None, st["llm"]["models_light"], day)
    return scripts


def build_posts(cfg, sc: Script, item_id: str, day: str) -> list[dict]:
    """Sinh các lượt đăng theo bảng 5.3 chiến lược v3: trang cá nhân trước Page; mỗi video tối đa 1 Page."""
    tz = cfg.tz
    def at(hhmm: str) -> str:
        h, m = map(int, hhmm.split(":"))
        return datetime.fromisoformat(day).replace(hour=h, minute=m, tzinfo=tz).isoformat()
    posts = []
    def add(channel: str, hhmm: str, caption: str):
        ch = cfg.channel(channel)
        if ch.get("enabled", True) is False:
            return
        posts.append({"id": f"{item_id}:{channel}", "item_id": item_id, "day": day, "channel": channel,
                      "mode": ch["mode"], "due_at": at(hhmm), "status": "pending", "attempts": 0,
                      "caption": caption, "remote_id": "", "error": ""})
    if sc.group == "bma":
        slot = next(s for s in cfg.settings["schedule"]["bma"] if s["code"] == sc.code)
        if slot.get("fb_profile"):
            add("fb_profile", slot["fb_profile"], sc.caption_profile or sc.caption_page)
        page = page_for(slot, day, sc.pillar)
        if page:
            add(page, slot["page_time"], sc.caption_page)
        extra = (slot.get("page_extra_if_pillar") or {}).get(sc.pillar or slot_pillar(slot, day), "")
        if extra and extra != page:
            add(extra, slot.get("page_extra_time", slot["page_time"]), sc.caption_page)
        add("tiktok_bma", slot["tiktok"], sc.caption_tiktok)
        add("youtube_bma", slot["youtube"], sc.desc_shorts)
    else:
        slot = next(s for s in cfg.settings["schedule"]["cn"] if s["code"] == sc.code)
        add("fb_page_cn", slot["page_time"], sc.caption_page)
        add("tiktok_cn", slot["tiktok"], sc.caption_tiktok)
        add("youtube_cn", slot["youtube"], sc.desc_shorts)
        add("shopee_video", slot["page_time"], sc.caption_page)
    return posts


def validate_schedule(cfg, posts: list[dict]) -> list[str]:
    """8.5A: trang cá nhân trước Page; cùng kênh cách nhau >= min_gap."""
    errs = []
    gap = timedelta(minutes=cfg.settings["general"]["min_gap_same_channel_minutes"])
    by_ch: dict[str, list[datetime]] = {}
    for p in posts:
        by_ch.setdefault(p["channel"], []).append(datetime.fromisoformat(p["due_at"]))
    for ch, ts in by_ch.items():
        ts.sort()
        for a, b in zip(ts, ts[1:]):
            if b - a < gap:
                errs.append(f"{ch}: {a:%H:%M} và {b:%H:%M} cách nhau dưới {gap}")
    by_item: dict[str, dict[str, datetime]] = {}
    for p in posts:
        by_item.setdefault(p["item_id"], {})[p["channel"]] = datetime.fromisoformat(p["due_at"])
    for item, chans in by_item.items():
        prof = chans.get("fb_profile")
        for ch, t in chans.items():
            if prof and ch.startswith("fb_page") and t <= prof:
                errs.append(f"{item}: Page {ch} đăng không sau trang cá nhân")
    return errs
