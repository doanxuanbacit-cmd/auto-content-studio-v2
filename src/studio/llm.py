"""LLM: chỉ dùng Claude.
- Nguồn CHÍNH: lịch tự động (scheduled task) của gói Claude chạy 03:50, ghi GOI-VIDEO/YYYY-MM-DD.json lên Drive.
- Nguồn DỰ PHÒNG: Claude API (Messages API, có công cụ web_search), chỉ gọi cho phần còn thiếu, có trần chi tiêu/tháng.
Giá trong settings.toml [llm.prices] phải đối chiếu trang giá Anthropic khi đổi model."""
from __future__ import annotations
import json
import os
import re
from datetime import date

import requests

from .log import get_logger

log = get_logger("llm")


class LLMUnavailable(RuntimeError):
    pass


def extract_json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M)
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise ValueError("Không thấy JSON trong phản hồi")
    s = min(starts)
    e = text.rfind("}" if text[s] == "{" else "]")
    return json.loads(text[s:e + 1])


class ClaudeAPI:
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str, llm_cfg: dict, store=None):
        self.key, self.c, self.store = api_key, llm_cfg, store

    # ---- trần chi tiêu ----
    def _month(self) -> str:
        return date.today().strftime("%Y-%m")

    def spent(self) -> float:
        return float(self.store.kv_get(f"llm_cost:{self._month()}", 0.0)) if self.store else 0.0

    def _add_cost(self, model: str, usage: dict) -> float:
        p = self.c["prices"].get(model) or self.c["prices"]["default"]
        searches = (usage.get("server_tool_use") or {}).get("web_search_requests", 0)
        cost = (usage.get("input_tokens", 0) * p[0] + usage.get("output_tokens", 0) * p[1]) / 1e6 \
            + searches * self.c["prices"]["web_search_per_1k"] / 1000
        if self.store:
            self.store.kv_set(f"llm_cost:{self._month()}", round(self.spent() + cost, 4))
        return cost

    def _calls_today(self, day: str) -> int:
        return int(self.store.kv_get(f"llm_calls:{day}", 0)) if self.store else 0

    def generate(self, prompt: str, models: list[str], day: str, json_mode: bool = True, search: bool = False) -> str:
        if self.spent() >= self.c["monthly_budget_usd"]:
            raise LLMUnavailable(f"Đã chạm trần chi tiêu tháng {self.c['monthly_budget_usd']} US$")
        if self._calls_today(day) >= self.c["max_calls_per_day"]:
            raise LLMUnavailable("Đã hết số lượt gọi API tự đặt cho hôm nay")
        body = {"max_tokens": self.c["max_output_tokens"],
                "messages": [{"role": "user", "content": prompt + ("\n\nChỉ trả về JSON hợp lệ, không giải thích." if json_mode else "")}]}
        if search:
            body["tools"] = [{"type": self.c["web_search_tool"], "name": "web_search", "max_uses": self.c["max_searches"]}]
        last = None
        for m in models:
            try:
                if self.store:
                    self.store.kv_set(f"llm_calls:{day}", self._calls_today(day) + 1)
                r = requests.post(self.URL, json={**body, "model": m}, timeout=self.c["timeout_seconds"], headers={
                    "x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
                if r.status_code >= 400:
                    raise RuntimeError(f"{m}: HTTP {r.status_code} {r.text[:200]}")
                j = r.json()
                cost = self._add_cost(m, j.get("usage", {}))
                log.info("Claude API %s: %.4f US$ (tháng này %.2f US$)", m, cost, self.spent())
                text = "".join(b.get("text", "") for b in j.get("content", []) if b.get("type") == "text")
                if not text:
                    raise RuntimeError(f"{m}: phản hồi rỗng")
                return text
            except Exception as e:
                last = e
                log.warning("Claude API %s lỗi: %s", m, str(e)[:200])
        raise LLMUnavailable(f"Claude API lỗi: {last}")


class FakeLLM:
    """LLM giả cho chạy thử/test."""

    def __init__(self, fail: bool = False):
        self.fail, self.calls = fail, 0

    def spent(self) -> float:
        return 0.0

    def generate(self, prompt: str, models: list[str], day: str, json_mode: bool = True, search: bool = False) -> str:
        self.calls += 1
        if self.fail:
            raise LLMUnavailable("FakeLLM: giả lập lỗi")
        if "TASK:NEWS" in prompt:
            return json.dumps({"items": [{"title": f"Công cụ AI mới số {i}", "url": f"https://example.com/tin-{i}",
                                          "source": "example.com", "summary": f"Tóm tắt tin {i}."} for i in range(1, 9)]},
                              ensure_ascii=False)
        if "TASK:BMA" in prompt:
            slots = json.loads(prompt.split("SLOTS_JSON:")[1].split("\n")[0])
            return json.dumps({"scripts": [fake_bma(s, i) for i, s in enumerate(slots)] +
                               [fake_bma({"code": "DU-BI", "pillar": "p1"}, 90 + j) for j in range(3)]}, ensure_ascii=False)
        if "TASK:CN" in prompt:
            slots = json.loads(prompt.split("SLOTS_JSON:")[1].split("\n")[0])
            return json.dumps({"scripts": [fake_cn(s) for s in slots]}, ensure_ascii=False)
        if "TASK:LEGAL" in prompt:
            return json.dumps({"verdict": "PASS", "issues": []})
        return "{}"


def fake_bma(slot: dict, i: int) -> dict:
    return {"code": slot["code"], "pillar": slot["pillar"], "topic": f"Mẹo AI thử nghiệm {i}", "keyword": f"meo-thu-{i}",
            "hook_text": "Đừng viết báo cáo bằng tay",
            "scenes": [{"on_screen": "Đừng viết báo cáo bằng tay", "voice": "Đừng viết báo cáo bằng tay nữa, xem mẹo này."},
                       {"on_screen": "Mở Claude, dán dữ liệu", "voice": "Bạn mở Claude, dán số liệu tuần này vào."},
                       {"on_screen": "\"Tóm tắt thành 5 ý\"", "voice": "Gõ câu lệnh: tóm tắt thành năm ý, giữ số liệu quan trọng."},
                       {"on_screen": "Xong trong 1 phút", "voice": "Kết quả: bản tóm tắt gọn, bạn chỉ cần sửa giọng văn."}],
            "cta": "Lưu lại để dùng dần nha.", "sources": ["https://example.com/tin-1"],
            "caption_profile": "Mẹo mình dùng mỗi tuần để viết báo cáo nhanh hơn.",
            "caption_page": "Viết báo cáo nhanh bằng AI trong 1 phút.", "caption_tiktok": "Mẹo AI viết báo cáo",
            "title_shorts": "Viết báo cáo bằng AI trong 1 phút", "desc_shorts": "Câu lệnh trong video.", "has_map": False}


def fake_cn(slot: dict) -> dict:
    return {"code": slot["code"], "pillar": slot["kind"], "topic": f"{slot['kind']} thử nghiệm",
            "keyword": f"cn-{slot['code'].lower()}", "hook_text": "Món này có đáng mua không?",
            "ma_sp": [p["item_id"] for p in slot.get("products", [])],
            "scenes": [{"on_screen": "Tiếp thị liên kết", "voice": "Video có link tiếp thị liên kết. Món này có đáng mua không?"},
                       {"on_screen": "Ưu điểm", "voice": "Theo đánh giá người mua, pin dùng lâu và gọn nhẹ."},
                       {"on_screen": "Nhược điểm", "voice": "Nhược điểm là dây hơi ngắn."},
                       {"on_screen": "Ai nên mua", "voice": "Hợp với bạn cần đồ gọn để làm việc. Kênh chưa dùng thử, tổng hợp từ đánh giá."}],
            "cta": "Link ở bình luận ghim, là link tiếp thị liên kết.", "sources": [],
            "caption_page": "Lọc nhanh: có đáng mua không? (tiếp thị liên kết)",
            "caption_tiktok": "Có đáng mua không? Link tiếp thị liên kết",
            "title_shorts": "Có đáng mua không?", "desc_shorts": "Link tiếp thị liên kết trong mô tả.", "has_map": False}


def get_llm(cfg, store):
    if cfg.dry_run or os.environ.get("STUDIO_FAKE_LLM") == "1" or not os.environ.get("ANTHROPIC_API_KEY"):
        return FakeLLM()
    return ClaudeAPI(os.environ["ANTHROPIC_API_KEY"], cfg.settings["llm"], store)
