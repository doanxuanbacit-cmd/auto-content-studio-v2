"""Nhật ký: in ra console (không in khóa) + ghi sự kiện vào store để báo cáo."""
from __future__ import annotations
import logging
import re
import sys

_SECRET_PAT = re.compile(r"(access_token=|key=|Bearer\s+|Authorization:\s*)[^\s&\"']+", re.I)


class _Redact(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = _SECRET_PAT.sub(r"\1***", str(record.msg))
        return True


def get_logger(name: str = "studio") -> logging.Logger:
    log = logging.getLogger(name)
    if not log.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        h.addFilter(_Redact())
        log.addHandler(h)
        log.setLevel(logging.INFO)
    return log


def redact(text: str) -> str:
    return _SECRET_PAT.sub(r"\1***", text)
