"""Chiến lược video v3.1 (anh Bắc chốt 11/12/2026): 5 BMA/ngày giờ vàng, Page Bật Mí AI và trang cá nhân
mỗi nơi đủ 5 video (trang cá nhân trước, Page sau 30 phút, caption khác nhau), Deal Ngon tạm dừng."""
from studio.config import load_config
from studio.models import Scene, Script
from studio.planner import build_posts, distinct_fb_captions, page_for, slot_pillar, validate_schedule


def _sc(code, group, pillar):
    return Script(code=code, group=group, pillar=pillar, topic="t", keyword="k", template="T", hook_text="h",
                  scenes=[Scene("a", "b"), Scene("c", "d")], cta="")


def _posts(cfg, day):
    out = []
    for s in cfg.settings["schedule"]["bma"]:
        out += build_posts(cfg, _sc(s["code"], "bma", slot_pillar(s, day)), f"{day}:{s['code']}", day)
    for s in cfg.settings["schedule"].get("cn", []):
        out += build_posts(cfg, _sc(s["code"], "cn", s["kind"]), f"{day}:{s['code']}", day)
    return out


def test_so_video_va_lo():
    st = load_config(dry_run=True).settings
    assert [s["code"] for s in st["schedule"]["bma"]] == ["BMA-01", "BMA-02", "BMA-04", "BMA-03", "BMA-05"]
    assert "cn" not in st["schedule"] and [s["code"] for s in st["tam_dung"]["cn"]] == ["CN-01", "CN-02"]
    codes = sorted(c for b in st["batches"].values() for c in b)
    assert codes == ["BMA-01", "BMA-02", "BMA-03", "BMA-04", "BMA-05"]
    assert all(st["channels"][c]["enabled"] is False for c in ("fb_page_cn", "tiktok_cn", "youtube_cn"))
    assert st["backup"]["min_cn"] == 0
    assert st["publish"]["visibility"] == "public"


def test_hau_truong_chi_thu_2_4_6_len_page_viet_anh():
    cfg = load_config(dry_run=True)
    slot = next(s for s in cfg.settings["schedule"]["bma"] if s["code"] == "BMA-03")
    assert slot_pillar(slot, "2026-12-14") == "p5"          # thứ 2
    assert slot_pillar(slot, "2026-12-15") == "p34"         # thứ 3
    assert page_for(slot, "2026-12-14") == page_for(slot, "2026-12-15") == "fb_page_bma"
    assert slot["page_extra_if_pillar"] == {"p5": "fb_page_vat"}


def test_phan_vai_kenh_va_gio_dang():
    cfg = load_config(dry_run=True)
    gio = {"BMA-01": ("07:00", "07:30", "07:15", "07:45"), "BMA-02": ("11:45", "12:15", "12:00", "12:30"),
           "BMA-04": ("16:45", "17:15", "17:00", "17:30"), "BMA-03": ("19:30", "20:00", "19:30", "19:30"),
           "BMA-05": ("21:30", "22:00", "21:30", "21:30")}
    for day in ("2026-12-14", "2026-12-15"):
        posts = _posts(cfg, day)
        assert validate_schedule(cfg, posts) == []
        ch = {(p["item_id"].split(":")[1], p["channel"]): p["due_at"][11:16] for p in posts}
        for code, (prof, page, tt, yt) in gio.items():
            assert ch[(code, "fb_profile")] == prof and ch[(code, "fb_page_bma")] == page
            assert ch[(code, "tiktok_bma")] == tt and ch[(code, "youtube_bma")] == yt
            assert page > prof                                   # trang cá nhân trước Page
        for c in ("fb_profile", "fb_page_bma", "tiktok_bma", "youtube_bma"):
            assert sum(1 for _, x in ch if x == c) == 5
        assert not any(c.endswith("_cn") for _, c in ch)
        assert not any(c == "fb_page_cty" for _, c in ch)
        assert (("BMA-03", "fb_page_vat") in ch) == (day == "2026-12-14")


def test_caption_trang_ca_nhan_khac_page():
    sc = _sc("BMA-01", "bma", "p1")
    sc.caption_page = sc.caption_profile = "Mẹo viết báo cáo nhanh"
    distinct_fb_captions(sc)
    assert sc.caption_profile != sc.caption_page and sc.caption_page == "Mẹo viết báo cáo nhanh"
    sc2 = _sc("BMA-02", "bma", "p2")
    distinct_fb_captions(sc2)
    assert sc2.caption_profile and sc2.caption_page and sc2.caption_profile != sc2.caption_page


def test_goi_0337_cu_van_dung_duoc(studio_cn):
    studio = studio_cn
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


def test_tam_dung_cn_khong_ra_video_deal_ngon(studio):
    day = "2026-12-12"
    studio.collect(day)
    items = studio.plan(day)
    assert sorted(i["code"] for i in items) == ["BMA-01", "BMA-02", "BMA-03", "BMA-04", "BMA-05"]
