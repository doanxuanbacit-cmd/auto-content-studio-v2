"""Đăng bài bằng API CHÍNH THỨC. Kênh không có API (trang cá nhân Facebook, Shopee Video) hoặc API chưa duyệt
(TikTok) -> hàng chờ Telegram 1 chạm. Không tự động hóa trình duyệt, không lách kiểm duyệt."""
from __future__ import annotations
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

import requests

from .config import Config
from .google_auth import access_token
from .log import get_logger
from .retry import check_response, with_retry

log = get_logger("publish")
GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v21.0")


@dataclass
class Result:
    status: str          # published | manual_sent | inbox_sent | failed
    remote_id: str = ""
    note: str = ""


# ---------------- Facebook Page Reels ----------------
class FacebookPageReels:
    """Reels Publishing API: start -> upload (rupload) -> finish(PUBLISHED). Sau đó bình luận link (nếu có).
    Quyền cần: pages_manage_posts, pages_read_engagement, pages_show_list. Đăng đúng giờ do job publish chạy theo lịch."""

    def __init__(self, page_id: str, token: str):
        self.page, self.token = page_id, token

    def publish(self, video: Path, caption: str, comment: str = "", draft: bool = False) -> Result:
        start = with_retry(lambda: check_response(requests.post(f"{GRAPH}/{self.page}/video_reels", data={
            "upload_phase": "start", "access_token": self.token}, timeout=60), "fb start")).json()
        vid = start["video_id"]
        size = video.stat().st_size
        with open(video, "rb") as fh:
            data = fh.read()
        check_response(requests.post(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/v21.0/{vid}",
                                     headers={"Authorization": f"OAuth {self.token}", "offset": "0", "file_size": str(size)},
                                     data=data, timeout=600), "fb upload")
        fin = check_response(requests.post(f"{GRAPH}/{self.page}/video_reels", data={
            "upload_phase": "finish", "video_id": vid, "video_state": "DRAFT" if draft else "PUBLISHED", "description": caption,
            "access_token": self.token}, timeout=120), "fb finish").json()
        if not fin.get("success", True):
            raise RuntimeError(f"fb finish: {fin}")
        if comment:
            try:
                check_response(requests.post(f"{GRAPH}/{vid}/comments", data={"message": comment, "access_token": self.token},
                                             timeout=60), "fb comment")
            except Exception as e:   # video đã lên; báo để ghim tay
                return Result("published", vid, f"Đăng được nhưng lỗi bình luận link: {e}")
        if draft:
            return Result("published", vid, "Đã lưu NHÁP trên Page (chế độ chạy thử) – xem trong Meta Business Suite > Nội dung > Bản nháp.")
        return Result("published", vid, "Ghim bình luận link: làm tay trong app (API không hỗ trợ ghim).")


# ---------------- YouTube Shorts ----------------
class YouTubeShorts:
    """YouTube Data API v3 videos.insert (resumable). Scope youtube.upload (+ youtube.force-ssl để bình luận).
    Khai báo nội dung tổng hợp: status.containsSyntheticMedia (cần kiểm tra lại tên trường trong tài liệu hiện hành)."""
    UP = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"

    def __init__(self, refresh_env: str):
        self.refresh_env = refresh_env

    def publish(self, video: Path, title: str, desc: str, synthetic: bool = True, tags: list[str] | None = None,
                private: bool = False) -> Result:
        tok = access_token(self.refresh_env)
        body = {"snippet": {"title": title[:95], "description": desc[:4900], "categoryId": "27", "tags": tags or []},
                "status": {"privacyStatus": "private" if private else "public", "selfDeclaredMadeForKids": False,
                           "containsSyntheticMedia": synthetic}}
        init = with_retry(lambda: check_response(requests.post(self.UP, headers={
            "Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(video.stat().st_size)},
            data=json.dumps(body), timeout=60), "yt init"))
        with open(video, "rb") as fh:
            r = check_response(requests.put(init.headers["Location"], data=fh,
                                            headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"},
                                            timeout=900), "yt upload")
        return Result("published", r.json()["id"])


# ---------------- TikTok ----------------
class TikTok:
    """Content Posting API.
    - inbox: /v2/post/publish/inbox/video/init/ (scope video.upload) -> bản nháp vào hộp thư TikTok, creator bấm đăng.
    - direct: /v2/post/publish/video/init/ (scope video.publish) – chỉ bật khi app đã qua audit; trước audit
      bài bị giới hạn chế độ riêng tư (SELF_ONLY).
    Access token sống ngắn; refresh token xoay vòng, lưu trong Supabase Vault."""
    API = "https://open.tiktokapis.com"

    def __init__(self, store, token_key: str):
        self.store, self.key = store, token_key

    def _token(self) -> str:
        refresh = self.store.secret_get(f"{self.key}_refresh") or os.environ.get(f"TIKTOK_REFRESH_{self.key.upper()}", "")
        if not refresh:
            raise RuntimeError("Chưa có refresh token TikTok")
        r = check_response(requests.post(f"{self.API}/v2/oauth/token/", data={
            "client_key": Config.secret("TIKTOK_CLIENT_KEY"), "client_secret": Config.secret("TIKTOK_CLIENT_SECRET"),
            "grant_type": "refresh_token", "refresh_token": refresh}, timeout=60), "tiktok token").json()
        if r.get("refresh_token") and r["refresh_token"] != refresh:
            self.store.secret_set(f"{self.key}_refresh", r["refresh_token"])
        return r["access_token"]

    def publish(self, video: Path, caption: str, mode: str, is_aigc: bool = True, commercial: bool = False) -> Result:
        tok = self._token()
        size = video.stat().st_size
        chunk = min(size, 10 * 1024 * 1024)
        count = max(1, math.floor(size / chunk))
        src = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}
        if mode == "direct":
            info = check_response(requests.post(f"{self.API}/v2/post/publish/creator_info/query/",
                                                headers={"Authorization": f"Bearer {tok}"}, timeout=60), "tiktok creator").json()
            privacy = info["data"]["privacy_level_options"][0]
            body = {"post_info": {"title": caption[:2000], "privacy_level": privacy, "is_aigc": is_aigc,
                                  "brand_content_toggle": False, "brand_organic_toggle": commercial},
                    "source_info": src}
            url = f"{self.API}/v2/post/publish/video/init/"
        else:
            body, url = {"source_info": src}, f"{self.API}/v2/post/publish/inbox/video/init/"
        init = check_response(requests.post(url, headers={"Authorization": f"Bearer {tok}",
                                                          "Content-Type": "application/json; charset=UTF-8"},
                                            json=body, timeout=60), "tiktok init").json()["data"]
        with open(video, "rb") as fh:
            for i in range(count):
                start = i * chunk
                end = size - 1 if i == count - 1 else start + chunk - 1
                fh.seek(start); part = fh.read(end - start + 1)
                check_response(requests.put(init["upload_url"], data=part, headers={
                    "Content-Type": "video/mp4", "Content-Range": f"bytes {start}-{end}/{size}"}, timeout=600), "tiktok put")
        return Result("published" if mode == "direct" else "inbox_sent", init["publish_id"],
                      "" if mode == "direct" else "Bản nháp đã vào hộp thư TikTok: mở app, dán caption, bật nhãn AI, đăng.")


# ---------------- Hàng chờ đăng tay (Telegram 1 chạm) ----------------
def manual_buttons(post_id: str) -> list[list[dict]]:
    return [[{"text": "✅ Đã đăng", "callback_data": f"done|{post_id}"},
             {"text": "⏭ Bỏ qua", "callback_data": f"skip|{post_id}"}]]


def manual_text(channel_label: str, post: dict, item: dict) -> str:
    sc = item["script"]
    lines = [f"📌 ĐĂNG TAY: {channel_label} – {sc['code']} ({post['due_at'][11:16]})", "", post["caption"] or ""]
    if sc.get("comment_link"):
        lines += ["", "💬 Bình luận ghim:", sc["comment_link"]]
    lines += ["", "☑ Bật nhãn nội dung AI khi đăng." if sc.get("ai_label") else ""]
    return "\n".join(lines)
