"""Đổi refresh token Google lấy access token (dùng cho Drive và YouTube). Cache trong tiến trình."""
from __future__ import annotations
import time

import requests

from .config import Config
from .retry import check_response, with_retry

_cache: dict[str, tuple[str, float]] = {}


def access_token(refresh_env: str) -> str:
    tok, exp = _cache.get(refresh_env, ("", 0.0))
    if tok and exp > time.time() + 60:
        return tok

    def go():
        return check_response(requests.post("https://oauth2.googleapis.com/token", data={
            "client_id": Config.secret("GOOGLE_CLIENT_ID"),
            "client_secret": Config.secret("GOOGLE_CLIENT_SECRET"),
            "refresh_token": Config.secret(refresh_env),
            "grant_type": "refresh_token"}, timeout=60), "google token")
    j = with_retry(go).json()
    _cache[refresh_env] = (j["access_token"], time.time() + int(j.get("expires_in", 3600)))
    return j["access_token"]
