# Câu lệnh cho lịch tự động Claude lúc 03:50 (dán nguyên văn vào scheduled task)

> Nhiệm vụ: viết gói nội dung ngày cho hệ thống auto-content-studio. Đọc trong Google Drive thư mục KHO-NOI-DUNG-CHUNG:
> - CHIEN-LUOC-VIDEO_v2.md (mục 1, 2, 10)
> - KHO-LINK.csv
> - CHON-NGON/{hôm nay}_san-pham.csv (nếu có)
> - GOI-VIDEO/*_trang-thai.csv của 30 ngày gần nhất (để tránh trùng chủ đề)
>
> Các bước:
> 1. Tìm trên web tin AI, mẹo, repo/skill, công cụ mới trong 48 giờ, có nguồn rõ ràng.
> 2. Viết 10 kịch bản theo mã và trụ cột cố định dưới đây:
>    - BMA-01 p1, BMA-02 p2, BMA-03 p5, BMA-04 p34, BMA-05 p1.
>    - CN-01 meo, CN-02 review (1 sản phẩm), CN-03 top3 (3 sản phẩm), CN-04 review, CN-05 top3.
> 3. Ghi file **GOI-VIDEO/{YYYY-MM-DD}.json** (ngày hôm nay, giờ Việt Nam) vào KHO-NOI-DUNG-CHUNG, đúng khuôn JSON bên dưới, không thêm chữ ngoài JSON.
>
> Luật bắt buộc:
> - **Bật Mí AI:** giọng "mình – bạn", câu ngắn. Mỗi kịch bản p1, p2, p34 có ít nhất 1 link nguồn. Không nhắc Proton, Xuân Bắc AI, BĐS Hòa Lạc, Phú Hưng, Chọn Ngon, Deal Ngon Mỗi Ngày. Không chính trị, không hướng dẫn bẻ khóa.
> - **Deal Ngon Mỗi Ngày** (kênh tiếp thị liên kết):
>   - Lời nói cảnh 1 có cụm "tiếp thị liên kết".
>   - Caption page, tiktok, desc_shorts đều có cụm "tiếp thị liên kết".
>   - Chỉ dùng **ma_sp có trong KHO-LINK.csv**, không tự tạo link.
>   - Số liệu nói kèm "tại ngày ...".
>   - Sản phẩm chưa dùng thử thì có câu "kênh chưa dùng thử".
>   - Không nhắc Bật Mí AI, Doãn Xuân Bắc, Việt Anh, Chọn Ngon.
> - **Cả hai kênh:** không dùng "tốt nhất", "rẻ nhất", "số 1", "duy nhất", "cam kết", "chữa", "điều trị", "thu nhập". hook_text tối đa 7 từ. Không có số điện thoại, email.
> - **Không trùng** keyword nào đã dùng trong 30 ngày.

## Khuôn JSON
```json
{
  "ngay": "2026-12-11",
  "ban_tin": [{"title": "", "url": "https://...", "source": "", "summary": "1-2 câu tiếng Việt"}],
  "scripts": [
    {"code": "BMA-01", "pillar": "p1", "topic": "", "keyword": "2-4 tu khong dau", "hook_text": "",
     "scenes": [{"on_screen": "≤ 12 từ", "voice": "1-2 câu"}],
     "cta": "", "sources": ["https://..."],
     "caption_profile": "", "caption_page": "", "caption_tiktok": "", "title_shorts": "≤ 60 ký tự", "desc_shorts": "",
     "has_map": false},
    {"code": "CN-02", "pillar": "review", "topic": "", "keyword": "", "hook_text": "", "ma_sp": ["MIC01"],
     "scenes": [{"on_screen": "", "voice": "Video có link tiếp thị liên kết. ..."}],
     "cta": "", "caption_page": "", "caption_tiktok": "", "title_shorts": "", "desc_shorts": "", "has_map": false}
  ]
}
```

**Kiểm tra trong code:**
- Hệ thống tự kiểm tra lại khuôn, chống trùng và pháp lý.
- Mục nào hỏng, Claude API sẽ viết bù riêng mục đó, có trần chi tiêu.
- **Chậm nhất 04:05 file phải có trên Drive.** Kế hoạch chạy lúc 04:10.
