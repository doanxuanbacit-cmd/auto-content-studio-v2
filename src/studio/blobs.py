"""Kho file (video, kịch bản .md, bản tin). Chạy thật: Google Drive thư mục KHO-NOI-DUNG-CHUNG.
Chạy thử: thư mục data/blobs."""
from __future__ import annotations
import json
import os
import shutil
from pathlib import Path

import requests

from .config import Config
from .google_auth import access_token
from .retry import check_response, with_retry


class LocalBlobs:
    def __init__(self, root: Path):
        self.root = Path(root); self.root.mkdir(parents=True, exist_ok=True)

    def put(self, local: Path, key: str) -> str:
        dest = self.root / key; dest.parent.mkdir(parents=True, exist_ok=True)
        if Path(local).resolve() != dest.resolve():
            shutil.copyfile(local, dest)
        return f"local:{key}"

    def put_text(self, text: str, key: str) -> str:
        dest = self.root / key; dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8"); return f"local:{key}"

    def get(self, ref: str, dest: Path) -> Path:
        shutil.copyfile(self.root / ref.split(":", 1)[1], dest); return dest

    def get_text(self, key: str) -> str | None:
        p = self.root / key
        return p.read_text(encoding="utf-8") if p.exists() else None


class DriveBlobs:
    """Google Drive qua REST, OAuth refresh token của tài khoản anh Bắc (scope drive.file).
    key dạng 'VIDEO/2026-12-11/BMA-01.mp4' -> tạo thư mục con tương ứng dưới thư mục gốc."""
    API = "https://www.googleapis.com/drive/v3"
    UP = "https://www.googleapis.com/upload/drive/v3/files"

    def __init__(self, root_folder_id: str):
        self.root = root_folder_id
        self._folders: dict[str, str] = {}

    def _h(self):
        return {"Authorization": "Bearer " + access_token("GOOGLE_DRIVE_REFRESH_TOKEN")}

    def _find(self, name: str, parent: str, folder: bool) -> str | None:
        q = f"name = '{name.replace(chr(39), chr(92) + chr(39))}' and '{parent}' in parents and trashed = false"
        if folder:
            q += " and mimeType = 'application/vnd.google-apps.folder'"
        r = with_retry(lambda: check_response(requests.get(f"{self.API}/files", headers=self._h(),
                       params={"q": q, "fields": "files(id)", "pageSize": 1}, timeout=60), "drive find"))
        files = r.json().get("files", [])
        return files[0]["id"] if files else None

    def _folder(self, path: str) -> str:
        parent = self.root
        acc = ""
        for part in [p for p in path.split("/") if p]:
            acc += "/" + part
            if acc in self._folders:
                parent = self._folders[acc]; continue
            fid = self._find(part, parent, True)
            if not fid:
                r = with_retry(lambda: check_response(requests.post(f"{self.API}/files", headers=self._h(), json={
                    "name": part, "mimeType": "application/vnd.google-apps.folder", "parents": [parent]},
                    timeout=60), "drive mkdir"))
                fid = r.json()["id"]
            self._folders[acc] = parent = fid
        return parent

    def put(self, local: Path, key: str) -> str:
        folder, name = os.path.split(key)
        parent = self._folder(folder)
        meta = {"name": name, "parents": [parent]}
        init = with_retry(lambda: check_response(requests.post(self.UP + "?uploadType=resumable", headers={
            **self._h(), "Content-Type": "application/json; charset=UTF-8"}, data=json.dumps(meta), timeout=60),
            "drive init"))
        url = init.headers["Location"]
        with open(local, "rb") as fh:
            r = with_retry(lambda: check_response(requests.put(url, data=fh, timeout=600), "drive upload"))
        return "drive:" + r.json()["id"]

    def put_text(self, text: str, key: str) -> str:
        tmp = Path("/tmp") / key.replace("/", "_")
        tmp.write_text(text, encoding="utf-8")
        return self.put(tmp, key)

    def get(self, ref: str, dest: Path) -> Path:
        fid = ref.split(":", 1)[1]
        with requests.get(f"{self.API}/files/{fid}?alt=media", headers=self._h(), stream=True, timeout=600) as r:
            check_response(r, "drive download")
            with open(dest, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
        return dest

    def get_text(self, key: str) -> str | None:
        folder, name = os.path.split(key)
        fid = self._find(name, self._folder(folder), False)
        if not fid:
            return None
        r = check_response(requests.get(f"{self.API}/files/{fid}?alt=media", headers=self._h(), timeout=60), "drive get")
        return r.content.decode("utf-8")


def get_blobs(cfg: Config):
    if cfg.dry_run or not os.environ.get("DRIVE_ROOT_FOLDER_ID"):
        return LocalBlobs(cfg.data_dir / "blobs")
    return DriveBlobs(Config.secret("DRIVE_ROOT_FOLDER_ID"))
