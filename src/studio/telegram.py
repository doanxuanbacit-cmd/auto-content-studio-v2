"""Bot Telegram: báo cáo, cảnh báo, hàng chờ đăng tay 1 chạm (nút ✅ Đã đăng / ⏭ Bỏ qua).
Không cần webhook: job publish đọc getUpdates mỗi lần chạy."""
from __future__ import annotations
import json
import os
from pathlib import Path

import requests

from .log import get_logger

log = get_logger("telegram")


class Telegram:
    def __init__(self, dry_run: bool = False):
        self.token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.chat = os.environ.get("TELEGRAM_CHAT_ID", "")
        self.dry = dry_run or not (self.token and self.chat)
        self.outbox: list[dict] = []   # dùng khi chạy thử/test

    def _api(self, method: str, **kw):
        r = requests.post(f"https://api.telegram.org/bot{self.token}/{method}", timeout=120, **kw)
        j = r.json()
        if not j.get("ok"):
            raise RuntimeError(f"telegram {method}: {j.get('description')}")
        return j["result"]

    def send(self, text: str, buttons: list[list[dict]] | None = None) -> None:
        msg = {"chat_id": self.chat, "text": text[:4000], "disable_web_page_preview": True}
        if buttons:
            msg["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        if self.dry:
            self.outbox.append({"type": "text", **msg}); log.info("[TG] %s", text[:300]); return
        self._api("sendMessage", data=msg)

    def send_video(self, path: Path, caption: str, buttons: list[list[dict]] | None = None) -> None:
        data = {"chat_id": self.chat, "caption": caption[:1000], "supports_streaming": "true"}
        if buttons:
            data["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        if self.dry:
            self.outbox.append({"type": "video", "path": str(path), **data}); log.info("[TG video] %s", caption[:120]); return
        size = Path(path).stat().st_size
        if size > 49 * 1024 * 1024:   # Bot API giới hạn ~50MB khi tải lên
            self.send(caption + "\n\n(Video >50MB, lấy trong Drive)", buttons); return
        with open(path, "rb") as fh:
            self._api("sendVideo", data=data, files={"video": fh})

    def updates(self, offset: int) -> list[dict]:
        if self.dry:
            return []
        return self._api("getUpdates", data={"offset": offset, "timeout": 0,
                                              "allowed_updates": json.dumps(["callback_query"])})

    def answer(self, callback_id: str, text: str) -> None:
        if not self.dry:
            self._api("answerCallbackQuery", data={"callback_query_id": callback_id, "text": text})
