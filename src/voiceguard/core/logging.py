"""Structured (JSON) logging with masking of sensitive values.

Application code never logs transcript text. The masking step is a defence-in-depth
layer in case a message accidentally contains card numbers or e-mail addresses.
"""
from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone

_DIGITS = re.compile(r"\b(?:\d[ -]?){9,19}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")


def mask_sensitive(text: str) -> str:
    """Mask long digit runs (keeping the last 2 digits) and e-mail addresses."""

    def _mask_digits(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return "*" * (len(digits) - 2) + digits[-2:]

    return _EMAIL.sub("[email]", _DIGITS.sub(_mask_digits, text))


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": mask_sensitive(record.getMessage()),
        }
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            for key, value in extra.items():
                payload[key] = mask_sensitive(value) if isinstance(value, str) else value
        if record.exc_info and record.exc_info[0] is not None:
            payload["exc_type"] = record.exc_info[0].__name__
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level)
    logging.getLogger("uvicorn.access").disabled = True


def log_event(logger: logging.Logger, message: str, **fields: object) -> None:
    """Emit one structured log line carrying extra key/value fields."""
    logger.info(message, extra={"fields": fields})
