import json
import subprocess
from pathlib import Path

import pytest

from studio.models import Product, Scene, Script
from studio.planner import _script_from
from studio import storyboard as sbm, engines, assets, audio_mix
from studio.voice import english_tokens, align_caption, score_take

DATA = Path(__file__).parent / "data" / "goi-video-v3-mau.json"


def _doc():
    return json.loads(DATA.read_text(encoding="utf-8"))


def test_v2_still_parses_and_gets_shots():
    d = {"code": "BMA-01", "pillar": "p1", "topic": "Thử", "keyword": "thu", "hook_text": "AI tự bấm chuột",
         "scenes": [{"on_screen": "AI tự bấm chuột", "voice": "AI vừa tự bấm chuột thay bạn."},
                    {"on_screen": "Mới mở cho 3 nước", "voice": "Hiện mới mở cho ba nước."},
                    {"on_screen": "Đừng cho quyền ngân hàng", "voice": "Đừng cho nó quyền vào trang ngân hàng nhé."}],
         "cta": "Lưu lại nhé.", "sources": ["https://example.com"]}
    sc = _script_from(d, "bma", "BMA-T1", [], "llm")
    assert sc.extra == {} and all(s.extra == {} for s in sc.scenes)
    shots = sbm.plan_shots(sc)
    roles = [s.vai_tro for s in shots]
    assert roles[0] == "hook_kinetic" and roles[-1] == "cta_ket"
    assert all(a != b for a, b in zip(roles, roles[1:]))
    assert not any(r in sbm.CN_ONLY for r in roles)


def test_v3_fields_kept_through_roundtrip():
    d = next(x for x in _doc()["scripts"] if x["code"] == "BMA-03")
    sc = _script_from(d, "bma", "BMA-T1", [], "llm")
    assert sc.extra["dang"] == "giai_thich" and sc.extra["bang_mau"]["nhan_kenh"] == "#00D9F5"
    assert sc.scenes[0].extra["shots"][0]["vai_tro"] == "hook_kinetic" and "phu_de" in sc.scenes[0].extra
    sc2 = Script.from_dict(json.loads(json.dumps(sc.to_dict())))
    assert sc2.extra == sc.extra and sc2.scenes[3].extra == sc.scenes[3].extra
    old = sc.to_dict(); old.pop("extra")          # bản ghi cũ trong kho (chưa có extra) vẫn đọc được
    assert Script.from_dict(old).extra == {}


def test_brand_locks_cannot_be_overridden():
    d = next(x for x in _doc()["scripts"] if x["code"] == "CN-01")
    d = json.loads(json.dumps(d))
    d["bang_mau"]["nhan_kenh"] = "#00D9F5"; d["lop_phu"]["khung_founder"] = True; d["lop_phu"]["nhan_tiep_thi"] = False
    sc = _script_from(d, "cn", "CN-T1", [], "llm")
    assert sbm.palette_for(sc)["nhan_kenh"] == "#EE4D2D"
    ov = sbm.overlays_for(sc)
    assert ov["khung_founder"] is False and ov["nhan_tiep_thi"] is True
    b = _script_from(next(x for x in _doc()["scripts"] if x["code"] == "BMA-03"), "bma", "T", [], "llm")
    assert sbm.palette_for(b)["nhan_kenh"] == "#00D9F5" and sbm.palette_for(b)["nen"] == "#0B1220"


def test_low_contrast_palette_falls_back():
    sc = Script(code="BMA-01", group="bma", pillar="p1", topic="t", keyword="k", template="T", hook_text="h",
                scenes=[Scene("a", "b"), Scene("c", "d")], cta="", extra={"bang_mau": {"nen": "#111111", "be_mat": "#121212", "chu": "#151515"}})
    p = sbm.palette_for(sc)
    assert sbm.contrast(p["chu"], p["nen"]) >= 4.5


def test_map_labels_forced_and_cn_only_roles_blocked():
    sc = Script(code="BMA-02", group="bma", pillar="p1", topic="t", keyword="k", template="T", hook_text="h", has_map=True,
                scenes=[Scene("Hook", "Câu một.", {"shots": [{"vai_tro": "hook_kinetic", "thoi_luong": 2, "chu": "Hook"}]}),
                        Scene("Bản đồ", "Câu hai.", {"shots": [{"vai_tro": "ban_do_vn", "thoi_luong": 2, "chu": "Đà Nẵng", "tham_so": {}},
                                                              {"vai_tro": "san_pham_hero", "thoi_luong": 2, "chu": "x"}]})], cta="")
    shots = sbm.plan_shots(sc)
    m = next(s for s in shots if s.vai_tro == "ban_do_vn")
    assert m.tham_so["nhan_bat_buoc"] == ["QĐ. Hoàng Sa (Việt Nam)", "QĐ. Trường Sa (Việt Nam)"]
    assert "san_pham_hero" not in [s.vai_tro for s in shots]


def test_engine_default_is_ffmpeg(cfg, monkeypatch):
    monkeypatch.delenv("STUDIO_RENDER_ENGINE", raising=False)
    assert engines.engine_setting(cfg) == "ffmpeg"
    monkeypatch.setenv("STUDIO_RENDER_ENGINE", "remotion")
    assert engines.engine_setting(cfg) == "remotion"
    monkeypatch.setenv("STUDIO_RENDER_ENGINE", "la")
    assert engines.engine_setting(cfg) == "ffmpeg"


def test_fallback_chain_reaches_ffmpeg(cfg, monkeypatch, tmp_path):
    def boom(*a, **k):
        raise RuntimeError("giả lập lỗi")
    monkeypatch.setattr(engines, "build_storyboard", lambda *a, **k: {"public": tmp_path})
    monkeypatch.setattr(engines, "render_remotion", boom)
    monkeypatch.setattr(engines, "render_hyperframes", boom)
    monkeypatch.setattr(engines, "get_whisper", lambda cfg: None)
    called = {}

    def fake_ffmpeg(cfg, sc, tts, out):
        called["ok"] = True
        return {"duration": 20.0}
    sc = Script(code="BMA-01", group="bma", pillar="p1", topic="t", keyword="k", template="T", hook_text="h",
                scenes=[Scene("a", "b"), Scene("c", "d")], cta="")
    info = engines.render_any(cfg, sc, None, tmp_path / "o.mp4", engine="remotion", ffmpeg_fn=fake_ffmpeg)
    assert called and info["engine"] == "ffmpeg" and [f["engine"] for f in info["fallbacks"]] == ["remotion", "hyperframes"]


def test_pixabay_missing_key_is_silent(monkeypatch):
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    assert assets.broll("office laptop") is None


def test_pixabay_with_fake_http(monkeypatch, tmp_path):
    monkeypatch.setenv("PIXABAY_API_KEY", "khoa-gia")
    monkeypatch.setattr(assets, "CACHE", tmp_path)

    class R:
        def __init__(self, data=None): self.status_code, self.data = 200, data
        def json(self): return self.data
        def iter_content(self, n): yield b"\x00" * 10
        def __enter__(self): return self
        def __exit__(self, *a): return False

    class H:
        def get(self, url, params=None, timeout=0, stream=False):
            if params:
                assert params["key"] == "khoa-gia"
                return R({"hits": [{"id": 7, "user": "u", "pageURL": "https://pixabay.com/x", "duration": 8,
                                    "videos": {"medium": {"url": "https://cdn.pixabay.com/v.mp4", "height": 720}}}]})
            return R()
    r = assets.broll("office laptop", http=H())
    assert r and r["path"].exists() and r["nguon"] == "Pixabay"


def test_sfx_have_cause_and_spacing():
    shots = [{"vai_tro": "hook_kinetic", "from": 0, "dur": 60, "chuyen_canh": "cat"},
             {"vai_tro": "the_so_lieu", "from": 60, "dur": 60, "chuyen_canh": "whip"},
             {"vai_tro": "checklist_pop", "from": 90, "dur": 60, "chuyen_canh": "zoom_xuyen"},
             {"vai_tro": "cta_ket", "from": 200, "dur": 90, "chuyen_canh": "cat"}]
    ev = audio_mix.auto_sfx_events(shots, 30)
    assert ev and all(e["why"] for e in ev)
    assert all(b["t"] - a["t"] >= 1.5 for a, b in zip(ev, ev[1:]))


def test_mix_hits_minus_14_lufs(tmp_path):
    v = tmp_path / "v.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=300:sample_rate=48000:duration=6",
                    "-af", "volume=0.2", "-ac", "1", str(v)], check=True)
    m = assets.generate_music(tmp_path / "m.wav", "nhe", seconds=10)
    out = tmp_path / "mix.wav"
    audio_mix.mix(v, 8.0, out, m, [(0.2, 6.0)], [{"t": 1.0, "kind": "pop", "why": "x", "variant": 0}], tmp_path / "sfx")
    ld = audio_mix.loudness_full(out)
    assert abs(ld["lufs"] + 14) <= 1.0 and ld["true_peak"] <= -0.9


def test_voice_helpers():
    assert "claude" in english_tokens("Mỗi sáng Claude viết JSON", None)
    assert "ba" not in english_tokens("Ba giờ ba mươi", None)
    w = align_caption("ba mươi giây", "30 giây", [{"text": "30", "start": 0.1, "end": 0.5}, {"text": "giây", "start": 0.5, "end": 0.8}], 1.0)
    assert [x["text"] for x in w] == ["30", "giây"] and w[0]["start"] >= 0.1
    assert score_take("xin chào bạn", [{"text": "xin", "start": 0, "end": 1}, {"text": "chào", "start": 1, "end": 2},
                                       {"text": "bạn", "start": 2, "end": 3}]) > 0.9


def test_sample_goi_video_matches_schema():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((Path(__file__).resolve().parents[1] / "docs" / "goi-video-v3.schema.json").read_text(encoding="utf-8"))
    errs = list(jsonschema.Draft7Validator(schema).iter_errors(_doc()))
    assert not errs, [e.message for e in errs][:3]
