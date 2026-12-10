from __future__ import annotations
import time
from typing import Callable, TypeVar

import requests

T = TypeVar("T")


class RetryableError(RuntimeError):
    pass


def with_retry(fn: Callable[[], T], attempts: int = 3, base_delay: float = 2.0,
               retry_on: tuple = (RetryableError, requests.ConnectionError, requests.Timeout)) -> T:
    last = None
    for i in range(attempts):
        try:
            return fn()
        except retry_on as e:  # type: ignore[misc]
            last = e
            if i < attempts - 1:
                time.sleep(base_delay * (2 ** i))
    raise last  # type: ignore[misc]


def check_response(r: requests.Response, what: str) -> requests.Response:
    if r.status_code == 429 or r.status_code >= 500:
        raise RetryableError(f"{what}: HTTP {r.status_code} {r.text[:300]}")
    if r.status_code >= 400:
        raise RuntimeError(f"{what}: HTTP {r.status_code} {r.text[:500]}")
    return r
