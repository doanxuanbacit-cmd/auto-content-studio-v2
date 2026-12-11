"""Tự cứu (watchdog): chạy định kỳ ngoài lịch chính. Nếu tới giờ mà chưa có kế hoạch / video của ngày thì tự chạy bù,
báo Telegram. Không làm lại việc đã xong (kế hoạch đã có thì bỏ qua; video đã 'ready'/'published' thì bỏ qua)."""
from __future__ import annotations
from datetime import time

PLAN_AFTER = time(4, 25)                                   # lịch chính 04:10
BATCH_AFTER = {"1": time(4, 55), "2": time(8, 15), "3": time(12, 15)}   # lịch chính 04:40 / 08:00 / 12:00


def tu_cuu(st, now=None, force: bool = False) -> list[str]:
    now = now or st.now()
    day = now.date().isoformat()
    t = now.time()
    done: list[str] = []
    if not st.store.get_items(day):
        if not (force or t >= PLAN_AFTER):
            return done
        st.event("warn", "tu-cuu", f"{now:%H:%M}: chưa có kế hoạch ngày {day} -> tự chạy bù (thu thập + kế hoạch, thiếu kịch bản Claude chat thì dùng Claude API)",
                 notify=True)
        st.collect(day)
        st.plan(day)
        done.append("ke-hoach")
    for b in sorted(st.cfg.settings["batches"], key=int):
        if not (force or t >= BATCH_AFTER.get(b, time(23, 59))):
            continue
        codes = st.cfg.settings["batches"][b]
        pending = [c for c in codes if (it := st.store.get_item(f"{day}:{c}")) and it["status"] == "planned"]
        if pending:
            st.event("warn", "tu-cuu", f"{now:%H:%M}: lô {b} chưa dựng ({', '.join(pending)}) -> tự dựng bù", notify=True)
            st.render(day, b)
            done.append(f"lo-{b}")
    if done:
        st.event("info", "tu-cuu", f"Tự cứu xong: {', '.join(done)}", notify=True)
    return done
