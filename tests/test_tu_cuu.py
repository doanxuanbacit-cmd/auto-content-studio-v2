from datetime import datetime

from studio.tu_cuu import tu_cuu


def test_tu_cuu_waits_then_recovers(studio):
    tz = studio.cfg.tz
    early = datetime(2026, 12, 11, 3, 0, tzinfo=tz)
    assert tu_cuu(studio, now=early) == []                       # chưa tới giờ: không làm gì
    late = datetime(2026, 12, 11, 5, 0, tzinfo=tz)
    done = tu_cuu(studio, now=late)
    assert done == ["ke-hoach", "lo-1"]
    assert studio.store.get_item("2026-12-11:BMA-01")["status"] in ("ready", "published")
    assert tu_cuu(studio, now=late) == []                        # chạy lại: không làm lại việc đã xong
