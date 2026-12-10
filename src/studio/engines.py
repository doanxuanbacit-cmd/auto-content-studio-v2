"""3 lớp dựng: Remotion → HyperFrames → FFmpeg cũ. Bật bằng [render] engine (hoặc biến STUDIO_RENDER_ENGINE).
Mặc định 'ffmpeg' = đường cũ, không đổi gì việc đăng hằng ngày cho tới khi anh Bắc duyệt video mẫu."""
from __future__ import annotations
import html
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .log import get_logger
from .models import Script
from . import assets, audio_mix, so_canh
from .storyboard import (all_keywords, caption_text, check_rules, overlays_for, palette_for, plan_shots, scenes_with_cta)
from .voice import VoicePipeline, get_whisper

log = get_logger("engines")
ROOT = Path(__file__).resolve().parents[2]
REMOTION_DIR = ROOT / "remotion"
CHAINS = {"ffmpeg": ["ffmpeg"], "remotion": ["remotion", "hyperframes", "ffmpeg"], "hyperframes": ["hyperframes", "ffmpeg"],
          "remotion_only": ["remotion"]}   # chỉ Remotion v3, tắt HyperFrames + FFmpeg (bật lại: đặt biến về "remotion")
LEAD, GAP, TAIL = 0.15, 0.25, 0.8


def engine_setting(cfg) -> str:
    e = (os.environ.get("STUDIO_RENDER_ENGINE") or cfg.settings.get("render", {}).get("engine", "ffmpeg")).strip().lower()
    return e if e in CHAINS else "ffmpeg"


def _voice_name(cfg, sc: Script, tts) -> str:
    voice = cfg.settings["brand"][sc.group].get("voice", "")
    if hasattr(tts, "resolve_voice"):
        voice = tts.resolve_voice(voice, 0 if sc.group == "bma" else 1)
    return voice


def build_storyboard(cfg, sc: Script, tts, work: Path, whisper=None, store=None, day: str = "") -> dict:
    """Giọng (N bản + Whisper) → mốc shot → tài nguyên → trộn âm. Trả props cho renderer + thông tin QA."""
    fps = int(cfg.settings["render"].get("fps", 30))
    scenes = scenes_with_cta(sc)
    shots = plan_shots(sc, scenes)
    glossary = {str(k).lower(): str(v) for k, v in ((sc.extra or {}).get("glossary") or {}).items()} or None
    vp = VoicePipeline(cfg, tts, whisper)
    segs = vp.run([(s.voice, caption_text(s)) for s in scenes], _voice_name(cfg, sc, tts), work / "voice", glossary)
    spans = audio_mix.concat_voice(segs, GAP, LEAD, work / "voice.wav")
    total = spans[-1][1] + TAIL
    # mốc shot: mỗi scene chiếm [đầu giọng, đầu giọng scene sau); chia cho các shot theo tỉ lệ thoi_luong
    bounds = [(spans[i][0] if i else 0.0, spans[i + 1][0] if i + 1 < len(spans) else total) for i in range(len(spans))]
    out_shots, words = [], []
    for i, (a, b) in enumerate(bounds):
        mine = [s for s in shots if s.scene_index == i]
        tot_w = sum(max(0.5, s.weight) for s in mine) or 1
        t = a
        for k, s in enumerate(mine):
            d = (b - a) * max(0.5, s.weight) / tot_w
            f0 = round(t * fps)
            f1 = round((t + d) * fps) if k < len(mine) - 1 else round(b * fps)
            out_shots.append({"vai_tro": s.vai_tro, "from": f0, "dur": max(1, f1 - f0), "chu": s.chu, "tu_khoa": s.tu_khoa,
                              "tham_so": s.tham_so, "chuyen_canh": s.chuyen_canh, "bien_the": s.bien_the, "sfx": s.sfx,
                              "broll_tu_khoa": s.broll_tu_khoa, "template_goi_y": s.template_goi_y})
            t += d
        for w in segs[i].words:
            words.append({"text": w["text"], "start": round(spans[i][0] + w["start"], 3), "end": round(spans[i][0] + w["end"], 3)})
    total_frames = round(total * fps)
    # tài nguyên
    pub = work / "public"
    (pub / "a").mkdir(parents=True, exist_ok=True)
    credits = []
    for k, s in enumerate(out_shots):
        if s["vai_tro"] == "broll_chu_lon" or s["broll_tu_khoa"]:
            br = assets.broll(s["broll_tu_khoa"] or s["chu"]) if s["broll_tu_khoa"] else None
            if br:
                dst = pub / "a" / br["path"].name
                shutil.copy(br["path"], dst)
                s["broll_src"] = f"a/{dst.name}"
                credits.append({k2: br[k2] for k2 in ("nguon", "id", "user", "page", "giay_phep")})
    founder = assets.founder_png() if sc.group == "bma" else None
    if founder:
        shutil.copy(founder, pub / "a" / "khung-ten.png")
    mp = assets.map_svg()
    if mp and any(s["vai_tro"] == "ban_do_vn" for s in out_shots):
        shutil.copy(mp, pub / "a" / "ban-do-vn.svg")
    recent = (store.kv_get(f"music_recent:{sc.group}", []) if store else []) or []
    music, mrow = assets.music_for(sc.group, str((sc.extra or {}).get("nhac_cam_xuc", "")), day, recent)
    if store and mrow:
        store.kv_set(f"music_recent:{sc.group}", ([mrow["ma"]] + [m for m in recent if m != mrow["ma"]])[:7])
    sfx = audio_mix.auto_sfx_events(out_shots, fps)
    mixinfo = audio_mix.mix(work / "voice.wav", total, pub / "a" / "mix.wav", music, spans, sfx, assets.CACHE / "sfx")
    props = {"kenh": "bma" if sc.group == "bma" else "cn", "fps": fps, "width": 1080, "height": 1920, "total_frames": total_frames,
             "bang_mau": palette_for(sc), "lop_phu": overlays_for(sc),
             "founder_src": "a/khung-ten.png" if founder else None,
             "map_src": "a/ban-do-vn.svg" if (pub / "a" / "ban-do-vn.svg").exists() else None,
             "audio_src": "a/mix.wav", "shots": out_shots, "words": words, "tu_khoa_all": all_keywords(shots)}
    return {"props": props, "public": pub, "segments": segs, "total": total, "credits": credits,
            "music": {"ma": mrow.get("ma"), "nguon": mrow.get("nguon"), "giay_phep": mrow.get("giay_phep")} if mrow else None,
            "mix": mixinfo, "warnings": check_rules(sc, shots)}


def _link_fonts(pub: Path):
    src = REMOTION_DIR / "public" / "fonts"
    dst = pub / "fonts"
    if src.exists() and not dst.exists():
        shutil.copytree(src, dst)


def render_remotion(sb: dict, out: Path, timeout: int = 3000) -> None:
    if not (REMOTION_DIR / "node_modules").exists():
        raise RuntimeError("Chưa cài Remotion (npm ci trong thư mục remotion/)")
    pub = sb["public"]
    _link_fonts(pub)
    props = pub / "props.json"
    props.write_text(json.dumps(sb["props"], ensure_ascii=False), encoding="utf-8")
    conc = os.environ.get("REMOTION_CONCURRENCY", str(max(1, (os.cpu_count() or 2))))
    cmd = ["npx", "remotion", "render", "src/index.ts", "Video", str(out.resolve()), f"--props={props.resolve()}",
           f"--public-dir={pub.resolve()}", f"--concurrency={conc}", "--log=error", "--codec=h264", "--crf=20",
           "--audio-codec=aac", "--audio-bitrate=192k", "--gl=swangle"]
    p = subprocess.run(cmd, cwd=REMOTION_DIR, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0 or not out.exists():
        raise RuntimeError(f"Remotion lỗi: {(p.stderr or p.stdout)[-700:]}")


def hyperframes_html(props: dict) -> str:
    """Bản dựng dự phòng HyperFrames (Apache 2.0): cùng storyboard, bố cục đơn giản hơn nhưng giữ nhận diện, safe zone, phụ đề."""
    c, fps = props["bang_mau"], props["fps"]
    dur = props["total_frames"] / fps
    e = lambda s: html.escape(str(s or ""))
    clips, tl = [], []
    for i, s in enumerate(props["shots"]):
        st, d = s["from"] / fps, s["dur"] / fps
        p = s.get("tham_so") or {}
        extra = ""
        if s["vai_tro"] == "the_so_lieu" and p.get("so"):
            extra = f'<div class="big">{e(p.get("so"))}<small>{e(p.get("don_vi"))}</small></div>'
        elif s["vai_tro"] in ("quy_trinh_buoc", "so_do_khoi"):
            items = p.get("buoc") or p.get("nut") or []
            extra = "".join(f'<div class="row"><b>{k + 1}</b>{e(x)}</div>' for k, x in enumerate(items[:4]))
        elif s["vai_tro"] == "checklist_pop":
            extra = "".join(f'<div class="row"><b>{"✓" if m.get("dau") != "sai" else "✕"}</b>{e(m.get("chu"))}</div>' for m in (p.get("muc") or [])[:3])
        elif s["vai_tro"] == "cta_ket":
            extra = f'<div class="btn">{e(p.get("hanh_dong") or "Lưu video này")}</div>'
        bg = f'<video class="broll" src="{e(s["broll_src"])}" muted></video><div class="dim"></div>' if s.get("broll_src") else ""
        txt = e(s["chu"])
        if s.get("tu_khoa") and s["tu_khoa"] in s["chu"]:
            txt = txt.replace(e(s["tu_khoa"]), f'<em>{e(s["tu_khoa"])}</em>', 1)
        clips.append(f'<div id="s{i}" class="clip shot" data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="1">{bg}'
                     f'<div class="safe"><div class="t">{txt}</div>{extra}</div></div>')
        tl.append(f'tl.fromTo("#s{i} .safe > *", {{opacity:0, y:40, filter:"blur(6px)"}}, {{opacity:1, y:0, filter:"blur(0px)", duration:0.45, ease:"expo.out", stagger:0.08}}, {st:.3f});')
    caps = []
    groups, g = [], []
    for k, w in enumerate(props["words"]):
        g.append(w)
        if len(g) >= 6 or w["text"][-1:] in ".,!?:;" or k == len(props["words"]) - 1:
            groups.append(g); g = []
    for k, g in enumerate(groups):
        st, en = g[0]["start"], g[-1]["end"] + 0.12
        if k + 1 < len(groups):
            en = min(en, groups[k + 1][0]["start"] - 0.02)   # không chồng nhóm phụ đề
        caps.append(f'<div id="c{k}" class="clip cap" data-start="{st:.3f}" data-duration="{max(0.2, en - st):.3f}" data-track-index="2"><span>{e(" ".join(w["text"] for w in g))}</span></div>')
    founder = (f'<img class="clip founder" src="{e(props["founder_src"])}" data-start="0" data-duration="{dur:.3f}" data-track-index="3">'
               if props.get("founder_src") and props["kenh"] == "bma" else "")
    label = (f'<div class="clip aff" data-start="0" data-duration="5" data-track-index="4"><span>Có link tiếp thị liên kết</span></div>'
             if props["kenh"] == "cn" else "")
    return f"""<!doctype html><html lang="vi"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<script src="gsap.min.js"></script><style>
@font-face{{font-family:'BVP';src:url('fonts/BeVietnamPro-ExtraBold.ttf');font-weight:800}}
@font-face{{font-family:'BVP';src:url('fonts/BeVietnamPro-Medium.ttf');font-weight:500}}
*{{margin:0;padding:0;box-sizing:border-box}} html,body{{width:1080px;height:1920px;overflow:hidden;background:{c['nen']}}}
#root{{width:1080px;height:1920px;position:relative;font-family:'BVP',sans-serif;color:{c['chu']};background:radial-gradient(120% 70% at 50% 18%,{c['be_mat']},{c['nen']} 62%)}}
.shot{{position:absolute;inset:0}} .broll{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}} .dim{{position:absolute;inset:0;background:rgba(0,0,0,.55)}}
.safe{{position:absolute;left:120px;width:768px;top:300px;height:760px;display:flex;flex-direction:column;justify-content:center;gap:28px;text-align:center}}
.t{{font-weight:800;font-size:92px;line-height:1.1}} em{{font-style:normal;color:{c['nhan_noi_dung']}}}
.big{{font-weight:800;font-size:200px;color:{c['nhan_noi_dung']}}} .big small{{font-size:90px;color:{c['chu']}}}
.row{{background:{c['be_mat']};border-radius:28px;padding:24px 30px;font-size:52px;font-weight:800;text-align:left;display:flex;gap:24px;align-items:center}}
.row b{{background:{c['nhan_noi_dung']};color:#0B1220;border-radius:50%;width:80px;height:80px;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.btn{{align-self:center;background:{c['nhan_kenh']};color:#fff;border-radius:999px;padding:26px 60px;font-size:58px;font-weight:800}}
.cap{{position:absolute;left:100px;width:880px;bottom:672px;text-align:center}} .cap span{{background:rgba(8,10,18,.62);padding:6px 18px;border-radius:16px;font-size:58px;font-weight:800;color:#fff;line-height:1.5;-webkit-box-decoration-break:clone;box-decoration-break:clone}}
.founder{{position:absolute;left:290px;top:84px;width:500px}} .aff{{position:absolute;top:150px;width:1080px;text-align:center}} .aff span{{background:{c['nhan_kenh']};color:#fff;font-size:32px;font-weight:500;padding:10px 26px;border-radius:999px}}
#bar{{position:absolute;left:0;top:0;height:6px;width:1080px;background:{c['nhan_kenh']};transform-origin:left;transform:scaleX(0)}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="1080" data-height="1920">
{''.join(clips)}{''.join(caps)}{founder}{label}<div id="bar" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="5"></div>
</div><script>
const tl = gsap.timeline({{paused:true}});
{chr(10).join(tl)}
tl.fromTo("#bar",{{scaleX:0}},{{scaleX:1,duration:{dur:.3f},ease:"none"}},0);
window.__timelines = window.__timelines || {{}}; window.__timelines["main"] = tl; tl.seek(0);
</script></body></html>"""


def render_hyperframes(sb: dict, out: Path, timeout: int = 3000) -> None:
    pub = sb["public"]
    proj = pub.parent / "hf"
    if proj.exists():
        shutil.rmtree(proj)
    shutil.copytree(pub, proj)
    _link_fonts(proj)
    gsap = REMOTION_DIR.parent / "hyperframes" / "gsap.min.js"
    if gsap.exists():
        shutil.copy(gsap, proj / "gsap.min.js")
    else:
        subprocess.run(["curl", "-fsSL", "-m", "60", "-o", str(proj / "gsap.min.js"), "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"], check=True)
    (proj / "index.html").write_text(hyperframes_html(sb["props"]), encoding="utf-8")
    silent = proj / "silent.mp4"
    ver = os.environ.get("HYPERFRAMES_VERSION", "latest")
    p = subprocess.run(["npx", "-y", f"hyperframes@{ver}", "render", "-o", str(silent.resolve()), "--quality", "standard"],
                       cwd=proj, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0 or not silent.exists():
        raise RuntimeError(f"HyperFrames lỗi: {(p.stderr or p.stdout)[-700:]}")
    audio_mix._run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(pub / "a" / "mix.wav"), "-map", "0:v", "-map", "1:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(out)])


def render_any(cfg, sc: Script, tts, out: Path, engine: str | None = None, store=None, day: str = "", keep_dir: Path | None = None,
               ffmpeg_fn=None) -> dict:
    """Dựng theo chuỗi engine; rơi lớp nào ghi lại trong info['fallbacks'] (pipeline báo Telegram)."""
    from .render import render_script, probe
    from . import qa as qa_mod
    chain = CHAINS.get(engine or engine_setting(cfg), ["ffmpeg"])
    fallbacks, sb, t0 = [], None, time.time()
    work = Path(tempfile.mkdtemp(prefix="xuong_")) if keep_dir is None else keep_dir
    work.mkdir(parents=True, exist_ok=True)
    whisper = None
    try:
        for eng in chain:
            try:
                if eng == "ffmpeg":
                    info = (ffmpeg_fn or render_script)(cfg, sc, tts, out)
                    info.update(engine="ffmpeg", fallbacks=fallbacks, seconds=round(time.time() - t0))
                    return info
                if sb is None:
                    whisper = whisper or get_whisper(cfg)
                    sb = build_storyboard(cfg, sc, tts, work, whisper=whisper, store=store, day=day)
                (render_remotion if eng == "remotion" else render_hyperframes)(sb, out)
                info = probe(out)
                info.update(engine=eng, fallbacks=fallbacks, seconds=round(time.time() - t0), credits=sb["credits"], music=sb["music"],
                            warnings=sb["warnings"])
                info["qa_v3"] = qa_mod.qa_v3(out, sb, whisper, work / "qa")
                return info
            except Exception as e:
                msg = str(e)[:400]
                log.warning("%s: engine %s lỗi -> lớp sau. %s", sc.code, eng, msg)
                fallbacks.append({"engine": eng, "loi": msg})
        raise RuntimeError(f"Mọi engine đều lỗi: {fallbacks}")
    finally:
        if keep_dir is None:
            shutil.rmtree(work, ignore_errors=True)
