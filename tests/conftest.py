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
