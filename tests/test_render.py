from studio.models import Product, Scene, Script
from studio.render import qa_video, render_script
from studio.tts import FakeTTS


def test_all_six_templates(cfg, tmp_path):
    p = Product("1", "Micro cài áo không dây", 199000, 4.8, 1200, "Shop", "mall", 0.1, "https://x", "thu am", "2026-12-10")
    for tpl in ["BMA-T1", "BMA-T2", "BMA-T3", "CN-T1", "CN-T2", "CN-T3"]:
        g = "bma" if tpl.startswith("BMA") else "cn"
        sc = Script(code="X", group=g, pillar="p1" if g == "bma" else "top3", topic="Thử", keyword="thu", template=tpl,
                    hook_text="Thử template", scenes=[Scene("Cảnh một tiếng Việt có dấu", "Đây là lời đọc thử nghiệm số một, đủ dài để kéo thời lượng."),
                                                      Scene("Cảnh hai", "Lời đọc cảnh hai, kiểm tra phụ đề xuống dòng đúng vùng an toàn của khung hình."),
                                                      Scene("Cảnh ba", "Lời đọc cảnh ba để video vượt mười lăm giây theo kiểm tra chất lượng.")],
                    cta="Lưu lại nha.", products=[p, p, p] if g == "cn" else [])
        info = render_script(cfg, sc, FakeTTS(), tmp_path / f"{tpl}.mp4")
        assert qa_video(cfg, info) == [], (tpl, info)
