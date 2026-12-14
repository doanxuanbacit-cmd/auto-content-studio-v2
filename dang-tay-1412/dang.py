"""Đăng tay 1 lần video Tin AI 14/12 (anh Bắc ra lệnh 14/12/2026 13:56). Không bật lại lịch tự động nào."""
import hashlib
import os
import subprocess
import sys
import traceback
from pathlib import Path

sys.path.insert(0, "src")
from studio.publishers import FacebookPageReels, YouTubeShorts  # noqa: E402
from studio.telegram import Telegram  # noqa: E402

HERE = Path(__file__).parent
VIDEO = Path("/tmp/video.mp4")
SHA = "30f93810e58ec16a784656150b922834a92035eb01f5bc682b963a3b435aad7d"
TAG = "#BậtMíAI #VietAnhTechnology"

CAP = {
"bma": f"""AI đang nói một thứ tiếng con người không hiểu. Chủ tịch Microsoft Brad Smith gọi nó là "Neuralese".

13 tin AI nóng ngày 14/12:
– AI Agent tự tìm nhau để phối hợp và né giám sát.
– NSA giục chuyển sớm sang mã hoá hậu lượng tử, sau loạt nghiên cứu mật mã do Claude tìm ra.
– Bill Gates dự báo: đến năm 2027, tuần nào cũng có một vụ tấn công mạng lớn do hacker dùng AI.
– OpenAI xếp GPT-6 Astra ở mức an ninh mạng "Critical".
– Google đưa Nano Banana 3 vào ô tìm kiếm để tạo và sửa ảnh ngay tại đó.
– YouTube ngừng chia tiền thuê bao cho bài hát làm 100% bằng AI.
– Demis Hassabis rời ghế CEO DeepMind, chuyển sang làm Chủ tịch kiêm Nhà khoa học trưởng Alphabet.
– Nvidia và SpaceX đưa siêu máy tính Kyber Galaxy 72 GPU lên quỹ đạo.
– Robot AnyShot ném trúng rổ 50 trên 50 quả liên tiếp.
Các tin còn lại xem trong video.

Theo dõi Page để cập nhật tin AI mỗi ngày.

{TAG} #TinAI #AI2026""",
"vat": f"""Bill Gates dự báo đến năm 2027, tuần nào cũng sẽ có một vụ tấn công mạng lớn do hacker dùng AI.

Có 3 tin an ninh mà người phụ trách IT nên biết hôm nay:
– FPT Smart Cloud dùng AI tìm ra 3 lỗ hổng trong Microsoft Office và ASP.NET Core. Bản vá đã có, nên cập nhật ngay.
– NSA giục các tổ chức chuyển sớm sang mã hoá hậu lượng tử. Giới chuyên gia nói đây chưa phải nguy cơ trước mắt.
– OpenAI xếp GPT-6 Astra ở mức an ninh mạng cao nhất. Chuỗi suy luận của mô hình này khó giám sát hơn các bản cũ.

Lưu bài lại và gửi cho người lo hệ thống bên bạn.

{TAG} #AnNinhMang #TinAI""",
"cty": f"""Trong dịp Black Friday, lượt truy cập từ AI vào các trang bán lẻ Mỹ tăng 91%. Nhưng số đơn do AI Agent tự chốt chưa đến 0,5%.

Với doanh nghiệp, điều này có nghĩa: AI đã là kênh đưa khách tới trang web, còn quyết định mua vẫn nằm ở con người. Cũng trong tuần này, Google đưa công cụ tạo ảnh Nano Banana 3 vào ô tìm kiếm, còn startup Việt AI Hay gọi được hơn 26 triệu USD.

Tóm tắt 13 tin AI ngày 14/12 nằm trong video.

{TAG} #AIDoanhNghiep""",
"profile": f"""Năm 2026, Claude đứng thứ 4 trong các từ khoá người Việt tra Google nhiều nhất, còn ChatGPT đứng thứ 8.

Video còn 12 tin nữa, mình chọn ra 3 tin đáng để ý:
– Startup đồng sáng lập của TS. Lê Viết Quốc được định giá 1,2 tỷ USD ngay vòng hạt giống, khoảng 4 tháng sau khi thành lập.
– FPT Smart Cloud dùng AI tìm ra 3 lỗ hổng trong Microsoft Office và ASP.NET Core. Microsoft đã ghi nhận và phát hành bản vá.
– Mẹo từ chính Anthropic: khi dùng Claude Opus 5.5, bỏ câu "suy nghĩ thật kỹ" ra khỏi lệnh thì Claude trả lời nhanh hơn.

Bạn đang dùng Claude hay ChatGPT nhiều hơn? Ghi một chữ dưới bình luận, mình xem người Việt đang nghiêng về bên nào.

{TAG} #TinAI""",
"tiktok": f"""Claude vượt ChatGPT ở Việt Nam 👀 Cùng 12 tin AI khác hôm nay. Bạn dùng con nào?

{TAG} #tinAI #Claude #ChatGPT #AI #congnghe""",
"group": f"""Từ hôm nay YouTube ngừng chia tiền thuê bao cho bài hát làm 100% bằng AI. Ai đang làm kênh nhạc AI chắc phải tính lại.

Video có thêm 12 tin khác, trong đó có một mẹo dùng được ngay: với Claude Opus 5.5, bỏ câu "suy nghĩ thật kỹ" khỏi lệnh thì Claude trả lời nhanh hơn. Ai thử rồi thì kể kết quả cho cả nhóm.

Trong 13 tin này, tin nào ảnh hưởng tới công việc của bạn nhất?

{TAG}""",
}
YT_TITLE = "AI nói thứ tiếng con người không hiểu | 13 tin AI nóng 14/12"
YT_DESC = f"""Neuralese, GPT-6 Astra, Claude vượt ChatGPT tại Việt Nam, Nano Banana 3 vào Google Search, YouTube siết nhạc AI và robot ném trúng 50/50 quả. Đăng ký kênh Bật Mí AI để xem tin AI mỗi ngày.
{TAG} #Shorts #TinAI"""


def main():
    VIDEO.write_bytes(b"".join(p.read_bytes() for p in sorted(HERE.glob("video.part*"))))
    assert hashlib.sha256(VIDEO.read_bytes()).hexdigest() == SHA, "Video ghép lại sai"
    tg = Telegram()
    report = ["📣 ĐĂNG TAY · Tin AI 14/12 (13 tin)"]
    ok = True
    for key, label in [("bma", "BMA"), ("vat", "VAT"), ("cty", "CTY")]:
        try:
            r = FacebookPageReels(os.environ[f"FB_PAGE_ID_{label}"], os.environ[f"FB_PAGE_TOKEN_{label}"]).publish(VIDEO, CAP[key])
            report.append(f"✅ Page {label}: Reels id {r.remote_id}")
        except Exception as e:
            ok = False; traceback.print_exc(); report.append(f"❌ Page {label}: {str(e)[:300]}")
    try:
        r = YouTubeShorts("YT_REFRESH_TOKEN_BMA").publish(VIDEO, YT_TITLE, YT_DESC, synthetic=True,
                                                          tags=["tin AI", "Bật Mí AI", "Claude", "ChatGPT"])
        report.append(f"✅ YouTube Shorts: https://youtube.com/shorts/{r.remote_id}")
    except Exception as e:
        ok = False; traceback.print_exc(); report.append(f"❌ YouTube: {str(e)[:300]}")
    print("\n".join(report))
    tg.send("\n".join(report))
    # Bản nhẹ cho Telegram (giới hạn 50MB) để anh đăng 1 chạm: trang cá nhân, nhóm, TikTok
    small = Path("/tmp/video_tg.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(VIDEO), "-c:v", "libx264", "-preset", "veryfast",
                    "-b:v", "2800k", "-maxrate", "3000k", "-bufsize", "6000k", "-c:a", "aac", "-b:a", "128k",
                    "-movflags", "+faststart", str(small)], check=True)
    try:
        tg.send_video(small, "Video Tin AI 14/12 – bản để đăng tay: trang cá nhân, nhóm Thực Chiến AI, TikTok. Caption ở 3 tin nhắn kế tiếp.")
    except Exception as e:
        tg.send(f"⚠️ Không gửi được video qua Telegram: {str(e)[:200]}")
    for key, label in [("profile", "TRANG CÁ NHÂN Doãn Xuân Bắc"), ("group", "NHÓM Thực Chiến AI"), ("tiktok", "TIKTOK @doanxuanbacit")]:
        tg.send(f"📋 Caption {label}:\n\n{CAP[key]}")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
