"""Dựng thử 1 video từ file GOI-VIDEO (v2 hoặc v3) – không đăng, không ghi lịch.
python tools/dung_thu.py <goi.json> <CODE> <out.mp4> [engine]   (engine: remotion | hyperframes | ffmpeg)
Biến: STUDIO_FAKE_TTS=1 để chạy không cần VieNeu (giọng giả)."""
import json, os, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from studio.config import load_config
from studio.engines import render_any
from studio.models import Product
from studio.planner import _script_from
from studio.tts import get_tts


def main(goi, code, out, engine="remotion"):
    cfg = load_config(dry_run=False)
    doc = json.loads(Path(goi).read_text(encoding="utf-8"))
    d = next(x for x in doc["scripts"] if x["code"] == code)
    prods = [Product(**p) for p in d.get("_san_pham_thu", [])]
    sc = _script_from(d, "bma" if code.startswith("BMA") else "cn", "T1", prods, "thu")
    work = Path(out).with_suffix("")
    work = work.parent / (work.name + "_work")
    if work.exists():
        shutil.rmtree(work)
    info = render_any(cfg, sc, get_tts(cfg), Path(out), engine=engine, day=doc.get("ngay", ""), keep_dir=work)
    sheet = (info.get("qa_v3") or {}).get("to_soat")
    if sheet and Path(sheet).exists():
        shutil.copy(sheet, Path(out).with_suffix(".to-soat.jpg"))
    info.pop("qa_v3_segments", None)
    Path(out).with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: info.get(k) for k in ("engine", "duration", "lufs", "fallbacks", "seconds", "warnings")}, ensure_ascii=False, default=str))
    print(json.dumps(info.get("qa_v3"), ensure_ascii=False, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:])
