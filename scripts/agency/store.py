"""Small local JSON store helpers shared by the agency and change-tracking modules (stdlib only)."""

from __future__ import annotations

import datetime as _dt
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from scripts.core.errors import SerializationError


def now_iso() -> str:
    return _dt.datetime.now(tz=_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_day(value: str) -> _dt.date:
    """Parse YYYY-MM-DD or raise ValueError with a readable message."""
    try:
        return _dt.date.fromisoformat(str(value).strip()[:10])
    except ValueError as exc:
        raise ValueError(f"Invalid date {value!r}; use YYYY-MM-DD.") from exc


def read_json(path: Path, default: Any) -> Any:
    """Read a store. A damaged file raises instead of being treated as empty, so it is never overwritten."""
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise SerializationError(f"Store file is damaged and was left untouched: {path} ({exc})") from exc


def write_json(path: Path, data: Any) -> Path:
    """Write atomically: a crash mid-write leaves the previous file intact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


def csv_safe(value: Any) -> str:
    """Neutralize spreadsheet formulas (=, +, -, @, tab, CR) in exported cells."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
