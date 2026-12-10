"""Nạp cấu hình (TOML) và khóa bí mật (biến môi trường). Không bao giờ in giá trị khóa."""
from __future__ import annotations
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]


class MissingSecret(RuntimeError):
    pass


def _load(path: Path) -> dict:
    with open(path, "rb") as fh:
        return tomllib.load(fh)


@dataclass
class Config:
    settings: dict
    rules: dict
    dry_run: bool = False
    data_dir: Path = field(default_factory=lambda: ROOT / "data")

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.settings["general"]["timezone"])

    def channel(self, key: str) -> dict:
        return self.settings["channels"][key]

    @staticmethod
    def secret(name: str, required: bool = True) -> str:
        val = os.environ.get(name, "").strip()
        if required and not val:
            raise MissingSecret(f"Thiếu biến môi trường {name}")
        return val

    def resolve(self, rel: str) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else ROOT / p


def load_config(dry_run: bool | None = None, settings_path: str | None = None) -> Config:
    s = _load(Path(settings_path) if settings_path else ROOT / "config" / "settings.toml")
    r = _load(ROOT / "config" / "legal_rules.toml")
    if dry_run is None:
        dry_run = os.environ.get("STUDIO_DRY_RUN", "0") == "1"
    data_dir = Path(os.environ.get("STUDIO_DATA_DIR", ROOT / "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return Config(settings=s, rules=r, dry_run=dry_run, data_dir=data_dir)
