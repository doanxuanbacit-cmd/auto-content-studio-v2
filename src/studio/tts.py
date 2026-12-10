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

    def synth(self, text: str, out: Path, voice: str = "") -> float:
        dur = max(1.5, min(12.0, len(text) / 14.0))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"sine=frequency=220:sample_rate=48000:duration={dur:.2f}", "-af", "volume=0.25",
                        "-ac", "1", str(out)], check=True)
        return dur


class VieNeuTTS:
    """Bọc SDK vieneu. Theo README: Vieneu().infer(text, voice=...) và .save(audio, path).
    Giọng BMA và Deal Ngon Mỗi Ngày phải khác nhau (cấu hình brand.*.voice). Nếu clone giọng anh Bắc: chỉ dùng
    giọng của chính anh Bắc, có đồng ý; không clone giọng người khác (mục 10)."""
    name = "vieneu"

    def __init__(self):
        from vieneu import Vieneu   # import trễ để job nhẹ không phải tải model
        self.engine = Vieneu(backend="onnx", precision=os.environ.get("VIENEU_PRECISION", "int8"))
        self.voices = [v[0] for v in self.engine.list_preset_voices()]

    def resolve_voice(self, voice: str, fallback_index: int = 0) -> str:
        if voice and voice in self.voices:
            return voice
        return self.voices[min(fallback_index, len(self.voices) - 1)]

    def synth(self, text: str, out: Path, voice: str = "") -> float:
        audio = self.engine.infer(text, voice=voice)
        self.engine.save(audio, str(out))
        return wav_duration(out)


def get_tts(cfg):
    if cfg.dry_run or os.environ.get("STUDIO_FAKE_TTS") == "1":
        return FakeTTS()
    try:
        return VieNeuTTS()
    except Exception as e:   # thiếu gói/model -> không dựng được: báo lỗi rõ ràng, KHÔNG âm thầm dùng giọng giả
        raise RuntimeError(f"Không khởi tạo được VieNeu-TTS: {e}") from e
