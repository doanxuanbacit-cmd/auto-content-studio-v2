"""Store bằng file JSON – dùng cho chạy thử và test."""
from __future__ import annotations
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .base import Store

_LOCK = threading.Lock()


class LocalStore(Store):
    TABLES = ["items", "posts", "published", "backups", "events", "metrics", "kv"]

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _p(self, t: str) -> Path:
        return self.root / f"{t}.json"

    def _read(self, t: str):
        p = self._p(t)
        if not p.exists():
            return {} if t == "kv" else []
        return json.loads(p.read_text(encoding="utf-8"))

    def _write(self, t: str, data) -> None:
        tmp = self._p(t).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self._p(t))

    def _upsert(self, t: str, rec: dict, key: str = "id") -> None:
        with _LOCK:
            rows = self._read(t)
            for i, r in enumerate(rows):
                if r.get(key) == rec[key]:
                    rows[i] = {**r, **rec}
                    break
            else:
                rows.append(rec)
            self._write(t, rows)

    def upsert_item(self, item): self._upsert("items", item)
    def get_items(self, day): return [r for r in self._read("items") if r.get("day") == day]
    def get_item(self, item_id): return next((r for r in self._read("items") if r["id"] == item_id), None)
    def upsert_post(self, post): self._upsert("posts", post)
    def posts_by_status(self, statuses): return [r for r in self._read("posts") if r.get("status") in statuses]
    def get_post(self, post_id): return next((r for r in self._read("posts") if r["id"] == post_id), None)

    def add_published(self, rec):
        with _LOCK:
            rows = self._read("published"); rows.append(rec); self._write("published", rows)

    def recent_published(self, since_day): return [r for r in self._read("published") if r.get("day", "") >= since_day]
    def list_backups(self, group): return [r for r in self._read("backups") if r.get("group") == group]
    def upsert_backup(self, rec): self._upsert("backups", rec)

    def delete_backup(self, backup_id):
        with _LOCK:
            self._write("backups", [r for r in self._read("backups") if r["id"] != backup_id])

    def log_event(self, level, stage, message, data=None):
        with _LOCK:
            rows = self._read("events")
            rows.append({"ts": datetime.now(timezone.utc).isoformat(), "level": level, "stage": stage,
                         "message": message, "data": data or {}})
            self._write("events", rows[-5000:])

    def events_since(self, iso): return [r for r in self._read("events") if r["ts"] >= iso]

    def add_metrics(self, rows):
        with _LOCK:
            cur = self._read("metrics"); cur.extend(rows); self._write("metrics", cur)

    def metrics_since(self, iso): return [r for r in self._read("metrics") if r.get("ts", "") >= iso]
    def kv_get(self, key, default: Any = None): return self._read("kv").get(key, default)

    def kv_set(self, key, value):
        with _LOCK:
            kv = self._read("kv"); kv[key] = value; self._write("kv", kv)
