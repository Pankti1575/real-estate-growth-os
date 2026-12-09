"""Logging setup: readable lines locally, one JSON object per line on servers (SRS NFR-OBS-001).

Every log line inside a request carries its request id (also returned to the client in the
`X-Request-ID` header), so a user's bug report can be traced to the exact log lines.
Phone numbers and email addresses are masked in every line (SRS SEC-DATA-005).
"""

import json
import logging
import re
import sys
from datetime import UTC, datetime

from app.core.config import settings
from app.core.request_context import request_id_var

_EMAIL = re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_PHONE = re.compile(r"(?<![\w-])(?:\+?91[\s-]?)?[6-9]\d{5}(\d{4})(?![\w-])")


def mask_sensitive(text: str) -> str:
    """'priya.shah@example.com' -> 'p***@example.com'; '+919876543210' -> '******3210'."""
    text = _EMAIL.sub(r"\1***@\2", text)
    return _PHONE.sub(r"******\1", text)


class _ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        record.msg = mask_sensitive(record.getMessage())
        record.args = ()
        return True


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exc_info"] = mask_sensitive(self.formatException(record.exc_info))
        return json.dumps(entry, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(_ContextFilter())
    if settings.is_local:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-7s [%(request_id)s] %(name)s: %(message)s")
        )
    else:
        handler.setFormatter(_JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(settings.log_level.upper())
    # SQL echo is noisy; turn it on temporarily with LOG_LEVEL=DEBUG if you need it.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
