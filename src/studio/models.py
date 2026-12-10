from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class NewsItem:
    title: str
    url: str
    source: str
    published: str = ""
    summary: str = ""


@dataclass
class Product:
    item_id: str
    name: str
    price: float
    rating: float
    sales: int
    shop_name: str
    shop_type: str            # mall | preferred | normal
    commission_rate: float
    link: str                 # link affiliate do Shopee tạo
    category: str = ""
    checked_at: str = ""      # ngày lấy số liệu (bắt buộc hiển thị trong video)
    tested: bool = False      # kênh đã dùng thử thật chưa
    image_url: str = ""


@dataclass
class Scene:
    on_screen: str            # chữ lớn trên màn hình
    voice: str                # lời đọc (cũng là phụ đề)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Script:
    code: str                 # BMA-01 ...
    group: str                # bma | cn
    pillar: str               # p1..p5 / meo, review, top3
    topic: str
    keyword: str
    template: str             # BMA-T1..T3 / CN-T1..T3
    hook_text: str
    scenes: list[Scene]
    cta: str
    sources: list[str] = field(default_factory=list)
    products: list[Product] = field(default_factory=list)
    caption_profile: str = ""
    caption_page: str = ""
    caption_tiktok: str = ""
    title_shorts: str = ""
    desc_shorts: str = ""
    comment_link: str = ""
    ai_label: bool = True
    has_map: bool = False
    legal: dict[str, Any] = field(default_factory=dict)
    origin: str = "llm"       # llm | offline | backup
    extra: dict[str, Any] = field(default_factory=dict)   # trường GOI-VIDEO v3 cấp kịch bản (dang, bang_mau, lop_phu, cai_moc, glossary...)

    def all_text(self) -> str:
        parts = [self.topic, self.hook_text, self.cta, self.caption_profile, self.caption_page,
                 self.caption_tiktok, self.title_shorts, self.desc_shorts, self.comment_link]
        for s in self.scenes:
            parts += [s.on_screen, s.voice]
        return "\n".join(p for p in parts if p)

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Script":
        d = dict(d)
        d["scenes"] = [Scene(**s) for s in d.get("scenes", [])]
        d["products"] = [Product(**p) for p in d.get("products", [])]
        known = set(Script.__dataclass_fields__)
        extra = dict(d.pop("extra", {}) or {})
        for k in [k for k in d if k not in known]:
            extra[k] = d.pop(k)
        return Script(**d, extra=extra)
