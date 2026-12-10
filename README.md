# auto-content-studio

Xưởng video tự động cho **Bật Mí AI** (5 video/ngày) và kênh **affiliate** (5 video/ngày), chạy theo CHIEN-LUOC-VIDEO_v2.
Chạy trên **GitHub Actions** (miễn phí với repo public), trạng thái trên **Supabase**, file trên **Google Drive**.

```
config/            settings.toml (lịch, kênh, template), legal_rules.toml (luật kiểm tra)
src/studio/        collect · planner · legal · tts · templates · render · publishers · pipeline · telegram · store · blobs
tests/             kiểm tra pháp lý, chống trùng, lịch, 6 template, giả lập trọn 1 ngày
.github/workflows/ plan (03:00) · render (04:20/08:00/12:00) · publish (15 phút) · report (07:00/20:00) · ci · keepalive
supabase/schema.sql
```

Chạy thử trên máy (không mạng, không đăng thật):
```
pip install -r requirements.txt -r requirements-dev.txt   # cần ffmpeg
PYTHONPATH=src python -m studio simulate --dry-run --date 2026-12-11
python -m pytest -q
```
Triển khai: xem **HUONG-DAN-TRIEN-KHAI.md**.
