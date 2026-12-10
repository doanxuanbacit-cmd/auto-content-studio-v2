"""Thu tin AI (RSS dự phòng) và sản phẩm affiliate (Shopee Affiliate Open API hoặc KHO-LINK.csv).
KHÔNG cào trang Shopee: chỉ API chính thức hoặc danh sách anh Bắc/Claude Chrome duyệt trong KHO-LINK.csv."""
from __future__ import annotations
import csv
import hashlib
import io
import json
import os
import time
import xml.etree.ElementTree as ET
from datetime import date

import requests

from .llm import LLMUnavailable, extract_json
from .log import get_logger
from .models import NewsItem, Product
from .retry import check_response, with_retry

log = get_logger("collect")


# ---------------- Tin AI ----------------
def fetch_rss(urls: list[str], limit: int = 30, offline: bool = False) -> list[NewsItem]:
    if offline:
        return []
    out: list[NewsItem] = []
    for u in urls:
        try:
            r = requests.get(u, timeout=30, headers={"User-Agent": "auto-content-studio/1.0"})
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
            for it in root.iter():
                tag = it.tag.split("}")[-1]
                if tag not in ("item", "entry"):
                    continue
                def g(name):
                    for c in it:
                        if c.tag.split("}")[-1] == name:
                            return (c.text or c.attrib.get("href") or "").strip()
                    return ""
                link = g("link")
                title = g("title")
                if title and link:
                    out.append(NewsItem(title=title, url=link, source=u.split("/")[2],
                                        published=g("pubDate") or g("updated"), summary=(g("description") or g("summary"))[:400]))
        except Exception as e:
            log.warning("RSS lỗi %s: %s", u, e)
    return out[:limit]


NEWS_PROMPT = """TASK:NEWS
Tìm các tin, mẹo, repo/skill GitHub, công cụ AI mới trong 48 giờ qua, hữu ích cho người đi làm, người học,
doanh nghiệp nhỏ tại Việt Nam. Chỉ lấy tin có nguồn rõ ràng. Không lấy tin chính trị, tin đồn.
Trả về JSON: {"items":[{"title":"","url":"","source":"","summary":"(tiếng Việt, 1-2 câu)"}]} tối đa 12 mục."""


def collect_news(cfg, llm, day: str, primary_news: list[dict] | None = None, use_api: bool = False) -> list[NewsItem]:
    """Ưu tiên bản tin do lịch Claude 03:50 ghi trong GOI-VIDEO json; thiếu thì RSS; chỉ gọi Claude API (web_search)
    khi use_api=True (tức là lịch Claude không chạy) để tiết kiệm chi phí."""
    items = [NewsItem(title=d.get("title", ""), url=d.get("url", ""), source=d.get("source", ""), summary=d.get("summary", ""))
             for d in (primary_news or []) if str(d.get("url", "")).startswith("http")]
    if not items:
        items = fetch_rss(cfg.settings["news"]["rss"], offline=cfg.dry_run)
    if use_api:
        try:
            txt = llm.generate(NEWS_PROMPT, cfg.settings["llm"]["models_light"], day, search=True)
            for d in extract_json(txt).get("items", []):
                if d.get("url", "").startswith("http"):
                    items.append(NewsItem(title=d["title"], url=d["url"], source=d.get("source", ""), summary=d.get("summary", "")))
        except (LLMUnavailable, ValueError, json.JSONDecodeError) as e:
            log.warning("Claude API tìm tin lỗi, chỉ dùng RSS: %s", e)
    seen, uniq = set(), []
    for n in items:
        if n.url not in seen:
            seen.add(n.url); uniq.append(n)
    return uniq[: cfg.settings["news"]["max_items"]]


def news_markdown(day: str, items: list[NewsItem]) -> str:
    lines = [f"# Bản tin AI {day}", ""]
    for i, n in enumerate(items, 1):
        lines += [f"{i}. **{n.title}** – {n.source}", f"   {n.summary}", f"   Nguồn: {n.url}", ""]
    return "\n".join(lines)


# ---------------- Sản phẩm ----------------
class ShopeeAffiliateAPI:
    """Shopee Affiliate Open API (GraphQL). Chữ ký: SHA256(AppId + Timestamp + Payload + Secret).
    Cần đối chiếu tài liệu chính thức khi được Shopee cấp quyền; tên trường có thể khác theo phiên bản."""
    URL = "https://open-api.affiliate.shopee.vn/graphql"

    def __init__(self, app_id: str, secret: str):
        self.app_id, self.secret = app_id, secret

    @staticmethod
    def signature(app_id: str, ts: int, payload: str, secret: str) -> str:
        return hashlib.sha256(f"{app_id}{ts}{payload}{secret}".encode()).hexdigest()

    def query(self, gql: str, variables: dict | None = None) -> dict:
        payload = json.dumps({"query": gql, "variables": variables or {}}, separators=(",", ":"))
        ts = int(time.time())
        h = {"Content-Type": "application/json",
             "Authorization": f"SHA256 Credential={self.app_id}, Timestamp={ts}, "
                              f"Signature={self.signature(self.app_id, ts, payload, self.secret)}"}
        r = with_retry(lambda: check_response(requests.post(self.URL, data=payload, headers=h, timeout=60), "shopee"))
        j = r.json()
        if j.get("errors"):
            raise RuntimeError(f"shopee: {j['errors']}")
        return j["data"]

    def search(self, keyword: str, limit: int = 20) -> list[Product]:
        gql = """query($kw:String,$limit:Int){productOfferV2(keyword:$kw,sortType:2,limit:$limit){nodes{
          itemId productName priceMin ratingStar sales shopName shopType commissionRate offerLink imageUrl}}}"""
        nodes = self.query(gql, {"kw": keyword, "limit": limit})["productOfferV2"]["nodes"]
        today = date.today().isoformat()
        out = []
        for n in nodes:
            st = n.get("shopType") or []
            stype = "mall" if 1 in st or "1" in st else ("preferred" if (2 in st or "2" in st or 4 in st) else "normal")
            out.append(Product(item_id=str(n["itemId"]), name=n["productName"], price=float(n.get("priceMin") or 0),
                               rating=float(n.get("ratingStar") or 0), sales=int(n.get("sales") or 0),
                               shop_name=n.get("shopName", ""), shop_type=stype,
                               commission_rate=float(n.get("commissionRate") or 0), link=n["offerLink"],
                               category=keyword, checked_at=today, image_url=n.get("imageUrl", "")))
        return out


def parse_product_csv(text: str) -> list[Product]:
    """KHO-LINK.csv: ma_sp,ten_sp,nhom,nguon,link,da_dung_that,gia,diem,luot_ban,shop,loai_shop,hoa_hong,ngay_kiem_tra"""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        if not row.get("link", "").startswith("http"):
            continue
        try:
            out.append(Product(item_id=row["ma_sp"], name=row["ten_sp"], price=float(row.get("gia") or 0),
                               rating=float(row.get("diem") or 0), sales=int(float(row.get("luot_ban") or 0)),
                               shop_name=row.get("shop", ""), shop_type=row.get("loai_shop", "normal"),
                               commission_rate=float(row.get("hoa_hong") or 0), link=row["link"],
                               category=row.get("nhom", ""), checked_at=row.get("ngay_kiem_tra", ""),
                               tested=row.get("da_dung_that", "").strip().lower() in ("co", "có", "yes", "1")))
        except (KeyError, ValueError) as e:
            log.warning("Bỏ dòng KHO-LINK lỗi: %s", e)
    return out


def filter_products(products: list[Product], cfg, used_ids: set[str]) -> list[Product]:
    p = cfg.settings["products"]
    banned = [t.lower() for t in cfg.rules["restricted_product_terms"]]
    ok = [x for x in products
          if x.item_id not in used_ids
          and x.rating >= p["min_rating"] and x.sales >= p["min_sales"]
          and x.shop_type in p["allowed_shop_types"]
          and not any(b in (x.name + " " + x.category).lower() for b in banned)
          and x.checked_at]
    # Ưu tiên: uy tín -> đánh giá -> lượt bán -> hoa hồng (mục 1B)
    ok.sort(key=lambda x: (x.shop_type == "mall", x.rating, x.sales, x.commission_rate), reverse=True)
    return ok[: p["per_day_candidates"]]


def collect_products(cfg, blobs, used_ids: set[str]) -> list[Product]:
    src = cfg.settings["products"]["source"]
    items: list[Product] = []
    if src == "shopee_api" and os.environ.get("SHOPEE_AFF_APP_ID") and not cfg.dry_run:
        api = ShopeeAffiliateAPI(os.environ["SHOPEE_AFF_APP_ID"], os.environ["SHOPEE_AFF_SECRET"])
        for kw in cfg.settings["products"]["keywords"]:
            try:
                items += api.search(kw, 15)
            except Exception as e:
                log.warning("Shopee API lỗi '%s': %s", kw, e)
    else:
        text = blobs.get_text(cfg.settings["products"]["csv_name"])
        if text:
            items = parse_product_csv(text)
    return filter_products(items, cfg, used_ids)
