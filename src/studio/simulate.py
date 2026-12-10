"""Chạy giả lập trọn 1 ngày (không mạng, không đăng thật): collect -> plan -> 3 lô dựng -> publish theo từng mốc giờ -> báo cáo."""
from __future__ import annotations
from datetime import datetime, timedelta


def simulate_day(st, day: str) -> dict:
    assert st.cfg.dry_run, "simulate chỉ chạy ở chế độ --dry-run"
    out = {"collect": st.collect(day), "plan": len(st.plan(day))}
    for b in sorted(st.cfg.settings["batches"], key=int):
        out[f"render_{b}"] = st.render(day, b)
    start = datetime.fromisoformat(day).replace(hour=6, tzinfo=st.cfg.tz)
    agg = {}
    for k in range(0, 18 * 4):          # mỗi 15 phút từ 06:00 đến 23:45
        res = st.publish(now=start + timedelta(minutes=15 * k))
        for key, v in res.items():
            agg[key] = agg.get(key, 0) + v
    out["publish"] = agg
    out["report"] = st.report("evening", day)
    out["telegram_messages"] = len(st.tg.outbox)
    return out
