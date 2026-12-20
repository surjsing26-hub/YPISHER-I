"""Shared validation and file helpers."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path


SESSION_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def valid_session_id(value):
    return isinstance(value, str) and SESSION_ID_RE.fullmatch(value) is not None


def read_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default
