"""Nguồn chính: GOI-VIDEO/YYYY-MM-DD.json do lịch Claude 03:50 ghi lên Drive."""
import json

from studio.llm import FakeLLM, fake_bma, fake_cn


def _csv():
    rows = ["ma_sp,ten_sp,nhom,nguon,link,da_dung_that,gia,diem,luot_ban,shop,loai_shop,hoa_hong,ngay_kiem_tra"]
    for i, n in enumerate(["Micro cài áo", "Giá đỡ laptop", "Đèn LED", "Chuột không dây", "Bàn phím", "Hub USB C", "Sạc dự phòng"]):
        rows.append(f"P{i},{n},phu kien,shopee_aff,https://s.shopee.vn/p{i},khong,150000,4.8,{1000 + i},S{i},mall,0.08,2026-12-10")
    return "\n".join(rows)


def _doc(day, studio_cn):
    sched = studio_cn.cfg.settings["schedule"]
    scripts = [fake_bma({"code": s["code"], "pillar": s["pillar"]}, 200 + i) for i, s in enumerate(sched["bma"])]
    kinds = {"CN-01": ("review", ["P0"]), "CN-02": ("top3", ["P1", "P2", "P3"])}   # chiến lược v3
    for code, (kind, ids) in kinds.items():
        d = fake_cn({"code": code, "kind": kind, "products": [{"item_id": x} for x in ids]})
        d["keyword"] = f"cn-chat-{code}"
        scripts.append(d)
    return {"ngay": day, "ban_tin": [{"title": "Tin A", "url": "https://ex.com/a", "summary": "x"}], "scripts": scripts}


def test_primary_used_and_api_not_called(studio_cn):
    day = "2026-12-11"
    studio_cn.blobs.put_text(_csv(), "KHO-LINK.csv")
    studio_cn.collect(day)
    doc = _doc(day, studio_cn)
    studio_cn.blobs.put_text(json.dumps(doc, ensure_ascii=False), f"GOI-VIDEO/{day}.json")
    studio_cn.llm = FakeLLM(fail=True)          # API hỏng cũng không sao vì nguồn chính đủ
    items = studio_cn.plan(day)
    assert len(items) == 7          # 5 BMA (v3.1) + 2 CN bật lại để kiểm tra
    assert all(i["script"]["origin"] == "claude-chat" for i in items), [i["script"]["origin"] for i in items]
    assert studio_cn.llm.calls == 0


def test_invalid_entries_fall_back_to_api(studio_cn):
    day = "2026-12-11"
    studio_cn.blobs.put_text(_csv(), "KHO-LINK.csv")
    studio_cn.collect(day)
    doc = _doc(day, studio_cn)
    doc["scripts"][0]["cta"] = "Cách tốt nhất"            # vi phạm luật -> bị loại
    next(x for x in doc["scripts"] if x["code"] == "CN-02")["ma_sp"] = ["KHONG-CO"]   # mã sản phẩm tự bịa -> bị loại
    studio_cn.blobs.put_text(json.dumps(doc, ensure_ascii=False), f"GOI-VIDEO/{day}.json")
    studio_cn.llm = FakeLLM()
    items = {i["code"]: i for i in studio_cn.plan(day)}
    assert items["BMA-01"]["script"]["origin"] == "claude-api"
    assert items["CN-02"]["script"]["origin"] == "claude-api"
    assert items["BMA-02"]["script"]["origin"] == "claude-chat"


def test_missing_primary_uses_api(studio_cn):
    day = "2026-12-11"
    studio_cn.collect(day)
    items = studio_cn.plan(day)
    assert len(items) == 7 and {i["script"]["origin"] for i in items} <= {"claude-api", "offline"}
