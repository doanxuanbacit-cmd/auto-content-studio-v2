# Xưởng video v3 – Remotion (skill xuong-video-tu-dong)

## Bật / tắt
- Mặc định vẫn là **FFmpeg cũ** (config/settings.toml → [render] engine = "ffmpeg"). Đăng hằng ngày không đổi.
- Bật đường mới (sau khi anh Bắc duyệt video mẫu): GitHub → Settings → Secrets and variables → Actions → **Variables** → tạo STUDIO_RENDER_ENGINE = remotion.
  Tắt: xoá biến hoặc đặt ffmpeg.
- Thử tay không đăng: workflow **8-thu-1-video-api** → chọn engine (remotion | hyperframes | ffmpeg) → video + báo cáo gửi Telegram.

## Chuỗi dựng (engines.render_any)
Remotion → HyperFrames → FFmpeg cũ. Rơi lớp nào: ghi item.render_info.fallbacks, item.render_engine và báo Telegram.
1. Giọng: VieNeu V3 (Thanh Bình BMA / Trúc Ly CN), mỗi đoạn tối đa 3 bản ([voice] takes), faster-whisper chấm, chọn bản tốt nhất
   (loại bản mất chữ đầu), lấy mốc từng chữ → phụ đề karaoke theo phu_de; kiểm từ tiếng Anh; glossary → phoneme_dict.
2. Storyboard: storyboard.plan_shots (v3 đọc shots; v2 tự suy shot), khoá nhận diện kênh, ép nhãn bản đồ.
3. Tài nguyên: B-roll Pixabay (secret PIXABAY_API_KEY; thiếu → bỏ B-roll), nhạc từ Sổ cảnh (xoay vòng 7 bài gần nhất/kênh),
   SFX có nguyên nhân (≤ 1 / 1,5 s), bản đồ assets/ban-do-vn-da-duyet.svg, khung tên assets/khung-ten-founder.png (chỉ BMA).
4. Trộn: nhạc 0,30 khi không có giọng, **0,14 khi có giọng**; loudnorm 2 lượt → -14 LUFS, đỉnh ≤ -1 dBTP.
5. QA (qa.qa_v3): LUFS/đỉnh, khung đen, đứng hình, tương phản, nhãn bản đồ, Whisper so lời, tờ soát ảnh.

## Thư mục
- remotion/ – dự án Remotion: src/Scenes.tsx (20 vai trò), src/Video.tsx (lớp phủ, phụ đề, chuyển cảnh), public/fonts (Be Vietnam Pro, JetBrains Mono – OFL).
- src/studio/{storyboard,voice,audio_mix,assets,so_canh,engines,qa}.py
- so-canh/so-canh.csv – Sổ cảnh (template/nhạc/SFX, nguồn, giấy phép, trạng thái). Làm mới: python tools/so_canh_nhap.py
- tools/xem_truoc.py – trang xem trước 20 vai trò cho 2 kênh để duyệt; tools/dung_thu.py – dựng thử 1 mã từ file GOI-VIDEO;
  tools/tao_ban_do_vn.py – tạo lại bản đồ đã duyệt.
- docs/goi-video-v3.schema.json – khuôn GOI-VIDEO v3 (tương thích v2).

## Chạy tay trên máy
```
pip install -r requirements.txt -r requirements-tts.txt
cd remotion && npm ci && npx remotion browser ensure && cd ..
PYTHONPATH=src python tools/dung_thu.py tests/data/goi-video-v3-mau.json BMA-03 /tmp/BMA-03.mp4 remotion
```
Giấy phép Remotion: miễn phí cho công ty ≤ 3 người (công ty anh Bắc 1 người). Kiểm lại khi tăng nhân sự.
