"""Cài đặt chạy TRÊN GITHUB ACTIONS (không cần cài gì trên máy). Gọi qua workflow "0-cai-dat" (nút Run workflow).
Nguyên tắc: không in khóa; khóa mới ghi thẳng vào GitHub Secrets (mã hóa bằng khóa công khai của repo);
khóa tạm (token Facebook ngắn hạn, URL mã Google) bị XÓA khỏi Secrets ngay sau khi dùng.
Cần secret GH_ADMIN_TOKEN: fine-grained token chỉ cho repo này, quyền Secrets/Variables/Actions/Contents/Workflows = Read and write."""
from __future__ import annotations
import base64
import os
import sys
import urllib.parse

import requests

GRAPH = "https://graph.facebook.com/v21.0"
META_APP_ID = "2371654710320291"
PAGES = {"VAT": ("130544404284189", "Việt Anh Technology"), "BMA": ("1415519991644463", "Bật Mí AI"),
         "CTY": ("392056207323090", "Công ty Công nghệ Việt Anh"), "CN": ("1503457996186270", "Deal Ngon Mỗi Ngày")}
GOOGLE = {
    "drive": (["https://www.googleapis.com/auth/drive"], "GOOGLE_DRIVE_REFRESH_TOKEN", "GOOGLE_AUTH_URL_DRIVE",
              "tài khoản Google chứa thư mục KHO-NOI-DUNG-CHUNG"),
    "youtube_bma": (["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"],
                    "YT_REFRESH_TOKEN_BMA", "GOOGLE_AUTH_URL_YT_BMA", "kênh YouTube Bật Mí AI (doanxuanbacit)"),
    "youtube_cn": (["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"],
                   "YT_REFRESH_TOKEN_CN", "GOOGLE_AUTH_URL_YT_CN", "kênh Deal Ngon Mỗi Ngày (@dealngonmoingay84)"),
}
REDIRECT = "http://127.0.0.1"
SUMMARY = os.environ.get("GITHUB_STEP_SUMMARY", "/dev/stdout")


def say(line: str) -> None:
    print(line)
    with open(SUMMARY, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def env(name: str) -> str:
    v = os.environ.get(name, "").strip()
    if not v:
        raise SystemExit(f"✘ Thiếu secret {name}. Thêm ở Settings > Secrets and variables > Actions rồi chạy lại.")
    return v


class GitHubSecrets:
    def __init__(self):
        self.repo = env("GITHUB_REPOSITORY")
        self.h = {"Authorization": f"Bearer {env('GH_ADMIN_TOKEN')}", "Accept": "application/vnd.github+json",
                  "X-GitHub-Api-Version": "2022-11-28"}
        self.api = f"https://api.github.com/repos/{self.repo}/actions"
        k = requests.get(f"{self.api}/secrets/public-key", headers=self.h, timeout=30)
        if k.status_code != 200:
            raise SystemExit("✘ GH_ADMIN_TOKEN không đủ quyền Secrets (Read and write) cho repo này.")
        self.key = k.json()

    def put(self, name: str, value: str) -> None:
        from nacl import encoding, public
        box = public.SealedBox(public.PublicKey(self.key["key"].encode(), encoding.Base64Encoder()))
        enc = base64.b64encode(box.encrypt(value.encode())).decode()
        r = requests.put(f"{self.api}/secrets/{name}", headers=self.h, json={"encrypted_value": enc, "key_id": self.key["key_id"]},
                         timeout=30)
        if r.status_code not in (201, 204):
            raise SystemExit(f"✘ Không ghi được {name}: HTTP {r.status_code}")
        say(f"✔ Đã lưu secret **{name}**")

    def delete(self, name: str) -> None:
        requests.delete(f"{self.api}/secrets/{name}", headers=self.h, timeout=30)
        say(f"🧹 Đã xóa secret tạm **{name}**")

    def names(self) -> set[str]:
        out, page = set(), 1
        while True:
            j = requests.get(f"{self.api}/secrets", headers=self.h, params={"per_page": 100, "page": page}, timeout=30).json()
            out |= {s["name"] for s in j.get("secrets", [])}
            if len(j.get("secrets", [])) < 100:
                return out
            page += 1

    def set_var(self, name: str, value: str) -> None:
        r = requests.patch(f"{self.api}/variables/{name}", headers=self.h, json={"name": name, "value": value}, timeout=30)
        if r.status_code == 404:
            r = requests.post(f"{self.api}/variables", headers=self.h, json={"name": name, "value": value}, timeout=30)
        say(f"✔ Biến **{name}** = {value}" if r.status_code in (201, 204) else f"✘ Không đặt được biến {name}")


# ---------------- Facebook ----------------
def facebook(gs: GitHubSecrets) -> None:
    r = requests.get(f"{GRAPH}/oauth/access_token", timeout=30, params={
        "grant_type": "fb_exchange_token", "client_id": META_APP_ID,
        "client_secret": env("META_APP_SECRET"), "fb_exchange_token": env("FB_USER_TOKEN")}).json()
    if "access_token" not in r:
        raise SystemExit(f"✘ Đổi token thất bại: {r.get('error', {}).get('message', 'không rõ')}. "
                         "Token ngắn hạn chỉ sống khoảng 1 giờ: tạo lại trong Graph API Explorer rồi chạy lại.")
    pages, url, params = [], f"{GRAPH}/me/accounts", {"access_token": r["access_token"], "fields": "id,name,access_token,tasks", "limit": 100}
    while url:
        j = requests.get(url, params=params, timeout=30).json()
        pages += j.get("data", []); url = j.get("paging", {}).get("next"); params = None
    by_id = {p["id"]: p for p in pages}
    ok = 0
    for key, (pid, label) in PAGES.items():
        p = by_id.get(pid)
        if not p:
            say(f"✘ Không thấy Page **{label}** ({pid}): khi tạo token chưa tick Page này, hoặc tài khoản không phải quản trị viên.")
            continue
        gs.put(f"FB_PAGE_ID_{key}", pid)
        gs.put(f"FB_PAGE_TOKEN_{key}", p["access_token"])
        ok += 1
    gs.delete("FB_USER_TOKEN")
    say(f"**Facebook: {ok}/4 Page đã có token dài hạn.**")


# ---------------- Google ----------------
def google_links() -> None:
    cid = env("GOOGLE_CLIENT_ID")
    say("### Bấm từng link, đăng nhập đúng tài khoản/kênh, bấm Cho phép")
    say("Trình duyệt sẽ báo **không kết nối được 127.0.0.1**: đó là bình thường. Copy **toàn bộ địa chỉ** trên thanh địa chỉ, "
        "dán vào secret tương ứng, rồi chạy bước *google_luu* **trong vòng 10 phút**.")
    for kind, (scopes, _, url_secret, who) in GOOGLE.items():
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
            "client_id": cid, "redirect_uri": REDIRECT, "response_type": "code", "scope": " ".join(scopes),
            "access_type": "offline", "prompt": "consent select_account"})
        say(f"- **{who}** → [Mở link]({url}) → dán địa chỉ vào secret `{url_secret}`")


def google_save(gs: GitHubSecrets) -> None:
    cid, csec = env("GOOGLE_CLIENT_ID"), env("GOOGLE_CLIENT_SECRET")
    done = 0
    for kind, (_, target, url_secret, who) in GOOGLE.items():
        raw = os.environ.get(url_secret, "").strip()
        if not raw:
            say(f"– Bỏ qua {who}: chưa có `{url_secret}`"); continue
        code = urllib.parse.parse_qs(urllib.parse.urlparse(raw).query).get("code", [raw])[0]
        r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
            "code": code, "client_id": cid, "client_secret": csec, "redirect_uri": REDIRECT, "grant_type": "authorization_code"}).json()
        if "refresh_token" not in r:
            say(f"✘ {who}: {r.get('error_description') or r.get('error')} (mã quá 10 phút hoặc đã dùng: lấy link lại)")
        else:
            gs.put(target, r["refresh_token"]); done += 1
            if kind.startswith("youtube"):
                ch = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                                  headers={"Authorization": f"Bearer {r['access_token']}"}, timeout=30).json()
                name = (ch.get("items") or [{}])[0].get("snippet", {}).get("title", "?")
                say(f"   ↳ Kênh đã cấp quyền: **{name}** – nếu sai kênh, lấy link lại và chọn đúng kênh.")
        gs.delete(url_secret)
    say(f"**Google: {done} quyền đã lưu.**")


# ---------------- Telegram ----------------
def telegram(gs: GitHubSecrets) -> None:
    tok = env("TELEGRAM_BOT_TOKEN")
    ups = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates", timeout=30).json().get("result", [])
    chats = [u["message"]["chat"]["id"] for u in ups if "message" in u]
    if not chats:
        raise SystemExit("✘ Bot chưa nhận tin nào. Mở Telegram, nhắn 'start' cho bot rồi chạy lại.")
    gs.put("TELEGRAM_CHAT_ID", str(chats[-1]))
    requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": chats[-1],
                  "text": "✅ auto-content-studio đã kết nối Telegram."}, timeout=30)


# ---------------- Kiểm tra tổng ----------------
REQUIRED = ["ANTHROPIC_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY", "DRIVE_ROOT_FOLDER_ID", "GOOGLE_CLIENT_ID",
            "GOOGLE_CLIENT_SECRET", "GOOGLE_DRIVE_REFRESH_TOKEN", "YT_REFRESH_TOKEN_BMA", "YT_REFRESH_TOKEN_CN",
            "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"] + [f"FB_PAGE_{t}_{k}" for k in PAGES for t in ("ID", "TOKEN")]


def check(gs: GitHubSecrets) -> None:
    have = gs.names()
    say("### Danh sách secret")
    for n in REQUIRED:
        say(f"- {'✔' if n in have else '✘ THIẾU'} {n}")
    say("### Thử kết nối (chỉ đọc)")
    def t(label, fn):
        try:
            say(f"- ✔ {label}: {fn()}")
        except Exception as e:
            say(f"- ✘ {label}: {str(e)[:160]}")
    def supa():
        r = requests.get(env("SUPABASE_URL").rstrip("/") + "/rest/v1/studio_kv?select=key&limit=1", timeout=30,
                         headers={"apikey": env("SUPABASE_SERVICE_KEY"), "Authorization": "Bearer " + env("SUPABASE_SERVICE_KEY")})
        r.raise_for_status(); return "bảng studio_* sẵn sàng"
    def gtoken(refresh):
        return requests.post("https://oauth2.googleapis.com/token", timeout=30, data={"client_id": env("GOOGLE_CLIENT_ID"),
                             "client_secret": env("GOOGLE_CLIENT_SECRET"), "refresh_token": env(refresh),
                             "grant_type": "refresh_token"}).json()["access_token"]
    def drive():
        j = requests.get(f"https://www.googleapis.com/drive/v3/files/{env('DRIVE_ROOT_FOLDER_ID')}", params={"fields": "name"},
                         headers={"Authorization": "Bearer " + gtoken("GOOGLE_DRIVE_REFRESH_TOKEN")}, timeout=30).json()
        return "thư mục " + j["name"]
    def yt(ref):
        j = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                         headers={"Authorization": "Bearer " + gtoken(ref)}, timeout=30).json()
        return "kênh " + j["items"][0]["snippet"]["title"]
    def fb(k):
        j = requests.get(f"{GRAPH}/{env('FB_PAGE_ID_' + k)}", params={"fields": "name", "access_token": env("FB_PAGE_TOKEN_" + k)},
                         timeout=30).json()
        return j["name"]
    def claude():
        r = requests.get("https://api.anthropic.com/v1/models", timeout=30,
                         headers={"x-api-key": env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"})
        r.raise_for_status(); return "khóa hợp lệ (không tốn phí)"
    t("Supabase", supa); t("Google Drive", drive); t("YouTube Bật Mí AI", lambda: yt("YT_REFRESH_TOKEN_BMA"))
    t("YouTube Deal Ngon", lambda: yt("YT_REFRESH_TOKEN_CN")); t("Claude API", claude)
    for k, (_, label) in PAGES.items():
        t(f"Page {label}", lambda k=k: fb(k))
    gs.set_var("STUDIO_DRY_RUN", "0")
    gs.set_var("STUDIO_VISIBILITY", "private")


def main(step: str) -> None:
    if step == "google_link":
        return google_links()
    gs = GitHubSecrets()
    {"facebook": facebook, "google_luu": google_save, "telegram": telegram, "kiem_tra": check}[step](gs)


if __name__ == "__main__":
    main(sys.argv[1])
