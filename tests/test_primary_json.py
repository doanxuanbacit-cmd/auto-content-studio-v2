"""Nguồn chính: GOI-VIDEO/YYYY-MM-DD.json do lịch Claude 03:50 ghi lên Drive."""
import json

from studio.llm import FakeLLM, fake_bma, fake_cn


def _csv():
    rows = ["ma_sp,ten_sp,nhom,nguon,link,da_dung_that,gia,diem,luot_ban,shop,loai_shop,hoa_hong,ngay_kiem_tra"]
    for i, n in enumerate(["Micro cài áo", "Giá đỡ laptop", "Đèn LED", "Chuột không dây", "Bàn phím", "Hub USB C", "Sạc dự phòng"]):
        rows.append(f"P{i},{n},phu kien,shopee_aff,https://s.shopee.vn/p{i},khong,150000,4.8,{1000 + i},S{i},mall,0.08,2026-12-10")
    return "\n".join(rows)


def _doc(day, studio):
    sched = studio.cfg.settings["schedule"]
    scripts = [fake_bma({"code": s["code"], "pillar": s["pillar"]}, 200 + i) for i, s in enumerate(sched["bma"])]
    kinds = {"CN-01": ("meo", []), "CN-02": ("review", ["P0"]), "CN-03": ("top3", ["P1", "P2", "P3"]),
             "CN-04": ("review", ["P4"]), "CN-05": ("top3", ["P5", "P6", "P0"])}
    for code, (kind, ids) in kinds.items():
        d = fake_cn({"code": code, "kind": kind, "products": [{"item_id": x} for x in ids]})
        d["keyword"] = f"cn-chat-{code}"
        scripts.append(d)
    return {"ngay": day, "ban_tin": [{"title": "Tin A", "url": "https://ex.com/a", "summary": "x"}], "scripts": scripts}


def test_primary_used_and_api_not_called(studio):
    day = "2026-12-11"
    studio.blobs.put_text(_csv(), "KHO-LINK.csv")
    studio.collect(day)
    doc = _doc(day, studio)
    studio.blobs.put_text(json.dumps(doc, ensure_ascii=False), f"GOI-VIDEO/{day}.json")
    studio.llm = FakeLLM(fail=True)          # API hỏng cũng không sao vì nguồn chính đủ
    items = studio.plan(day)
    assert len(items) == 10
    assert all(i["script"]["origin"] == "claude-chat" for i in items), [i["script"]["origin"] for i in items]
    assert studio.llm.calls == 0


def test_invalid_entries_fall_back_to_api(studio):
    day = "2026-12-11"
    studio.blobs.put_text(_csv(), "KHO-LINK.csv")
    studio.collect(day)
    doc = _doc(day, studio)
    doc["scripts"][0]["cta"] = "Cách tốt nhất"            # vi phạm luật -> bị loại
    doc["scripts"][6]["ma_sp"] = ["KHONG-CO"]             # mã sản phẩm tự bịa -> bị loại
    studio.blobs.put_text(json.dumps(doc, ensure_ascii=False), f"GOI-VIDEO/{day}.json")
    studio.llm = FakeLLM()
    items = {i["code"]: i for i in studio.plan(day)}
    assert items["BMA-01"]["script"]["origin"] == "claude-api"
    assert items["CN-02"]["script"]["origin"] == "claude-api"
    assert items["BMA-02"]["script"]["origin"] == "claude-chat"


def test_missing_primary_uses_api(studio):
    day = "2026-12-11"
    studio.collect(day)
    items = studio.plan(day)
    assert len(items) == 10 and {i["script"]["origin"] for i in items} <= {"claude-api", "offline"}
