"""Chiến lược video v3 (duyệt 11/12/2026): 3 BMA + 2 CN/ngày, phân vai kênh, giờ đăng bảng 5.3."""
from studio.config import load_config
from studio.models import Scene, Script
from studio.planner import build_posts, page_for, slot_pillar, validate_schedule


def _sc(code, group, pillar):
    return Script(code=code, group=group, pillar=pillar, topic="t", keyword="k", template="T", hook_text="h",
                  scenes=[Scene("a", "b"), Scene("c", "d")], cta="")


def _posts(cfg, day):
    out = []
    for s in cfg.settings["schedule"]["bma"]:
        out += build_posts(cfg, _sc(s["code"], "bma", slot_pillar(s, day)), f"{day}:{s['code']}", day)
    for s in cfg.settings["schedule"]["cn"]:
        out += build_posts(cfg, _sc(s["code"], "cn", s["kind"]), f"{day}:{s['code']}", day)
    return out


def test_so_video_va_lo():
    st = load_config(dry_run=True).settings
    assert [s["code"] for s in st["schedule"]["bma"]] == ["BMA-01", "BMA-02", "BMA-03"]
    assert [s["code"] for s in st["schedule"]["cn"]] == ["CN-01", "CN-02"]
    codes = sorted(c for b in st["batches"].values() for c in b)
    assert codes == ["BMA-01", "BMA-02", "BMA-03", "CN-01", "CN-02"]
    assert st["publish"]["visibility"] == "public"


def test_hau_truong_chi_thu_2_4_6_len_page_viet_anh():
    cfg = load_config(dry_run=True)
    slot = next(s for s in cfg.settings["schedule"]["bma"] if s["code"] == "BMA-03")
    assert slot_pillar(slot, "2026-12-14") == "p5"          # thứ 2
    assert slot_pillar(slot, "2026-12-15") == "p34"         # thứ 3
    assert page_for(slot, "2026-12-14") == "fb_page_vat"
    assert page_for(slot, "2026-12-15") == ""


def test_phan_vai_kenh_va_gio_dang():
    cfg = load_config(dry_run=True)
    for day in ("2026-12-14", "2026-12-15"):
        posts = _posts(cfg, day)
        assert validate_schedule(cfg, posts) == []
        ch = {(p["item_id"].split(":")[1], p["channel"]): p["due_at"][11:16] for p in posts}
        assert ch[("BMA-01", "fb_page_bma")] == "07:30" and ("BMA-01", "fb_profile") not in ch
        assert ch[("BMA-02", "tiktok_bma")] == "12:00"
        assert ch[("BMA-03", "fb_profile")] == "20:30"
        assert ("BMA-03", "fb_page_bma") not in ch
        assert ch[("CN-01", "fb_page_cn")] == "12:00" and ch[("CN-02", "youtube_cn")] == "20:45"
        assert not any(c == "fb_page_cty" for _, c in ch)
        assert (("BMA-03", "fb_page_vat") in ch) == (day == "2026-12-14")


def test_goi_0337_cu_van_dung_duoc(studio):
    """Lịch 03:37 cũ còn viết CN-01 dạng mẹo (không sản phẩm): vẫn nhận, không gọi API."""
    import json
    from test_primary_json import _csv, _doc
    from studio.llm import FakeLLM
    day = "2026-12-11"
    studio.blobs.put_text(_csv(), "KHO-LINK.csv")
    studio.collect(day)
    doc = _doc(day, studio)
    cn1 = next(x for x in doc["scripts"] if x["code"] == "CN-01")
    cn1.update(pillar="meo", ma_sp=[])
    studio.blobs.put_text(json.dumps(doc, ensure_ascii=False), f"GOI-VIDEO/{day}.json")
    studio.llm = FakeLLM(fail=True)
    items = {i["code"]: i for i in studio.plan(day)}
    assert items["CN-01"]["script"]["origin"] == "claude-chat"
    assert items["CN-01"]["script"]["pillar"] == "meo"
