import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_DATA_DIR", str(tmp_path / "data"))
    for k in ["SUPABASE_URL", "DRIVE_ROOT_FOLDER_ID", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN"]:
        monkeypatch.delenv(k, raising=False)
    from studio.config import load_config
    return load_config(dry_run=True)


@pytest.fixture
def studio(cfg):
    from studio.pipeline import Studio
    from studio.tts import FakeTTS
    return Studio(cfg, tts=FakeTTS())


def bat_lai_cn(cfg):
    """Deal Ngon tạm dừng từ v3.1; các bài kiểm tra phần CN bật lại như hướng dẫn mở lại trong settings.toml."""
    st = cfg.settings
    st["schedule"]["cn"] = [dict(s) for s in st["tam_dung"]["cn"]]
    st["batches"]["3"] = list(st["batches"]["3"]) + [s["code"] for s in st["schedule"]["cn"]]
    for ch in ("fb_page_cn", "tiktok_cn", "youtube_cn"):
        st["channels"][ch]["enabled"] = True
    st["backup"]["min_cn"] = 5
    return cfg


@pytest.fixture
def studio_cn(cfg):
    from studio.pipeline import Studio
    from studio.tts import FakeTTS
    return Studio(bat_lai_cn(cfg), tts=FakeTTS())
