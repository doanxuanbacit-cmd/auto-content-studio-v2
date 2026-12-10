from __future__ import annotations
from ..config import Config
from .base import Store


def get_store(cfg: Config) -> Store:
    import os
    if cfg.dry_run or not os.environ.get("SUPABASE_URL"):
        from .local import LocalStore
        return LocalStore(cfg.data_dir / "state")
    from .supabase import SupabaseStore
    return SupabaseStore(Config.secret("SUPABASE_URL"), Config.secret("SUPABASE_SERVICE_KEY"))
