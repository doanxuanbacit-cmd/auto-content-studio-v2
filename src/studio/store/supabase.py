"""Store trên Supabase (Postgres qua PostgREST). Gói miễn phí đủ cho trạng thái văn bản;
video KHÔNG lưu ở đây (lưu Google Drive). Bí mật xoay vòng lưu trong Supabase Vault qua RPC."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

import requests

from ..retry import check_response, with_retry
from .base import Store


class SupabaseStore(Store):
    def __init__(self, url: str, service_key: str):
        self.base = url.rstrip("/") + "/rest/v1"
        self.h = {"apikey": service_key, "Authorization": f"Bearer {service_key}",
                  "Content-Type": "application/json"}

    def _req(self, method: str, path: str, **kw) -> Any:
        # Dấu "+" trong mốc giờ ISO (vd +00:00) phải mã hoá, nếu không PostgREST đọc thành dấu cách -> lỗi 22007
        path = path.replace("+", "%2B")

        def go():
            r = requests.request(method, self.base + path, headers={**self.h, **kw.pop("headers", {})},
                                 timeout=60, **kw)
            return check_response(r, f"supabase {method} {path.split('?')[0]}")
        r = with_retry(go)
        return r.json() if r.text else None

    def _upsert(self, table: str, rec: dict, conflict: str = "id"):
        self._req("POST", f"/{table}?on_conflict={conflict}", json=rec,
                  headers={"Prefer": "resolution=merge-duplicates,return=minimal"})

    def upsert_item(self, item): self._upsert("studio_items", item)
    def get_items(self, day): return self._req("GET", f"/studio_items?day=eq.{day}&select=*")

    def get_item(self, item_id):
        rows = self._req("GET", f"/studio_items?id=eq.{item_id}&select=*")
        return rows[0] if rows else None

    def upsert_post(self, post): self._upsert("studio_posts", post)

    def posts_by_status(self, statuses):
        return self._req("GET", f"/studio_posts?status=in.({','.join(statuses)})&select=*&order=due_at.asc")

    def get_post(self, post_id):
        rows = self._req("GET", f"/studio_posts?id=eq.{post_id}&select=*")
        return rows[0] if rows else None

    def add_published(self, rec): self._req("POST", "/studio_published", json=rec, headers={"Prefer": "return=minimal"})
    def recent_published(self, since_day): return self._req("GET", f"/studio_published?day=gte.{since_day}&select=*")
    def list_backups(self, group): return self._req("GET", f"/studio_backups?group=eq.{group}&select=*&order=created_at.asc")
    def upsert_backup(self, rec): self._upsert("studio_backups", rec)
    def delete_backup(self, backup_id): self._req("DELETE", f"/studio_backups?id=eq.{backup_id}")

    def log_event(self, level, stage, message, data=None):
        try:
            self._req("POST", "/studio_events", json={"ts": datetime.now(timezone.utc).isoformat(), "level": level,
                                                     "stage": stage, "message": message[:2000], "data": data or {}},
                      headers={"Prefer": "return=minimal"})
        except Exception:  # nhật ký không được làm hỏng luồng chính
            pass

    def events_since(self, iso): return self._req("GET", f"/studio_events?ts=gte.{iso}&select=*&order=ts.asc")
    def add_metrics(self, rows):
        if rows:
            self._req("POST", "/studio_metrics", json=rows, headers={"Prefer": "return=minimal"})

    def metrics_since(self, iso): return self._req("GET", f"/studio_metrics?ts=gte.{iso}&select=*")

    def kv_get(self, key, default=None):
        rows = self._req("GET", f"/studio_kv?key=eq.{requests.utils.quote(key)}&select=value")
        return rows[0]["value"] if rows else default

    def kv_set(self, key, value): self._upsert("studio_kv", {"key": key, "value": value}, conflict="key")

    # Vault (xem supabase/schema.sql: studio_secret_get / studio_secret_set)
    def secret_get(self, name):
        return self._req("POST", "/rpc/studio_secret_get", json={"p_name": name})

    def secret_set(self, name, value):
        self._req("POST", "/rpc/studio_secret_set", json={"p_name": name, "p_value": value})
