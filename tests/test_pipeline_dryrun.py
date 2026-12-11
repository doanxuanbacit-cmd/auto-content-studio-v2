import json


def _csv():
    rows = ["ma_sp,ten_sp,nhom,nguon,link,da_dung_that,gia,diem,luot_ban,shop,loai_shop,hoa_hong,ngay_kiem_tra"]
    names = ["Micro cài áo không dây", "Giá đỡ laptop nhôm", "Đèn LED quay video", "Chuột không dây", "Bàn phím bluetooth",
             "Hub USB type C", "Sạc dự phòng 10000mAh", "Chân máy điện thoại", "Tai nghe bluetooth"]
    for i, n in enumerate(names):
        rows.append(f"P{i},{n},phu kien,shopee_aff,https://s.shopee.vn/p{i},khong,{150000 + i * 1000},4.8,{1000 + i},Shop {i},mall,0.08,2026-12-10")
    return "\n".join(rows)


def test_full_day_simulation(studio):
    studio.blobs.put_text(_csv(), "KHO-LINK.csv")
    from studio.simulate import simulate_day
    out = simulate_day(studio, "2026-12-11")
    assert out["plan"] == 5          # chiến lược v3.1: 5 BMA, Deal Ngon tạm dừng
    ready = sum(r["done"] for k, r in out.items() if k.startswith("render_"))
    assert ready == 5, out
    pub = out["publish"]
    # 11/12/2026 là thứ 6 (ngày Hậu trường): BMA-01, BMA-02, BMA-04 = Page Bật Mí AI + YouTube (+ TikTok tay);
    # BMA-03 = Page Việt Anh Technology + YouTube (+ trang cá nhân, TikTok tay); BMA-05 = YouTube (+ trang cá nhân, TikTok tay)
    assert pub["published"] == 3 * 2 + 2 + 1, pub
    assert pub["manual"] == 5 + 2, pub
    assert pub.get("missed", 0) == 0 and pub.get("failed", 0) == 0
    # chống trùng: đã ghi sổ published
    assert len(studio.store.recent_published("2026-12-01")) == 5
    # kho dự phòng đã được bổ sung
    assert len(studio.store.list_backups("bma")) >= 5 and len(studio.store.list_backups("cn")) == 0


def test_backup_replaces_failed_render(studio, monkeypatch):
    day = "2026-12-11"
    studio.refill_backups(day)
    studio.collect(day); studio.plan(day)
    import studio.pipeline as pl
    calls = {"n": 0}
    real = pl.render_script

    def flaky(cfg, sc, tts, out):
        calls["n"] += 1
        if sc.code == "BMA-01":
            raise RuntimeError("giả lập lỗi dựng")
        return real(cfg, sc, tts, out)
    monkeypatch.setattr(pl, "render_script", flaky)
    res = studio.render(day, "1")
    assert res["done"] == 2 and res["replaced"] == 1   # lô 1 v3.1: BMA-01, BMA-02
    assert studio.store.get_item(f"{day}:BMA-01")["script"]["origin"] == "backup"


def test_late_post_is_missed(studio):
    from datetime import datetime, timedelta
    day = "2026-12-11"
    studio.collect(day); studio.plan(day); studio.render(day, "1")
    late = datetime.fromisoformat(day).replace(hour=23, tzinfo=studio.cfg.tz)
    res = studio.publish(now=late)
    assert res["missed"] > 0

