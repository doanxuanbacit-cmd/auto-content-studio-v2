from studio.legal import check_script
from studio.models import Product, Scene, Script


def bma(**kw):
    base = dict(code="BMA-01", group="bma", pillar="p1", topic="Mẹo tóm tắt", keyword="tom-tat", template="BMA-T1",
                hook_text="Tóm tắt nhanh bằng AI", scenes=[Scene("A", "Mở ChatGPT."), Scene("B", "Gõ câu lệnh.")],
                cta="Lưu lại nha.", sources=["https://example.com"])
    base.update(kw)
    return Script(**base)


def cn(**kw):
    p = Product("1", "Micro cài áo", 199000, 4.8, 1200, "Shop A", "mall", 0.1, "https://s.shopee.vn/x", "thu am", "2026-12-10")
    base = dict(code="CN-02", group="cn", pillar="review", topic="Micro cài áo", keyword="micro", template="CN-T1",
                hook_text="Có đáng mua không?", scenes=[Scene("A", "Video có link tiếp thị liên kết. Micro này ra sao?"),
                                                        Scene("B", "Kênh chưa dùng thử, tổng hợp từ đánh giá.")],
                cta="Link ở bình luận ghim.", products=[p], caption_page="Micro (tiếp thị liên kết)",
                caption_tiktok="Micro – link tiếp thị liên kết", desc_shorts="Link tiếp thị liên kết")
    base.update(kw)
    return Script(**base)


def test_bma_pass(cfg):
    assert check_script(bma(), cfg.rules)["verdict"] == "PASS"


def test_banned_brand_and_claim(cfg):
    r = check_script(bma(cta="Cách tốt nhất từ Proton"), cfg.rules)
    assert r["verdict"] == "FAIL"
    assert any("Thương hiệu cấm" in i for i in r["issues"]) and any("tuyệt đối" in i for i in r["issues"])


def test_bma_needs_source(cfg):
    assert check_script(bma(sources=[]), cfg.rules)["verdict"] == "FAIL"


def test_personal_data(cfg):
    r = check_script(bma(cta="Gọi 0912 345 678 nhé"), cfg.rules)
    assert any("dữ liệu cá nhân" in i for i in r["issues"])


def test_cn_pass(cfg):
    assert check_script(cn(), cfg.rules)["verdict"] == "PASS", check_script(cn(), cfg.rules)


def test_cn_missing_disclosure(cfg):
    s = cn(scenes=[Scene("A", "Micro này ra sao?"), Scene("B", "Kênh chưa dùng thử.")])
    assert any("3 giây đầu" in i for i in check_script(s, cfg.rules)["issues"])


def test_cn_restricted_product(cfg):
    s = cn()
    s.products[0].name = "Viên uống giảm cân"
    assert any("cấm/hạn chế" in i for i in check_script(s, cfg.rules)["issues"])


def test_cross_brand(cfg):
    assert check_script(cn(cta="Xem thêm ở Bật Mí AI"), cfg.rules)["verdict"] == "FAIL"
    assert check_script(bma(cta="Ghé Deal Ngon Mỗi Ngày"), cfg.rules)["verdict"] == "FAIL"


def test_security_terms(cfg):
    assert check_script(bma(topic="Cách crack phần mềm"), cfg.rules)["verdict"] == "FAIL"


def test_cn_must_not_mention_own_shop(cfg):
    assert check_script(cn(cta="Mua ở shop Chọn Ngon"), cfg.rules)["verdict"] == "FAIL"
