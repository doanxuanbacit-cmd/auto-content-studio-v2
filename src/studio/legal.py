"""Kiểm tra pháp lý tự động (mục 10 + 8.5B của CHIEN-LUOC-VIDEO_v2).
Quy tắc cứng chạy trước; LLM (nếu có) chỉ được HẠ kết quả xuống KHÔNG ĐẠT, không được nâng lên."""
from __future__ import annotations
import json
import re
import unicodedata

from .llm import LLMUnavailable, extract_json
from .models import Script

PHONE = re.compile(r"(?<!\d)(0|\+84)(\d[\s.-]?){8,10}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def norm(s: str) -> str:
    return unicodedata.normalize("NFC", s).lower()


def _has(text: str, terms: list[str]) -> list[str]:
    t = norm(text)
    hits = []
    for term in terms:
        k = norm(term)
        # khớp theo ranh giới từ để "bia" không bắt nhầm "biaxxx"; chấp nhận chữ có dấu
        if re.search(r"(?<![\wÀ-ỹ])" + re.escape(k) + r"(?![\wÀ-ỹ])", t):
            hits.append(term)
    return hits


def check_script(s: Script, rules: dict) -> dict:
    issues: list[str] = []
    text = s.all_text()
    for label, key in [("Thương hiệu cấm", "banned_brand_terms"), ("Cụm tuyệt đối hóa/hứa hẹn", "banned_claims"),
                       ("Nội dung an ninh mạng", "security_terms"), ("Chủ đề nhạy cảm", "sensitive_terms")]:
        hits = _has(text, rules[key])
        if hits:
            issues.append(f"{label}: {', '.join(hits)}")
    if PHONE.search(text) or EMAIL.search(text):
        issues.append("Có số điện thoại/email trong nội dung (dữ liệu cá nhân)")
    if s.group == "bma":
        if hits := _has(text, rules["cn_only_terms"]):
            issues.append(f"Trộn thương hiệu (BMA chứa {hits})")
        if s.pillar in ("p1", "p2", "p34") and not any(x.startswith("http") for x in s.sources):
            issues.append("Thiếu nguồn cho tin/mẹo")
    else:
        if hits := _has(text, rules.get("cn_forbidden_terms", rules["bma_only_terms"])):
            issues.append(f"Trộn thương hiệu (kênh affiliate chứa {hits})")
        first_voice = s.scenes[0].voice if s.scenes else ""
        if not _has(first_voice, rules["cn_disclosure_terms"]):
            issues.append("Thiếu câu 'tiếp thị liên kết' ở lời nói 3 giây đầu")
        for cap in (s.caption_page, s.caption_tiktok, s.desc_shorts):
            if cap and not _has(cap, rules["cn_disclosure_terms"]):
                issues.append("Caption thiếu chữ 'tiếp thị liên kết'"); break
        for p in s.products:
            if not p.checked_at:
                issues.append(f"Sản phẩm {p.item_id} thiếu ngày lấy số liệu")
            if _has(p.name + " " + p.category, rules["restricted_product_terms"]):
                issues.append(f"Sản phẩm {p.item_id} thuộc nhóm cấm/hạn chế quảng cáo")
            if not p.tested and norm(rules["cn_untested_phrase"]) not in norm(text):
                issues.append("Chưa dùng thử nhưng thiếu câu 'chưa dùng thử'")
        if s.pillar in ("review", "top3") and not s.products:
            issues.append("Review/Top 3 nhưng không gắn sản phẩm")
    if len(s.hook_text.split()) > rules["max_hook_words"]:
        issues.append(f"Hook chữ quá {rules['max_hook_words']} từ")
    if s.has_map:
        issues.append("Có bản đồ: pipeline tự động không dựng bản đồ – chuyển người duyệt (Hoàng Sa, Trường Sa)")
    if not s.ai_label:
        issues.append("Giọng VieNeu là giọng AI: phải bật nhãn nội dung AI")
    return {"verdict": "PASS" if not issues else "FAIL", "issues": issues, "by": "rules"}


LEGAL_PROMPT = """TASK:LEGAL
Bạn là người rà soát tuân thủ cho video ngắn tại Việt Nam (Luật Quảng cáo sửa đổi 2025, Luật BVQLNTD 2023,
Luật TMĐT 2025, an ninh mạng, dữ liệu cá nhân, sở hữu trí tuệ; chính sách Meta/TikTok/YouTube/Shopee Affiliate).
Chỉ trả JSON {"verdict":"PASS"|"FAIL","issues":["..."]}. FAIL nếu có: thông tin sai/thiếu nguồn, khẳng định tuyệt đối,
quảng cáo không minh bạch, hướng dẫn xâm phạm an ninh, dữ liệu cá nhân người khác, xúc phạm, chính trị.
KỊCH BẢN:
"""


def check_with_llm(s: Script, llm, models: list[str], day: str) -> dict | None:
    try:
        txt = llm.generate(LEGAL_PROMPT + json.dumps(s.to_dict(), ensure_ascii=False)[:12000], models, day)
        j = extract_json(txt)
        return {"verdict": j.get("verdict", "PASS"), "issues": j.get("issues", []), "by": "llm"}
    except (LLMUnavailable, ValueError):
        return None


def legal_check(s: Script, rules: dict, llm=None, models: list[str] | None = None, day: str = "") -> dict:
    res = check_script(s, rules)
    if res["verdict"] == "PASS" and llm is not None and models:
        extra = check_with_llm(s, llm, models, day)
        if extra and extra["verdict"] == "FAIL":
            res = {"verdict": "FAIL", "issues": ["(LLM) " + i for i in extra["issues"]], "by": "rules+llm"}
    return res
