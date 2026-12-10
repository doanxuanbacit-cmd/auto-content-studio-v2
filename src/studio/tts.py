"""Giọng đọc. Chạy thật: VieNeu-TTS v3 (CPU/ONNX, miễn phí, pip install vieneu).
Chạy thử/test: FakeTTS tạo âm sine nhẹ bằng ffmpeg với độ dài theo số chữ."""
from __future__ import annotations
import os
import subprocess
from pathlib import Path

from .log import get_logger

log = get_logger("tts")


def wav_duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


class FakeTTS:
    name = "fake"

    def resolve_voice(self, voice: str, fallback_index: int = 0) -> str:
        return voice

    def synth(self, text: str, out: Path, voice: str = "") -> float:
        dur = max(1.5, min(12.0, len(text) / 14.0))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"sine=frequency=220:sample_rate=48000:duration={dur:.2f}", "-af", "volume=0.25",
                        "-ac", "1", str(out)], check=True)
        return dur


def _norm(s: str) -> str:
    return " ".join(str(s).replace("⭐", " ").split()).strip().lower()


class VieNeuTTS:
    """Bọc SDK vieneu. Theo README: Vieneu().infer(text, voice=...) và .save(audio, path).
    list_preset_voices() trả về (nhãn hiển thị, mã giọng): infer() cần MÃ giọng (vd "Thanh Bình"),
    không phải nhãn "⭐ Thanh Bình — Nam · Bắc ...". Giọng BMA và Deal Ngon Mỗi Ngày phải khác nhau.
    Nếu clone giọng anh Bắc: chỉ dùng giọng của chính anh Bắc, có đồng ý (mục 10)."""
    name = "vieneu"

    def __init__(self):
        from vieneu import Vieneu  # import trễ để job nhẹ không phải tải model
        self.engine = Vieneu(backend="onnx", precision=os.environ.get("VIENEU_PRECISION", "int8"))
        self.voices = []   # mã giọng hợp lệ cho infer()
        self.labels = {}   # nhãn/mã chuẩn hoá -> mã giọng
        for v in self.engine.list_preset_voices():
            if isinstance(v, (list, tuple)):
                label = str(v[0])
                vid = str(v[1]) if len(v) > 1 else label
            else:
                label = vid = str(v)
            self.voices.append(vid)
            self.labels[_norm(vid)] = vid
            self.labels[_norm(label)] = vid
            # nhãn dạng "⭐ Tên — mô tả": lấy phần tên trước dấu —
            self.labels[_norm(label.split("—")[0])] = vid
        log.info("VieNeu: %d giọng sẵn có", len(self.voices))

    def resolve_voice(self, voice: str, fallback_index: int = 0) -> str:
        if voice:
            key = _norm(str(voice).split("—")[0])
            if key in self.labels:
                return self.labels[key]
            log.warning("Không thấy giọng %r, dùng giọng mặc định", voice)
        return self.voices[min(fallback_index, len(self.voices) - 1)]

    def synth_take(self, text: str, out: Path, voice: str = "", temperature: float = 0.5, phoneme_dict: dict | None = None) -> float:
        """1 bản đọc (v3: đọc N bản rồi Whisper chọn). phoneme_dict = glossary IPA cho từ tiếng Anh dễ đọc lệch."""
        kw = {"voice": self.resolve_voice(voice), "temperature": temperature}
        if phoneme_dict:
            kw["phoneme_dict"] = phoneme_dict
        try:
            audio = self.engine.infer(text, **kw)
        except TypeError:   # bản vieneu cũ không có tham số này
            audio = self.engine.infer(text, voice=kw["voice"])
        self.engine.save(audio, str(out))
        return wav_duration(out)

    def synth(self, text: str, out: Path, voice: str = "") -> float:
        audio = self.engine.infer(text, voice=self.resolve_voice(voice))
        self.engine.save(audio, str(out))
        return wav_duration(out)


def get_tts(cfg):
    if cfg.dry_run or os.environ.get("STUDIO_FAKE_TTS") == "1":
        return FakeTTS()
    try:
        return VieNeuTTS()
    except Exception as e:  # thiếu gói/model -> không dựng được: báo lỗi rõ ràng, KHÔNG âm thầm dùng giọng giả
        raise RuntimeError(f"Không khởi tạo được VieNeu-TTS: {e}") from e
