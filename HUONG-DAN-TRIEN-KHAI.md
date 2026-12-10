# HƯỚNG DẪN TRIỂN KHAI – auto-content-studio
Bản 10/12/2026 · Chạy quy trình CHIEN-LUOC-VIDEO_v2 tự động trên cloud, 0 đồng, chỉ dùng API chính thức.

## 1. Chọn nơi chạy
| Tiêu chí | **GitHub Actions** | Supabase Edge Functions + pg_cron | Google Apps Script | Vercel Cron (Hobby) |
|---|---|---|---|---|
| Phí | Repo **public**: miễn phí runner chuẩn. Repo private: 2.000 phút/tháng (gói Free) | Gói Free | Miễn phí | Miễn phí |
| Dựng video (FFmpeg, TTS chạy CPU) | **Được**: máy Ubuntu đầy đủ, mỗi job chạy tối đa 6 giờ | Không: giới hạn thời gian CPU mỗi lần gọi rất ngắn, không có FFmpeg | Không: mỗi lần chạy tối đa 6 phút, không có FFmpeg | Không: hàm serverless ngắn; cron gói Hobby rất hạn chế |
| Hẹn giờ | Cron (UTC), có thể trễ vài phút đến hàng chục phút khi GitHub đông | pg_cron chính xác | Trigger theo giờ | Hạn chế |
| Rủi ro | Repo public không hoạt động 60 ngày thì cron tự tắt → đã có workflow keepalive | – | – | – |

**Chọn GitHub Actions**, vì đây là lựa chọn miễn phí duy nhất dựng được video trên cloud. Supabase chỉ dùng làm cơ sở dữ liệu trạng thái và Vault.

**Nên để repo ở chế độ public:**
- Code không chứa khóa nào. Khóa nằm trong GitHub Secrets, log tự che.
- Nội dung video nằm ở Drive và Supabase, không nằm trong repo.

**Nếu bắt buộc để private, phải ước lượng phút chạy:**
- Đăng bài 15 phút/lần là 96 lượt/ngày; GitHub làm tròn mỗi job lên 1 phút, nên riêng đăng bài đã khoảng 2.900 phút/tháng, **vượt gói Free 2.000 phút**.
- Muốn ở lại private thì đổi cron đăng bài sang 30 phút/lần, và chấp nhận đăng trễ tối đa khoảng 30 phút.
- Hoặc dùng mục 7.2: pg_cron gọi workflow đúng giờ.

**Lưu ý log:** repo public thì log Actions cũng công khai. Log chỉ có tiêu đề và trạng thái, không có khóa.

Nguồn (cần kiểm tra lại khi triển khai):
- GitHub Actions billing: https://docs.github.com/billing/managing-billing-for-github-actions
- Cron tắt sau 60 ngày: https://docs.github.com/actions/using-workflows/disabling-and-enabling-a-workflow

## 2. Kênh nào tự đăng được bằng API chính thức
| Kênh | Tự đăng? | Cách hệ thống xử lý |
|---|---|---|
| 3 Page Facebook (Bật Mí AI, Việt Anh Technology, Page affiliate) | **Có**: Graph API, Reels Publishing API | Đăng đúng giờ, tự bình luận link. **Không ghim bình luận được qua API**, cần ghim tay. |
| Trang cá nhân Doãn Xuân Bắc | **Không**: Graph API không cho đăng lên trang cá nhân | Đúng giờ, bot Telegram gửi video và caption kèm nút **✅ Đã đăng / ⏭ Bỏ qua**. Lượt Page chỉ đăng sau khi lượt trang cá nhân đã được gửi. |
| YouTube Shorts (2 kênh) | **Có**: Data API v3 `videos.insert` | Tải lên public, khai báo nội dung tổng hợp. Nguồn tin 11/2026 cho biết Google đã giảm chi phí quota mỗi lần tải lên và bỏ khóa chế độ riêng tư với project chưa xác minh. **Cần kiểm tra lại** trong Google Cloud Console → Quotas: 10 lượt tải/ngày phải nằm trong hạn mức. |
| TikTok – **app chưa duyệt** | **Không đăng công khai được**: trước khi qua audit, bài đăng qua API bị giới hạn ở chế độ riêng tư (SELF_ONLY) | Mặc định mode = "manual": hàng chờ Telegram 1 chạm. |
| TikTok – app có scope video.upload | Gửi **bản nháp vào hộp thư** TikTok | Đặt mode = "inbox": creator mở app, bật nhãn AI, bấm đăng. |
| TikTok – app đã qua audit, có video.publish | **Có** (Direct Post) | Đặt mode = "direct" (gửi is_aigc). |
| Shopee Video | **Không có API đăng công khai** | enabled = false. Bật manual nếu muốn nhận nhắc qua Telegram. |
| Giỏ hàng TikTok Shop | Gắn trong app khi đủ điều kiện (1.000 người theo dõi, 18+) | Làm tay khi đăng |

Hệ thống **không** tự động hóa trình duyệt và **không** dùng API không chính thức.

## 3. AI: chỉ dùng Claude
- **Nguồn chính (0 đồng thêm):** scheduled task 03:50 của gói Claude tìm tin trên web, viết 10 kịch bản, ghi `GOI-VIDEO/YYYY-MM-DD.json` lên Drive. Câu lệnh và khuôn JSON nằm ở `docs/PROMPT-LICH-CLAUDE-0350.md`.
- **Khi kế hoạch chạy lúc 04:10,** code đọc file, kiểm tra khuôn, chống trùng 30 ngày và **kiểm tra pháp lý bằng luật trong code**. Kịch bản CN có `ma_sp` không nằm trong danh sách sản phẩm đã duyệt sẽ bị loại.
- **Dự phòng: Claude API** (`ANTHROPIC_API_KEY`, workspace Auto Content Studio), **chỉ viết bù các mục thiếu hoặc không đạt**. Mặc định Sonnet cho kịch bản, Haiku cho phần nhẹ. Công cụ web_search chỉ dùng khi thiếu hẳn file JSON.
- **Trần chi tiêu:** trần mềm 12 US$/tháng trong code (`llm.monthly_budget_usd`), tính từ token thực tế. Trần cứng 15 US$ đặt ở Console. Tối đa 6 lượt gọi/ngày.
- **Kiểm tra lại ID model và giá** ở `[llm.prices]` theo trang giá Anthropic trước khi đổi model.
- **Khi cả hai đều hỏng:** dùng bộ viết offline (RSS và mẹo phổ thông), rồi đến kho video dự phòng.
- **Báo cáo 07:00** ghi số kịch bản theo nguồn (claude-chat / claude-api / offline) và chi phí API trong tháng.

## 4. Kiến trúc và luồng
```
03:50 Claude (gói) -> GOI-VIDEO json trên Drive
04:10 plan.yml     collect: RSS dự phòng; KHO-LINK.csv hoặc Shopee Open API -> lọc sản phẩm
                   plan: 10 kịch bản -> chống trùng 30 ngày -> kiểm tra pháp lý (luật cứng; Claude API chỉ viết bù) -> GOI-VIDEO, KICH-BAN, PHAP-LY
04:40/08:00/12:00  render.yml lô 1/2/3: VieNeu TTS -> 6 template Pillow -> FFmpeg -> -14 LUFS -> QA 8.5A -> Drive VIDEO/
                   lỗi -> lấy kho DU-PHONG; lô 3 bù kho dự phòng
mỗi 15'  publish   đọc nút Telegram -> đăng lượt tới giờ (Page/YouTube API; trang cá nhân/TikTok/Shopee: Telegram 1 chạm)
                   thử lại 3 lần; quá giờ 3 tiếng -> bỏ + báo
07:00, 20:00       report.yml: số liệu API (Page, YouTube) -> báo cáo Telegram
```
- **Video dựng bằng FFmpeg + Pillow (miễn phí).** Remotion không nằm trong luồng tự động, vì giấy phép Remotion chỉ miễn phí cho cá nhân hoặc công ty tối đa 3 người: https://www.remotion.dev/docs/license/pricing.
- **HyperFrames/OpenFilm:** kiểm tra giấy phép trước khi gắn vào.
- **Giọng đọc:** VieNeu-TTS v3 (pip install vieneu, chạy CPU/ONNX). **Cần kiểm tra giấy phép model cho mục đích thương mại** tại https://github.com/pnnbao97/VieNeu-TTS.
- **Phân biệt giọng:** giọng Bật Mí AI và giọng affiliate phải khác nhau (brand.*.voice). Chỉ clone giọng của chính anh Bắc.

## 5. Đã kiểm tra trong máy của em, và phần cần khóa thật
**Đã chạy thật, giả lập** (Python 3.11, FFmpeg 6.1, chế độ --dry-run, LLM giả, giọng giả bằng âm sine, lưu trữ cục bộ). **23/23 test đạt**:
- Kiểm tra pháp lý: thương hiệu cấm, cụm tuyệt đối hóa, thiếu nguồn, dữ liệu cá nhân, thiếu câu "tiếp thị liên kết" ở 3 giây đầu, nhóm hàng cấm, trộn thương hiệu, nội dung an ninh mạng.
- Template xoay vòng tối đa 2 lần/ngày; lịch hợp lệ (cùng kênh cách nhau ≥ 2 giờ, trang cá nhân trước Page).
- Chống trùng 30 ngày; đọc GOI-VIDEO json của lịch Claude. Mục hỏng (vi phạm luật, mã sản phẩm tự bịa) thì Claude API viết bù riêng mục đó. Thiếu file thì dùng API, API lỗi thì dùng offline.
- Chữ ký Shopee Open API; lọc sản phẩm (loại nhóm hàng cấm, điểm thấp).
- **Dựng thật đủ 6 template** ra MP4 1080×1920, đo âm lượng −14 LUFS và độ dài đạt QA.
- **Giả lập trọn 1 ngày:** 10 kịch bản đạt pháp lý, 10 video, 20 lượt đăng API giả lập, 15 lượt Telegram 1 chạm, 0 lượt bỏ lỡ, 0 lỗi, 10 bản ghi chống trùng, kho dự phòng được bù đủ 5 + 5.
- Lỗi dựng → tự thay bằng video dự phòng; đăng quá giờ → bỏ và báo.

**Chưa chạy được vì cần khóa thật** (code viết theo tài liệu chính thức, cần chạy thử ở mục 7.3):
- Graph API Reels: start → upload → finish → bình luận.
- YouTube resumable upload.
- TikTok Content Posting API.
- Drive API, Supabase PostgREST và Vault, Telegram thật, Claude API thật.
- Facebook Reels lưu nháp (video_state=DRAFT): cần xác nhận trong lần chạy thử đầu.
- Shopee Affiliate Open API (tên trường GraphQL cần đối chiếu tài liệu khi được cấp quyền).
- VieNeu thật: tải model lần đầu, tốc độ trên runner.

## 6. Danh sách secrets (GitHub → Settings → Secrets and variables → Actions)
| Secret | Lấy ở đâu | Bắt buộc |
|---|---|---|
| SUPABASE_URL, SUPABASE_SERVICE_KEY | Supabase → Project Settings → API (service_role key) | Có |
| DRIVE_ROOT_FOLDER_ID | ID thư mục KHO-NOI-DUNG-CHUNG (đoạn cuối URL thư mục) | Có |
| GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET | Project "AI Thuc Chien Publisher" → Credentials → OAuth client (Desktop) | Có |
| GOOGLE_DRIVE_REFRESH_TOKEN | Tự tạo bởi 0-cai-dat (google_luu) | Có |
| YT_REFRESH_TOKEN_BMA, YT_REFRESH_TOKEN_CN | Tự tạo bởi 0-cai-dat (google_luu) | Có |
| ANTHROPIC_API_KEY | console.anthropic.com → workspace Auto Content Studio → API Keys | Có |
| FB_PAGE_ID_CTY, FB_PAGE_TOKEN_CTY | Như trên, Page Công ty Công nghệ Việt Anh | Có |
| TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID | Bot đang có; chat ID của anh Bắc | Có |
| FB_PAGE_ID_*/FB_PAGE_TOKEN_* (BMA, VAT, CTY, CN) | Tự tạo bởi 0-cai-dat (facebook) từ META_APP_SECRET + FB_USER_TOKEN | Có |
| GH_ADMIN_TOKEN, META_APP_SECRET, FB_USER_TOKEN, GOOGLE_AUTH_URL_* | Chỉ dùng lúc cài; khóa tạm tự xóa, GH_ADMIN_TOKEN thu hồi sau khi cài | Tạm |
| TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET | developers.tiktok.com, khi app được duyệt | Khi bật inbox/direct |
| SHOPEE_AFF_APP_ID, SHOPEE_AFF_SECRET | Shopee Affiliate Open API, nếu được cấp | Không |

**Biến (Variables):**
- STUDIO_DRY_RUN: 0 = gọi API thật.
- STUDIO_VISIBILITY: mặc định **private**. Facebook lưu Bản nháp, YouTube để Riêng tư, không bình luận link. Chỉ đổi sang **public** khi anh Bắc duyệt.

**Cách cài:** 100% trên trình duyệt theo DANH-SACH-ANH-BAC-TU-LAM.md. Workflow **0-cai-dat** tự đổi token và ghi Secrets (mã hóa bằng khóa công khai của repo, xóa khóa tạm sau khi dùng). Workflow **9-chay-thu-nhap** chạy thử thật end-to-end ở chế độ nháp/riêng tư.

## 7. Từng bước triển khai
### 7.1. Một lần
Làm theo **DANH-SACH-ANH-BAC-TU-LAM.md**: 100% trên trình duyệt, không cài phần mềm. Claude in Chrome làm phần web, anh Bắc chỉ nhập mật khẩu, dán khóa, bấm Cho phép.

### 7.2. (Tùy chọn) Hẹn giờ chính xác bằng Supabase pg_cron
Cron của GitHub có thể trễ. Có thể dùng pg_cron + pg_net gọi workflow_dispatch đúng giờ. Cần một GitHub fine-grained token **chỉ có quyền Actions: write** cho repo này, lưu trong Vault (tên github_dispatch_token):
```sql
select cron.schedule('studio-publish', '*/15 * * * *', $$
  select net.http_post(
    url := 'https://api.github.com/repos/doanxuanbacit-cmd/auto-content-studio/actions/workflows/publish.yml/dispatches',
    headers := jsonb_build_object('Authorization', 'Bearer ' || studio_secret_get('github_dispatch_token'),
                                  'Accept', 'application/vnd.github+json', 'User-Agent', 'studio'),
    body := '{"ref":"main","inputs":{"dry_run":false}}'::jsonb);
$$);
```
Khi dùng cách này, xóa schedule trong publish.yml để tránh chạy trùng.

### 7.3. Chạy thử rồi bật dần
1. **Kiểm tra từng bước:** Actions → chạy tay lần lượt từng workflow với dry_run = true. Đọc log, xem tin Telegram.
   - Ở chế độ dry-run, trạng thái lưu cục bộ trong runner, không qua Supabase.
2. **Chạy thật trong phạm vi hẹp:** đặt STUDIO_DRY_RUN=0. Trong settings.toml, tạm để fb_page_vat, fb_page_cn, youtube_cn ở mode = "manual"; chỉ fb_page_bma và youtube_bma ở api. Chạy 1–2 ngày, kiểm tra:
   - Video lên đúng giờ.
   - Bình luận link xuất hiện.
   - Nhãn nội dung tổng hợp trên YouTube Studio.
   - Báo cáo 07:00 và 20:00.
3. **Bật đủ:** chuyển các kênh còn lại sang api.

## 8. Vận hành hằng ngày (anh Bắc)
- **Bấm nút Telegram:** khi có tin 📌, đăng tay lên trang cá nhân, TikTok (khi chưa có API), Shopee Video. Dán caption, bật nhãn AI, **ghim bình luận link**, rồi bấm ✅.
- **Đọc báo cáo 07:00:** xem video ❌ KHÔNG ĐẠT pháp lý, lỗi dựng, kho dự phòng.
- **Sửa cấu hình, không sửa code:** đổi giờ đăng, kênh, từ cấm trong config/*.toml.
- **Đổi tên kênh affiliate:** sửa [brand.cn] trong settings.toml và cn_only_terms trong legal_rules.toml.

## 9. Giới hạn hiện tại và hướng nâng cấp
- **Ghim bình luận:** Facebook và YouTube không hỗ trợ qua API, phải ghim tay.
- **Số liệu TikTok:** cần scope video.list, bổ sung khi app được duyệt.
- **Template:** đang là khung chữ và thẻ. Muốn có quay màn hình thật thì thêm clip vào kịch bản (mở rộng templates.py).
- **Rà pháp lý tự động** chỉ chặn lỗi phổ biến, **không thay người duyệt**.
