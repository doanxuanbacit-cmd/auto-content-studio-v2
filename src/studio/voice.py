"""Giọng đọc v3: VieNeu V3 đọc mỗi đoạn N bản → Whisper (faster-whisper) chấm, chọn bản tốt nhất,
lấy mốc từng chữ cho phụ đề karaoke, kiểm từ tiếng Anh. Không có Whisper → ước lượng mốc theo độ dài chữ."""
from __future__ import annotations
import difflib
import os
import re
import shutil
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .log import get_logger
from .tts import wav_duration

log = get_logger("voice")


def norm_tokens(s: str) -> list[str]:
    s = unicodedata.normalize("NFC", s or "").lower()
    s = re.sub(r"[^\w\s]", " ", s)
    return [w for w in s.split() if w]


VI_ASCII = set("ba bo ca co di do em ga gi ha hai la lo ma me mo na nay nam no on ong pha sao so ta tao the thi tim to toi tra tu va vi xa xin xong anh cho chi con dang hay hoa khi khong la lam lan len luon moi mot nam nao neu nhanh nhe nho noi qua ra roi sang sau tai tam tang tao tay theo thu thuc tin toan tren trong truoc va vao vay ve vi voi xem".split())


def english_tokens(s: str, glossary: dict | None = None) -> list[str]:
    """Từ tiếng Anh cần kiểm phát âm: có trong glossary, hoặc chữ Latin không dấu viết hoa (tên riêng/viết tắt) không phải từ Việt."""
    out = []
    for i, t in enumerate(re.findall(r"[A-Za-zÀ-ỹ][\w+.-]*", s or "")):
        lt = t.lower().strip(".-")
        if re.search(r"[À-ỹĐđ]", t) or len(lt) < 2 or lt in VI_ASCII:
            continue
        if (glossary and lt in glossary) or (t[0].isupper() and i > 0) or t.isupper():
            out.append(lt)
    return out


@dataclass
class Segment:
    text: str
    caption: str
    wav: Path
    duration: float
    words: list[dict] = field(default_factory=list)   # mốc tương đối trong đoạn, theo chữ hiển thị
    score: float = 0.0
    takes: int = 1
    english_missed: list[str] = field(default_factory=list)
    transcript: str = ""


class Whisper:
    def __init__(self, model: str = "small"):
        from faster_whisper import WhisperModel
        self.m = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 2)

    def words(self, wav: Path, language: str = "vi") -> list[dict]:
        segs, _ = self.m.transcribe(str(wav), language=language, word_timestamps=True, beam_size=1, vad_filter=False)
        return [{"text": w.word.strip(), "start": float(w.start), "end": float(w.end)} for s in segs for w in (s.words or [])]


def get_whisper(cfg) -> Whisper | None:
    if os.environ.get("STUDIO_NO_WHISPER") == "1":
        return None
    try:
        return Whisper(cfg.settings.get("voice", {}).get("whisper_model", "small"))
    except Exception as e:
        log.warning("Không nạp được Whisper (%s) -> ước lượng mốc chữ", str(e)[:120])
        return None


def score_take(text: str, heard: list[dict]) -> float:
    ref = norm_tokens(text)
    hyp = norm_tokens(" ".join(w["text"] for w in heard))
    if not ref:
        return 0.0
    r = difflib.SequenceMatcher(None, ref, hyp).ratio()
    head = ref[:3]
    miss_head = sum(1 for t in head if t not in hyp[:6])
    return max(0.0, r - 0.15 * miss_head)


def estimate_words(tokens: list[str], t0: float, t1: float) -> list[dict]:
    if not tokens:
        return []
    weights = [max(1, len(t)) for t in tokens]
    tot = sum(weights)
    out, t = [], t0
    for tok, w in zip(tokens, weights):
        d = (t1 - t0) * w / tot
        out.append({"text": tok, "start": round(t, 3), "end": round(t + d * 0.92, 3)})
        t += d
    return out


def align_caption(voice_text: str, caption: str, heard: list[dict], duration: float) -> list[dict]:
    """Mốc cho từng chữ hiển thị (caption). Khớp chữ đọc với chữ Whisper nghe bằng SequenceMatcher, nội suy chỗ thiếu."""
    cap_tokens = [w for w in (caption or voice_text).split() if w]
    if not heard:
        return estimate_words(cap_tokens, 0.05, max(0.3, duration - 0.05))
    t0, t1 = heard[0]["start"], heard[-1]["end"]
    v_tokens = voice_text.split()
    if len(cap_tokens) == len(v_tokens):
        ref = norm_tokens(voice_text)
        hyp = [norm_tokens(w["text"])[0] if norm_tokens(w["text"]) else "" for w in heard]
        times: list[tuple[float, float] | None] = [None] * len(v_tokens)
        if len(ref) == len(v_tokens):
            sm = difflib.SequenceMatcher(None, ref, hyp)
            for a, b, n in sm.get_matching_blocks():
                for k in range(n):
                    times[a + k] = (heard[b + k]["start"], heard[b + k]["end"])
        if sum(1 for x in times if x) >= max(1, len(times) // 3):
            # nội suy chỗ thiếu
            est = estimate_words(cap_tokens, t0, t1)
            res = []
            for i, tok in enumerate(cap_tokens):
                st, en = times[i] if times[i] else (est[i]["start"], est[i]["end"])
                res.append({"text": tok, "start": round(st, 3), "end": round(max(en, st + 0.05), 3)})
            for i in range(1, len(res)):   # bảo đảm tăng dần
                if res[i]["start"] < res[i - 1]["start"]:
                    res[i]["start"] = res[i - 1]["end"]
                    res[i]["end"] = max(res[i]["end"], res[i]["start"] + 0.05)
            return res
    return estimate_words(cap_tokens, t0, t1)


class VoicePipeline:
    def __init__(self, cfg, tts, whisper: Whisper | None = None):
        self.cfg, self.tts = cfg, tts
        vc = cfg.settings.get("voice", {})
        self.takes = int(os.environ.get("STUDIO_VOICE_TAKES", vc.get("takes", 3)))
        self.whisper = whisper

    def run(self, items: list[tuple[str, str]], voice: str, workdir: Path, glossary: dict | None = None) -> list[Segment]:
        """items = [(lời đọc, chữ hiển thị)] → Segment đã chọn bản tốt nhất."""
        workdir.mkdir(parents=True, exist_ok=True)
        out = []
        n_takes = self.takes if getattr(self.tts, "name", "") == "vieneu" else 1
        for i, (text, cap) in enumerate(items):
            best = None
            for k in range(max(1, n_takes)):
                wav = workdir / f"seg{i:02d}_t{k}.wav"
                if hasattr(self.tts, "synth_take"):
                    dur = self.tts.synth_take(text, wav, voice, temperature=0.5 + 0.1 * k, phoneme_dict=glossary or None)
                else:
                    dur = self.tts.synth(text, wav, voice)
                heard = self.whisper.words(wav) if self.whisper else []
                # so với lời đọc VÀ chữ hiển thị (Whisper hay viết số bằng chữ số) – lấy điểm cao hơn
                sc = max(score_take(text, heard), score_take(cap, heard)) if heard else 0.5
                if best is None or sc > best[0]:
                    best = (sc, wav, dur, heard)
                if sc >= 0.93:
                    break
            sc, wav, dur, heard = best
            final = workdir / f"seg{i:02d}.wav"
            shutil.copy(wav, final)
            heard_txt = " ".join(w["text"] for w in heard)
            en_miss = [t for t in english_tokens(text, glossary) if heard and t not in heard_txt.lower()]
            out.append(Segment(text=text, caption=cap, wav=final, duration=dur, words=align_caption(text, cap, heard, dur),
                               score=round(sc, 3), takes=k + 1, english_missed=en_miss, transcript=heard_txt))
        return out
