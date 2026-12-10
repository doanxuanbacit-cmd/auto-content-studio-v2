from studio import planner
from studio.collect import ShopeeAffiliateAPI, filter_products, parse_product_csv
from studio.llm import FakeLLM
from studio.models import NewsItem


def test_templates_rotate_max_two(cfg):
    t = planner.assign_templates(["a", "b", "c", "d", "e"], "bma", "2026-12-11")
    counts = {}
    for v in t.values():
        counts[v] = counts.get(v, 0) + 1
    assert max(counts.values()) <= 2


def test_schedule_valid(cfg, studio):
    day = "2026-12-11"
    scripts = planner.plan_day(cfg, studio.store, FakeLLM(), day, [], [])
    posts = [p for s in scripts for p in planner.build_posts(cfg, s, f"{day}:{s.code}", day)]
    assert planner.validate_schedule(cfg, posts) == []
    assert len(scripts) == 10


def test_dedupe_skips_recent_keyword(cfg, studio):
    day = "2026-12-11"
    studio.store.add_published({"day": "2026-12-01", "keyword": "meo-thu-0", "product_ids": []})
    scripts = planner.plan_day(cfg, studio.store, FakeLLM(), day, [], [])
    assert "meo-thu-0" not in [s.keyword for s in scripts]


def test_llm_down_uses_offline(cfg, studio):
    news = [NewsItem(f"Tin {i}", f"https://ex.com/{i}", "ex.com", summary="Tóm tắt") for i in range(6)]
    scripts = planner.plan_day(cfg, studio.store, FakeLLM(fail=True), "2026-12-11", news, [])
    assert len(scripts) == 10 and all(s.origin == "offline" for s in scripts)


def test_shopee_signature():
    s = ShopeeAffiliateAPI.signature("123", 1700000000, '{"query":"x"}', "sec")
    import hashlib
    assert s == hashlib.sha256(b'1231700000000{"query":"x"}sec').hexdigest()


def test_product_filter(cfg):
    csv_text = ("ma_sp,ten_sp,nhom,nguon,link,da_dung_that,gia,diem,luot_ban,shop,loai_shop,hoa_hong,ngay_kiem_tra\n"
                "A,Micro cài áo,thu am,shopee_aff,https://s.shopee.vn/a,co,199000,4.9,2000,S,mall,0.1,2026-12-10\n"
                "B,Viên uống đẹp da,suc khoe,shopee_aff,https://s.shopee.vn/b,khong,99000,4.9,9000,S,mall,0.2,2026-12-10\n"
                "C,Chuột,phu kien,shopee_aff,https://s.shopee.vn/c,khong,99000,4.2,9000,S,mall,0.2,2026-12-10\n")
    cfg.settings["products"]["min_rating"] = 4.7   # settings.toml đang để 0.0 (KHO-LINK duyệt tay); test kiểm bộ lọc sao khi dùng Open API
    ps = filter_products(parse_product_csv(csv_text), cfg, set())
    assert [p.item_id for p in ps] == ["A"]
