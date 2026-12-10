# CÀI ĐẶT 100% TRÊN TRÌNH DUYỆT – không cài phần mềm nào
Anh Bắc chỉ làm 3 loại việc: **nhập mật khẩu/mã xác minh**, **dán khóa bí mật**, **bấm Cho phép**.
Mọi việc khác do **Claude in Chrome** làm. Khóa chỉ nằm trong GitHub Secrets, không hiện ra trong log hay tài liệu.

**Chỗ dán khóa (dùng cho mọi bước của anh Bắc):**
- Claude in Chrome mở sẵn trang: repo → **Settings → Secrets and variables → Actions → New repository secret**, và điền sẵn ô **Name**.
- Anh Bắc dán vào ô **Secret** → bấm **Add secret**.

---

## PHẦN 1 – Claude in Chrome làm (trước)
- **C1. Tạo repo.** github.com/new → Owner `doanxuanbacit-cmd`, tên `auto-content-studio`, **Public**, tick "Add a README" → Create.
  - Nếu repo đã có: Settings → General → Danger Zone → Change visibility → Public.
- **C2. Tải code lên.** Trong repo → **Add file → Upload files** → chọn `auto-content-studio.zip` → Commit changes.
  - Nếu không đính kèm được file: chuyển thành việc của anh Bắc, kéo file zip vào trang đó.
- **C3. Tạo workflow giải nén.** Add file → Create new file → tên `.github/workflows/0-giai-nen-code.yml` → dán nội dung ở cuối tài liệu này → Commit.
- **C4. Google Cloud**, project *AI Thuc Chien Publisher*:
  - APIs & Services → Library → Enable **YouTube Data API v3** và **Google Drive API**.
  - OAuth consent screen → **Publish app** (In production).
  - Credentials → Create credentials → OAuth client ID → **Desktop app** → Create.
  - Ghi **Client ID** vào secret `GOOGLE_CLIENT_ID`. Client ID không phải khóa bí mật.
  - Để mở sẵn cửa sổ có Client secret cho anh Bắc.
- **C5. Supabase.**
  - New project `auto-content-studio`, gói Free. Hết lượt Free thì dùng `xuong-phim-ai`: bảng có tiền tố `studio_` nên không đụng dữ liệu cũ.
  - SQL Editor → dán `supabase/schema.sql` → Run.
  - Ghi **Project URL** vào secret `SUPABASE_URL`.
- **C6. Drive.** Mở thư mục KHO-NOI-DUNG-CHUNG, ghi phần sau `/folders/` vào secret `DRIVE_ROOT_FOLDER_ID`.
- **C7. Mẫu token quản trị repo.** Mở github.com/settings/personal-access-tokens/new và điền:
  - Name `studio-setup`, Expiration 30 ngày.
  - Repository access: **Only select repositories → auto-content-studio**.
  - Permissions (Repository) đặt Read and write cho: **Actions, Contents, Secrets, Variables, Workflows**.
  - **Dừng lại, không bấm Generate.**
- **C8. Lịch Claude 03:50.** Thay câu lệnh bằng `docs/PROMPT-LICH-CLAUDE-0350.md`. Làm sau khi C9 giải nén xong.
- **C9.** Chuẩn bị sẵn **Graph API Explorer**: chọn app *Xuân Bắc AI* → User Token → thêm quyền `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `pages_manage_engagement`. **Dừng ở nút Generate Access Token.**

## PHẦN 2 – Anh Bắc làm (khoảng 15 phút)
- **Bước 1 – Token quản trị repo.** Ở trang Claude đã điền (C7): bấm **Generate token** (nhập mật khẩu/mã nếu GitHub hỏi) → bấm biểu tượng copy → dán vào secret **GH_ADMIN_TOKEN**.
- **Bước 2 – Khóa Claude.** console.anthropic.com → workspace *Auto Content Studio* → API Keys → **Create Key** → Copy → dán vào **ANTHROPIC_API_KEY**.
- **Bước 3 – Khóa Supabase.** Supabase → Project Settings → API Keys → dòng **service_role** → Reveal → Copy → dán vào **SUPABASE_SERVICE_KEY**.
- **Bước 4 – Khóa Google.** Ở cửa sổ OAuth client Claude mở sẵn: copy **Client secret** → dán vào **GOOGLE_CLIENT_SECRET**.
- **Bước 5 – Telegram.**
  - Trong Telegram, mở **@BotFather** → /mybots → chọn bot → **API Token** → copy → dán vào **TELEGRAM_BOT_TOKEN**.
  - Mở bot báo cáo, nhắn chữ **start**.
- **Bước 6 – Khóa app Meta.** developers.facebook.com → app *Xuân Bắc AI* → Cài đặt → Cơ bản → **Khóa bí mật** → Hiện (nhập mật khẩu Facebook) → copy → dán vào **META_APP_SECRET**.
- **Bước 7 – Token Facebook.**
  - Ở Graph API Explorer Claude mở sẵn (C9): bấm **Generate Access Token** → **chọn đủ 4 Page**: Việt Anh Technology, Bật Mí AI, Công ty Công nghệ Việt Anh, Deal Ngon Mỗi Ngày → **Cho phép**.
  - Copy token → dán vào **FB_USER_TOKEN**.
  - Báo Claude in Chrome "xong bước 7". Token này chỉ sống khoảng 1 giờ.

## PHẦN 3 – Claude in Chrome chạy các nút
Đường vào: tab **Actions** → chọn workflow → **Run workflow**.
- **C10.** Chạy **0-giai-nen-code** → chờ dấu ✅. Code đã vào repo. Làm C8.
- **C11.** Chạy **0-cai-dat** lần lượt với bước **telegram** rồi **facebook**.
  - Bước facebook phải chạy trong vòng 1 giờ sau Bước 7.
  - Tóm tắt của lần chạy ghi 4/4 Page ✔. Token ngắn hạn tự bị xóa.
- **C12.** Chạy **0-cai-dat** bước **google_link** → mở tóm tắt lần chạy, có 3 link.

## PHẦN 4 – Anh Bắc làm (khoảng 5 phút, làm liền một mạch)
- **Bước 8 – Cho phép Google, 3 lần.** Claude mở từng link trong tóm tắt C12. Mỗi lần:
  1. Chọn đúng tài khoản hoặc kênh:
     - Link 1: tài khoản có thư mục KHO-NOI-DUNG-CHUNG.
     - Link 2: kênh **Bật Mí AI**.
     - Link 3: kênh **Deal Ngon Mỗi Ngày**.
  2. Nếu hiện "Google chưa xác minh ứng dụng này": bấm **Nâng cao → Đi tới … (không an toàn)**. Đây là app của chính anh.
  3. Bấm **Cho phép** (tick đủ các ô nếu có).
  4. Trang báo **"không kết nối được"** là bình thường. Bấm vào **thanh địa chỉ**, copy toàn bộ, dán vào secret tương ứng: **GOOGLE_AUTH_URL_DRIVE**, **GOOGLE_AUTH_URL_YT_BMA**, **GOOGLE_AUTH_URL_YT_CN**.
  - Làm xong cả 3 lần trong **10 phút**, rồi báo Claude.

## PHẦN 5 – Claude in Chrome hoàn tất
- **C13.** Chạy **0-cai-dat** bước **google_luu**. Tóm tắt ghi đúng tên 2 kênh YouTube. Sai kênh thì làm lại C12 và Bước 8 cho kênh đó.
- **C14.** Chạy **0-cai-dat** bước **kiem_tra**. Mọi dòng phải ✔. Bước này tự đặt chế độ **chạy thật + NHÁP/RIÊNG TƯ**.
- **C15.** Chạy **9-chay-thu-nhap**: chạy cả chuỗi thật, video Facebook vào **Bản nháp**, YouTube ở **Riêng tư**. Gửi ảnh chụp kết quả và tin Telegram cho anh Bắc.
- **C16.** Thu hồi token quản trị: github.com/settings/personal-access-tokens → `studio-setup` → Delete. Xóa secret `GH_ADMIN_TOKEN`. Có thể xóa `META_APP_SECRET`.

## PHẦN 6 – Anh Bắc duyệt
- **Bước 9 – Duyệt video.** Xem video nháp trên Meta Business Suite (Nội dung → Bản nháp) và YouTube Studio (Riêng tư).
  - Đồng ý: nhắn Claude in Chrome. Claude đổi biến **STUDIO_VISIBILITY** thành `public` (Settings → Secrets and variables → Actions → tab Variables).
  - Từ hôm sau hệ thống tự chạy theo lịch.

---
### Nội dung file `.github/workflows/0-giai-nen-code.yml` (cho C3)
```yaml
name: 0-giai-nen-code   # chỉ dùng 1 lần: giải nén auto-content-studio.zip vừa tải lên web
on: workflow_dispatch
jobs:
  unpack:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          token: ${{ secrets.GH_ADMIN_TOKEN }}
      - run: |
          test -f auto-content-studio.zip || { echo "Chưa thấy auto-content-studio.zip trong repo"; exit 1; }
          unzip -oq auto-content-studio.zip -d /tmp/x
          cp -a /tmp/x/auto-content-studio/. .
          rm -f auto-content-studio.zip
          git config user.name "studio-bot"; git config user.email "studio-bot@users.noreply.github.com"
          git add -A && git commit -m "Giải nén code auto-content-studio" && git push
```
