"""Dòng lệnh: python -m studio <bước> [--dry-run] [--date YYYY-MM-DD] [--batch N]
Bước: collect | plan | render | publish | metrics | report | backup | simulate | tu-cuu"""
from __future__ import annotations
import argparse
import json
import os
from datetime import datetime, timedelta

from .config import load_config
from .log import get_logger

log = get_logger("cli")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="studio")
    ap.add_argument("stage", choices=["collect", "plan", "render", "publish", "metrics", "report", "backup", "simulate", "tu-cuu"])
    ap.add_argument("--dry-run", action="store_true", help="Không gọi API thật, không đăng thật")
    ap.add_argument("--date", help="Ngày nội dung (mặc định: hôm nay giờ VN; collect/plan sau 18h dùng ngày mai)")
    ap.add_argument("--batch", default="1")
    ap.add_argument("--force", action="store_true", help="tu-cuu: chạy bù ngay mọi bước còn thiếu, không chờ giờ")
    ap.add_argument("--kind", default="morning", choices=["morning", "evening"])
    a = ap.parse_args(argv)
    if a.dry_run:
        os.environ["STUDIO_DRY_RUN"] = "1"
    cfg = load_config(dry_run=a.dry_run or None)
    from .pipeline import Studio
    st = Studio(cfg)
    now = st.now()
    day = a.date or (now + timedelta(days=1) if now.hour >= 18 else now).date().isoformat()
    try:
        if a.stage == "collect":
            out = st.collect(day)
        elif a.stage == "plan":
            out = len(st.plan(day))
        elif a.stage == "render":
            out = st.render(day, a.batch)
        elif a.stage == "publish":
            out = st.publish()
        elif a.stage == "metrics":
            out = st.metrics()
        elif a.stage == "report":
            out = st.report(a.kind)
        elif a.stage == "tu-cuu":
            from .tu_cuu import tu_cuu
            out = tu_cuu(st, force=a.force)
        elif a.stage == "backup":
            out = st.refill_backups(day)
        else:
            from .simulate import simulate_day
            out = simulate_day(st, day)
        print(json.dumps(out, ensure_ascii=False, default=str, indent=1) if not isinstance(out, str) else out)
        return 0
    except Exception as e:
        st.event("error", a.stage, f"Bước {a.stage} dừng vì lỗi: {e}", notify=True)
        raise
