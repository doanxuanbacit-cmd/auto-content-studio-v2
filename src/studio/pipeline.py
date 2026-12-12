"""Các bước của quy trình khép kín. Mỗi bước độc lập, chạy được lại (idempotent) và ghi nhật ký."""
from __future__ import annotations
import csv
import io
import json
import tempfile
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

from . import planner
from .blobs import get_blobs
from .collect import collect_news, collect_products, news_markdown
from .config import Config
from .google_auth import access_token
from .legal import legal_check
from .llm import get_llm
from .log import get_logger
from .models import NewsItem, Product, Script
from .publishers import (FacebookPageReels, Result, TikTok, YouTubeShorts, manual_buttons, manual_text)
from .render import qa_video, render_script
from .engines import render_any
from .store import get_store
from .telegram import Telegram
from .tts import get_tts

log = get_logger("pipeline")


class Studio:
    def __init__(self, cfg: Config, store=None, blobs=None, llm=None, tts=None, telegram=None):
        self.cfg = cfg
        self.store = store or get_store(cfg)
        self.blobs = blobs or get_blobs(cfg)
        self.llm = llm or get_llm(cfg, self.store)
        self._tts = tts
        self.tg = telegram or Telegram(dry_run=cfg.dry_run)

    @property
    def tts(self):
        if self._tts is None:
            self._tts = get_tts(self.cfg)
        return self._tts

    def now(self) -> datetime:
        return datetime.now(self.cfg.tz)

    def event(self, level: str, stage: str, msg: str, data: dict | None = None, notify: bool = False):
        getattr(log, "error" if level == "error" else "warning" if level == "warn" else "info")(f"[{stage}] {msg}")
        self.store.log_event(level, stage, msg, data)
        if notify:
            self.tg.send(("⚠️ " if level != "info" else "") + f"[{stage}] {msg}")

    # ---------------- 1. Thu thập ----------------
    def collect(self, day: str) -> dict:
        news = collect_news(self.cfg, self.llm, day)          # RSS (nhẹ); bản tin chính do lịch Claude 03:50 ghi
        self.store.kv_set(f"news:{day}", [asdict(n) for n in news])
        self.blobs.put_text(news_markdown(day, news), f"BAN-TIN/{day}_ban-tin-AI.md")
        since = (date.fromisoformat(day) - timedelta(days=self.cfg.settings["general"]["dedupe_days"])).isoformat()
        used = set()
        for r in self.store.recent_published(since):
            used.update(r.get("product_ids", []))
        products = collect_products(self.cfg, self.blobs, used)
        self.store.kv_set(f"products:{day}", [asdict(p) for p in products])
        buf = io.StringIO(); w = csv.writer(buf)
        w.writerow(["ma_sp", "ten_sp", "diem", "luot_ban", "gia", "shop", "loai_shop", "hoa_hong", "ngay_kiem_tra", "link"])
        for p in products:
            w.writerow([p.item_id, p.name, p.rating, p.sales, p.price, p.shop_name, p.shop_type, p.commission_rate, p.checked_at, p.link])
        self.blobs.put_text(buf.getvalue(), f"CHON-NGON/{day}_san-pham.csv")
        self.event("info", "collect", f"{len(news)} tin, {len(products)} sản phẩm đạt tiêu chí")
        if self.cfg.settings["schedule"].get("cn") and len(products) < 3:   # chỉ cảnh báo khi Deal Ngon đang chạy
            self.event("warn", "collect", "Ít hơn 3 sản phẩm đạt tiêu chí: Deal Ngon Mỗi Ngày sẽ chuyển sang video mẹo. "
                                          "Cập nhật KHO-LINK.csv hoặc bật Shopee Affiliate Open API.", notify=True)
        return {"news": len(news), "products": len(products)}

    # ---------------- 2. Lập kế hoạch + kịch bản + pháp lý ----------------
    def load_primary(self, day: str) -> dict | None:
        """Đọc GOI-VIDEO/YYYY-MM-DD.json do lịch Claude 03:50 ghi. Sai khuôn -> None (dùng dự phòng)."""
        key = self.cfg.settings["llm"]["primary_json"].format(day=day)
        try:
            text = self.blobs.get_text(key)
        except Exception as e:
            self.event("warn", "plan", f"Không đọc được {key}: {e}"); return None
        if not text:
            self.event("warn", "plan", f"Chưa có {key} (lịch Claude 03:50 chưa chạy?) -> dùng Claude API dự phòng", notify=True)
            return None
        try:
            doc = json.loads(text)
            assert isinstance(doc.get("scripts"), list) and doc.get("ngay") == day
            return doc
        except Exception as e:
            self.event("warn", "plan", f"{key} sai khuôn ({e}) -> dùng Claude API dự phòng", notify=True)
            return None

    def plan(self, day: str) -> list[dict]:
        primary = self.load_primary(day)
        news = collect_news(self.cfg, self.llm, day, primary_news=(primary or {}).get("ban_tin"),
                            use_api=primary is None and not self.cfg.dry_run)
        if not news:
            news = [NewsItem(**d) for d in self.store.kv_get(f"news:{day}", [])]
        self.blobs.put_text(news_markdown(day, news), f"BAN-TIN/{day}_ban-tin-AI.md")
        products = [Product(**d) for d in self.store.kv_get(f"products:{day}", [])]
        scripts = planner.plan_day(self.cfg, self.store, self.llm, day, news, products, primary)
        src = {}
        for sc in scripts:
            src[sc.origin] = src.get(sc.origin, 0) + 1
        self.store.kv_set(f"plan_sources:{day}", src)
        items, rows = [], []
        for sc in scripts:
            item = {"id": f"{day}:{sc.code}", "day": day, "code": sc.code, "group": sc.group,
                    "status": "planned" if sc.legal["verdict"] == "PASS" else "legal_fail",
                    "script": sc.to_dict(), "video_ref": "", "qa": [], "updated_at": self.now().isoformat()}
            self.store.upsert_item(item); items.append(item)
            self.blobs.put_text(script_markdown(sc), f"KICH-BAN/{day}/{sc.code}.md")
            rows.append(goi_row(sc, item["status"]))
            if item["status"] == "legal_fail":
                self.event("warn", "legal", f"{sc.code} KHÔNG ĐẠT: {'; '.join(sc.legal['issues'])}", notify=True)
        self.blobs.put_text(rows_to_csv(rows), f"GOI-VIDEO/{day}_trang-thai.csv")
        self.blobs.put_text(legal_csv(scripts), f"PHAP-LY/{day}_kiem-tra.csv")
        all_posts = [p for sc in scripts for p in planner.build_posts(self.cfg, sc, f"{day}:{sc.code}", day)]
        for err in planner.validate_schedule(self.cfg, all_posts):
            self.event("warn", "schedule", err)
        self.event("info", "plan", f"{len(scripts)} kịch bản; {sum(i['status'] == 'planned' for i in items)} đạt pháp lý")
        return items

    # ---------------- 3. Dựng theo lô ----------------
    def render(self, day: str, batch: str) -> dict:
        codes = self.cfg.settings["batches"][batch]
        done, replaced, missing = 0, 0, []
        for code in codes:
            item = self.store.get_item(f"{day}:{code}")
            if not item:
                missing.append(code); continue
            if item["status"] in ("ready", "published"):
                continue
            ok = False
            if item["status"] == "planned":
                ok = self._render_item(item)
            if not ok:
                ok = self._use_backup(item)
                replaced += ok
            if ok:
                done += 1
                self._create_posts(self.store.get_item(item["id"]))
            else:
                missing.append(code)
        if batch == str(max(map(int, self.cfg.settings["batches"]))):
            self.refill_backups(day)
        if missing:
            self.event("warn", "render", f"Lô {batch}: thiếu {', '.join(missing)} (không đủ video, đã áp dụng mục 3.4)", notify=True)
        self.event("info", "render", f"Lô {batch}: {done} video sẵn sàng ({replaced} lấy từ kho dự phòng)")
        return {"done": done, "replaced": replaced, "missing": missing}

    def _render_item(self, item: dict) -> bool:
        sc = Script.from_dict(item["script"])
        try:
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / f"{sc.code}.mp4"
                info = render_any(self.cfg, sc, self.tts, out, store=self.store, day=item["day"], ffmpeg_fn=render_script)
                errs = qa_video(self.cfg, info) + list((info.get("qa_v3") or {}).get("loi") or [])
                if info.get("fallbacks"):
                    self.event("warn", "render", f"{sc.code}: rơi xuống engine {info['engine']} "
                               f"({'; '.join(f['engine'] + ': ' + f['loi'][:120] for f in info['fallbacks'])})", notify=True)
                if errs:
                    raise RuntimeError("QA: " + "; ".join(errs))
                ref = self.blobs.put(out, f"VIDEO/{item['day']}/{sc.code}.mp4")
            item.update(status="ready", video_ref=ref, qa=[], render_info=info,   # engine nằm trong render_info["engine"]; bảng studio_items không có cột render_engine
                        updated_at=self.now().isoformat())
            self.store.upsert_item(item)
            return True
        except Exception as e:
            item.update(status="render_fail", qa=[str(e)[:500]], updated_at=self.now().isoformat())
            self.store.upsert_item(item)
            self.event("error", "render", f"{sc.code} lỗi dựng: {str(e)[:300]}")
            return False

    def _use_backup(self, item: dict) -> bool:
        for b in self.store.list_backups(item["group"]):
            sc = Script.from_dict(b["script"])
            # sản phẩm trong video dự phòng: số liệu quá 3 ngày thì bỏ (mục 3.3)
            stale = any(p.checked_at and (date.fromisoformat(item["day"]) - date.fromisoformat(p.checked_at)).days > 3
                        for p in sc.products)
            if stale:
                self.store.delete_backup(b["id"]); continue
            sc.code = item["code"]
            res = legal_check(sc, self.cfg.rules)
            if res["verdict"] != "PASS":
                self.store.delete_backup(b["id"]); continue
            sc.legal, sc.origin = res, "backup"
            item.update(status="ready", script=sc.to_dict(), video_ref=b["video_ref"], from_backup=b["id"],
                        updated_at=self.now().isoformat())
            self.store.upsert_item(item)
            self.store.delete_backup(b["id"])
            self.event("info", "backup", f"{item['code']} dùng video dự phòng {b['id']}")
            return True
        return False

    def refill_backups(self, day: str) -> int:
        made = 0
        for group, key in (("bma", "min_bma"), ("cn", "min_cn")):
            need = self.cfg.settings["backup"][key] - len(self.store.list_backups(group))
            for i in range(max(0, need)):
                sc = evergreen_script(self.cfg, group, day, i)
                sc.legal = legal_check(sc, self.cfg.rules)
                if sc.legal["verdict"] != "PASS":
                    self.event("warn", "backup", f"Dự phòng {group} không đạt pháp lý: {sc.legal['issues']}")
                    continue
                try:
                    with tempfile.TemporaryDirectory() as td:
                        out = Path(td) / "b.mp4"
                        info = render_any(self.cfg, sc, self.tts, out, store=self.store, day=day, ffmpeg_fn=render_script)
                        if errs := qa_video(self.cfg, info) + list((info.get("qa_v3") or {}).get("loi") or []):
                            self.event("warn", "backup", f"Dự phòng {group} lỗi QA: {errs}")
                            continue
                        bid = f"{group}-{day}-{i}"
                        ref = self.blobs.put(out, f"DU-PHONG/{group.upper()}/{bid}.mp4")
                    self.store.upsert_backup({"id": bid, "group": group, "script": sc.to_dict(), "video_ref": ref,
                                              "created_at": self.now().isoformat()})
                    made += 1
                except Exception as e:
                    self.event("error", "backup", f"Dựng dự phòng lỗi: {e}")
        if made:
            self.event("info", "backup", f"Bổ sung {made} video dự phòng")
        return made

    def _create_posts(self, item: dict) -> None:
        sc = Script.from_dict(item["script"])
        for p in planner.build_posts(self.cfg, sc, item["id"], item["day"]):
            if not self.store.get_post(p["id"]):
                self.store.upsert_post(p)

    # ---------------- 4. Đăng ----------------
    def publish(self, now: datetime | None = None) -> dict:
        now = now or self.now()
        self.handle_telegram_callbacks()
        tol = timedelta(minutes=self.cfg.settings["general"]["late_tolerance_minutes"])
        stats = {"published": 0, "manual": 0, "failed": 0, "missed": 0, "waiting": 0}
        pending = self.store.posts_by_status(["pending", "retry"])
        by_item: dict[str, list[dict]] = {}
        for p in pending:
            by_item.setdefault(p["item_id"], []).append(p)
        import os
        force = os.environ.get("STUDIO_FORCE_DUE") == "1" and self.visibility() != "public"   # chỉ cho chạy thử nháp
        for p in sorted(pending, key=lambda x: x["due_at"]):
            due = datetime.fromisoformat(p["due_at"])
            if due > now and not force:
                continue
            if now - due > tol and not force:
                p.update(status="missed", error="Quá giờ đăng"); self.store.upsert_post(p); stats["missed"] += 1
                self.event("warn", "publish", f"Bỏ lượt {p['id']} vì quá giờ {tol}", notify=True); continue
            # trang cá nhân trước Page: Page chờ tới khi lượt trang cá nhân đã gửi/đăng
            if p["channel"].startswith("fb_page"):
                prof = self.store.get_post(f"{p['item_id']}:fb_profile")
                if prof and prof["status"] in ("pending", "retry"):
                    stats["waiting"] += 1; continue
            item = self.store.get_item(p["item_id"])
            res = self._publish_one(p, item)
            p["attempts"] = p.get("attempts", 0) + 1
            if res.status == "failed":
                p.update(status="retry" if p["attempts"] < self.cfg.settings["general"]["max_attempts"] else "failed",
                         error=res.note[:500])
                stats["failed"] += 1
                if p["status"] == "failed":
                    self.event("error", "publish", f"{p['id']} thất bại sau {p['attempts']} lần: {res.note[:200]}", notify=True)
            else:
                p.update(status=res.status, remote_id=res.remote_id, error=res.note, published_at=now.isoformat())
                stats["published" if res.status == "published" else "manual"] += 1
                self._mark_published(item, p)
            self.store.upsert_post(p)
        return stats

    def _publish_one(self, p: dict, item: dict) -> Result:
        ch = self.cfg.channel(p["channel"])
        sc = item["script"]
        mode = ch["mode"]
        try:
            with tempfile.TemporaryDirectory() as td:
                video = self.blobs.get(item["video_ref"], Path(td) / "v.mp4")
                if self.cfg.dry_run:
                    if mode == "manual":
                        self.tg.send_video(video, manual_text(ch["label"], p, item), manual_buttons(p["id"]))
                        return Result("manual_sent", note="dry-run")
                    return Result("published" if mode in ("api", "direct") else "inbox_sent", f"DRY-{p['id']}", "dry-run")
                if mode == "manual":
                    self.tg.send_video(video, manual_text(ch["label"], p, item), manual_buttons(p["id"]))
                    return Result("manual_sent")
                private = self.visibility() != "public"
                if p["channel"].startswith("fb_page"):
                    pub = FacebookPageReels(Config.secret(ch["page_id_env"]), Config.secret(ch["token_env"]))
                    res = pub.publish(video, p["caption"], "" if private else sc.get("comment_link", ""), draft=private)
                elif p["channel"].startswith("youtube"):
                    res = YouTubeShorts(ch["refresh_env"]).publish(video, sc["title_shorts"] or sc["topic"], p["caption"],
                                                                    synthetic=sc.get("ai_label", True), private=private)
                elif p["channel"].startswith("tiktok"):
                    res = TikTok(self.store, ch["token_key"]).publish(video, p["caption"], mode,
                                                                      is_aigc=sc.get("ai_label", True), commercial=item["group"] == "cn")
                    if res.status == "inbox_sent":
                        self.tg.send(manual_text(ch["label"], p, item) + "\n\n" + res.note, manual_buttons(p["id"]))
                else:
                    return Result("failed", note=f"Kênh lạ {p['channel']}")
                if res.note:
                    self.event("info", "publish", f"{p['id']}: {res.note}")
                return res
        except Exception as e:
            return Result("failed", note=str(e))

    def visibility(self) -> str:
        import os
        return os.environ.get("STUDIO_VISIBILITY") or self.cfg.settings["publish"]["visibility"]

    def _mark_published(self, item: dict, post: dict) -> None:
        if item.get("status") != "published":
            sc = item["script"]
            self.store.add_published({"day": item["day"], "item_id": item["id"], "keyword": sc["keyword"],
                                      "topic": sc["topic"], "template": sc["template"], "group": item["group"],
                                      "product_ids": [p["item_id"] for p in sc.get("products", [])]})
            item["status"] = "published"; self.store.upsert_item(item)

    def handle_telegram_callbacks(self) -> int:
        offset = int(self.store.kv_get("tg_offset", 0))
        n = 0
        for u in self.tg.updates(offset):
            offset = max(offset, u["update_id"] + 1)
            cb = u.get("callback_query")
            if not cb or str(cb.get("message", {}).get("chat", {}).get("id")) != str(self.tg.chat):
                continue
            action, _, pid = cb.get("data", "").partition("|")
            post = self.store.get_post(pid)
            if post:
                post["status"] = "done" if action == "done" else "skipped"
                post["confirmed_at"] = self.now().isoformat()
                self.store.upsert_post(post); n += 1
                self.tg.answer(cb["id"], "Đã ghi nhận")
        self.store.kv_set("tg_offset", offset)
        return n

    # ---------------- 5. Số liệu ----------------
    def metrics(self) -> int:
        since = (self.now() - timedelta(days=2)).isoformat()
        rows = []
        for p in self.store.posts_by_status(["published"]):
            if p.get("published_at", "") < since or not p.get("remote_id") or p["remote_id"].startswith("DRY"):
                continue
            try:
                ch = self.cfg.channel(p["channel"])
                if p["channel"].startswith("fb_page"):
                    j = requests.get(f"https://graph.facebook.com/v21.0/{p['remote_id']}/video_insights",
                                     params={"access_token": Config.secret(ch["token_env"])}, timeout=60).json()
                    vals = {d["name"]: (d.get("values") or [{}])[0].get("value") for d in j.get("data", [])}
                elif p["channel"].startswith("youtube"):
                    j = requests.get("https://www.googleapis.com/youtube/v3/videos",
                                     params={"part": "statistics", "id": p["remote_id"]},
                                     headers={"Authorization": "Bearer " + access_token(ch["refresh_env"])}, timeout=60).json()
                    vals = (j.get("items") or [{}])[0].get("statistics", {})
                else:
                    continue
                rows.append({"ts": datetime.now(timezone.utc).isoformat(), "post_id": p["id"], "channel": p["channel"],
                             "values": vals})
            except Exception as e:
                self.event("warn", "metrics", f"{p['id']}: {e}")
        self.store.add_metrics(rows)
        return len(rows)

    # ---------------- 6. Báo cáo Telegram ----------------
    def report(self, kind: str, day: str | None = None) -> str:
        now = self.now()
        day = day or now.date().isoformat()
        lines = [f"{'🌅 BÁO CÁO 7:00' if kind == 'morning' else '🌙 BÁO CÁO 20:00'} – {day}"
                 + (" · CHẾ ĐỘ NHÁP/RIÊNG TƯ" if self.visibility() != "public" else "")]
        src = self.store.kv_get(f"plan_sources:{day}", {})
        if src:
            lines.append("Nguồn kịch bản: " + ", ".join(f"{k}: {v}" for k, v in src.items()))
        spent = self.llm.spent() if hasattr(self.llm, "spent") else 0
        lines.append(f"Chi phí Claude API tháng này: {spent:.2f} US$ / trần {self.cfg.settings['llm']['monthly_budget_usd']} US$")
        items = self.store.get_items(day)
        st = {}
        for it in items:
            st[it["status"]] = st.get(it["status"], 0) + 1
        per_day = sum(len(v) for v in self.cfg.settings["schedule"].values())
        lines.append(f"Video hôm nay: {len(items)}/{per_day} · " + ", ".join(f"{k}: {v}" for k, v in sorted(st.items())))
        posts = [p for p in self.store.posts_by_status(["pending", "retry", "published", "manual_sent", "inbox_sent",
                                                        "done", "failed", "missed", "skipped"]) if p.get("day") == day]
        ps = {}
        for p in posts:
            ps[p["status"]] = ps.get(p["status"], 0) + 1
        lines.append("Lượt đăng: " + (", ".join(f"{k}: {v}" for k, v in sorted(ps.items())) or "chưa có"))
        waiting = [p for p in posts if p["status"] in ("manual_sent", "inbox_sent")]
        if waiting:
            lines.append(f"⏳ Chờ anh bấm đăng tay: {len(waiting)} (xem tin 📌 phía trên)")
        fails = [it for it in items if it["status"] in ("legal_fail", "render_fail")]
        for it in fails:
            reasons = it["script"].get("legal", {}).get("issues") or it.get("qa") or []
            lines.append(f"❌ {it['code']}: {'; '.join(reasons)[:200]}")
        since = (now - timedelta(hours=24)).astimezone(timezone.utc).isoformat()
        # Mỗi lần đo là ảnh chụp số liệu trọn đời của bài -> chỉ lấy lần đo mới nhất của từng bài rồi mới cộng các bài.
        latest: dict[str, dict] = {}
        for m in self.store.metrics_since(since):
            k0 = str(m.get("post_id"))
            if k0 not in latest or str(m.get("ts", "")) >= str(latest[k0].get("ts", "")):
                latest[k0] = m
        agg: dict[str, dict] = {}
        cnt: dict[str, dict] = {}
        for m in latest.values():
            a = agg.setdefault(m["channel"], {})
            c = cnt.setdefault(m["channel"], {})
            for k, v in (m.get("values") or {}).items():
                try:
                    a[k] = a.get(k, 0) + float(v)
                    c[k] = c.get(k, 0) + 1
                except (TypeError, ValueError):
                    pass
        if agg:
            lines.append("📊 Số liệu (API, các bài 2 ngày gần nhất):")
            for ch, vals in agg.items():
                parts = []
                for k, v in list(vals.items())[:4]:
                    if "avg" in k:                      # trung bình: không cộng dồn
                        v = v / max(cnt[ch].get(k, 1), 1)
                    if "time" in k and ch.startswith("fb_page"):   # Facebook trả mili-giây
                        parts.append(f"{k}={v / 1000:.0f}s")
                    else:
                        parts.append(f"{k}={int(v)}")
                lines.append(f" • {self.cfg.channel(ch)['label']}: {', '.join(parts)}")
        errs = [e for e in self.store.events_since(since) if e["level"] == "error"]
        if errs:
            lines.append(f"🛠 Lỗi 24h: {len(errs)} (mới nhất: {errs[-1]['message'][:120]})")
        kho = f"Kho dự phòng: BMA {len(self.store.list_backups('bma'))}"
        if self.cfg.settings.get("backup", {}).get("min_cn", 0):
            kho += f", CN {len(self.store.list_backups('cn'))}"
        lines.append(kho)
        text = "\n".join(lines)
        self.tg.send(text)
        return text


# ---------------- tiện ích ----------------
def script_markdown(sc: Script) -> str:
    out = [f"# {sc.code} – {sc.topic}", f"Trụ cột: {sc.pillar} · Template: {sc.template} · Nguồn kịch bản: {sc.origin}",
           f"HOOK (chữ): {sc.hook_text}", ""]
    for i, s in enumerate(sc.scenes, 1):
        out += [f"CẢNH {i} [{s.on_screen}]", f"  Lời: {s.voice}"]
    out += ["", f"CTA: {sc.cta}", f"NGUỒN: {' '.join(sc.sources) or '-'}", f"NHÃN AI: {'có' if sc.ai_label else 'không'}",
            f"BẢN ĐỒ: {'có' if sc.has_map else 'không'}", "",
            f"KIỂM TRA PHÁP LÝ: {sc.legal.get('verdict')} {'; '.join(sc.legal.get('issues', []))}"]
    if sc.comment_link:
        out += ["", "BÌNH LUẬN GHIM:", sc.comment_link]
    return "\n".join(out)


GOI_COLS = ["ma_video", "nhom", "tru_cot", "chu_de", "nguon", "template", "caption_ca_nhan", "caption_page", "caption_tiktok",
            "tieu_de_shorts", "co_link", "ma_sp", "binh_luan_dau", "nhan_AI", "co_ban_do", "phap_ly", "ly_do_phap_ly", "trang_thai"]


def goi_row(sc: Script, status: str) -> list:
    return [sc.code, sc.group.upper(), sc.pillar, sc.topic, " ".join(sc.sources), sc.template, sc.caption_profile, sc.caption_page,
            sc.caption_tiktok, sc.title_shorts, "co" if sc.comment_link else "khong", " ".join(p.item_id for p in sc.products),
            sc.comment_link, "co" if sc.ai_label else "khong", "co" if sc.has_map else "khong",
            "DAT" if sc.legal.get("verdict") == "PASS" else "KHONG_DAT", "; ".join(sc.legal.get("issues", [])), status]


def rows_to_csv(rows: list[list]) -> str:
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(GOI_COLS); w.writerows(rows); return buf.getvalue()


def legal_csv(scripts: list[Script]) -> str:
    buf = io.StringIO(); w = csv.writer(buf); w.writerow(["ma_video", "ket_qua", "ly_do", "kiem_boi"])
    for s in scripts:
        w.writerow([s.code, s.legal.get("verdict"), "; ".join(s.legal.get("issues", [])), s.legal.get("by")])
    return buf.getvalue()


EVERGREEN_BMA = [
    ("Viết email gọn bằng AI", ["Dán email nháp vào ChatGPT.", "Gõ: viết lại ngắn gọn, lịch sự, giữ ý chính.", "Đọc lại, sửa tên và số liệu cho đúng."]),
    ("Tóm tắt tài liệu dài", ["Tải file lên Claude hoặc Gemini.", "Gõ: tóm tắt năm ý chính, ghi rõ trang.", "Hỏi tiếp phần bạn cần đào sâu."]),
    ("Lập kế hoạch tuần bằng AI", ["Liệt kê việc cần làm trong tuần.", "Gõ: xếp theo mức gấp và quan trọng.", "Giữ ba việc lớn nhất mỗi ngày."]),
    ("AI agent là gì", ["Chatbot trả lời câu hỏi.", "Agent tự làm nhiều bước: tìm, viết, gửi.", "Doanh nghiệp dùng agent cho việc lặp lại."]),
    ("Câu lệnh nhập vai phản biện", ["Gõ: đóng vai khách hàng khó tính.", "Dán ý tưởng của bạn vào.", "AI chỉ ra điểm yếu để bạn sửa trước."]),
]
EVERGREEN_CN = [
    ("Mẹo đọc đánh giá Shopee", ["Lọc đánh giá có hình ảnh.", "Đọc đánh giá ba sao để thấy nhược điểm.", "So sánh ảnh người mua với ảnh shop."]),
    ("Mẹo chọn shop uy tín", ["Xem shop có nhãn Mall hoặc Yêu Thích không.", "Xem tỷ lệ phản hồi tin nhắn.", "Đọc chính sách đổi trả trước khi mua."]),
    ("Mẹo kiểm tra giá trước khi mua", ["Xem lịch sử giá nếu có.", "So sánh cùng mẫu ở vài shop.", "Tính cả phí vận chuyển và mã giảm."]),
    ("Mẹo mua đồ công nghệ", ["Đọc kỹ thông số và cổng kết nối.", "Hỏi shop về bảo hành.", "Giữ hộp và hóa đơn khi nhận hàng."]),
    ("Mẹo tránh mua nhầm", ["Kiểm tra phân loại màu, kích cỡ.", "Chụp màn hình đơn hàng.", "Quay video lúc mở hộp."]),
]


def evergreen_script(cfg, group: str, day: str, i: int) -> Script:
    from .models import Scene
    pool = EVERGREEN_BMA if group == "bma" else EVERGREEN_CN
    k = (date.fromisoformat(day).toordinal() + i) % len(pool)
    title, steps = pool[k]
    if group == "bma":
        scenes = ([Scene(title, f"{title}. Mình chỉ bạn làm trong ba bước, xem hết là làm được ngay.")]
                  + [Scene(f"Bước {j + 1}", f"Bước {j + 1}. {s}") for j, s in enumerate(steps)]
                  + [Scene("Thử ngay hôm nay", "Bạn thử ngay với việc đang làm, rồi kể mình nghe kết quả ở phần bình luận nhé.")])
        sc = Script(code="DU-PHONG", group="bma", pillar="p0", topic=title,  # p0 = mẹo phổ thông, không dựa tin tức
                    keyword=planner.slugify(title), template=f"BMA-T{i % 3 + 1}", hook_text=title, scenes=scenes,
                    cta="Lưu lại để dùng dần.", caption_profile=f"{title} – mẹo mình dùng thường xuyên.",
                    caption_page=title, caption_tiktok=title, title_shorts=title, desc_shorts=title, origin="backup")
    else:
        scenes = ([Scene(title, f"Video của kênh tiếp thị liên kết. {title}, ba điều nên làm trước khi bấm mua.")]
                  + [Scene(f"Mẹo {j + 1}", f"Mẹo {j + 1}. {s}") for j, s in enumerate(steps)]
                  + [Scene("Lưu lại", "Lưu video này lại, lần sau mua sắm mở ra xem để khỏi mua nhầm nhé.")])
        sc = Script(code="DU-PHONG", group="cn", pillar="meo", topic=title, keyword=planner.slugify(title),
                    template=f"CN-T{i % 3 + 1}", hook_text=title, scenes=scenes, cta="Lưu lại khi đi mua sắm.",
                    caption_page=f"{title} (kênh tiếp thị liên kết)", caption_tiktok=f"{title} – kênh tiếp thị liên kết",
                    title_shorts=title, desc_shorts="Kênh tiếp thị liên kết Shopee.", origin="backup")
    planner.finalize_captions(sc, cfg)
    return sc
