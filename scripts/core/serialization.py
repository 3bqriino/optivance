"""Deterministic UTF-8 JSON serialization and strict parsing (stdlib only)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from scripts.core.errors import SerializationError


def _reject_non_finite_constant(value: str) -> Any:
    raise SerializationError(
        f"Non-standard JSON numeric constant is not permitted: {value!r}",
        details={"constant": value},
    )


def dumps_deterministic(data: Any, *, indent: int | None = None) -> str:
    """Serialize data to canonical, deterministic UTF-8 JSON.

    - Keys are always sorted lexicographically (`sort_keys=True`).
    - Non-finite floats (`NaN`, `Infinity`, `-Infinity`) are rejected (`allow_nan=False`).
    - Compact mode uses canonical separators (`,`, `:`).
    """
    separators = (",", ":") if indent is None else (",", ": ")
    try:
        return json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            indent=indent,
            separators=separators,
        )
    except (TypeError, ValueError) as exc:
        raise SerializationError(
            f"Failed to serialize payload to deterministic JSON: {exc}",
            details={"reason": str(exc)},
        ) from exc


def loads_strict(raw: str | bytes) -> Any:
    """Parse UTF-8 JSON strictly, rejecting NaN/Infinity constants."""
    if isinstance(raw, bytes):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SerializationError(
                f"Input bytes are not valid UTF-8: {exc}",
                details={"reason": str(exc)},
            ) from exc
    elif isinstance(raw, str):
        text = raw
    else:
        raise SerializationError(
            f"Expected str or bytes for JSON parsing, got {type(raw).__name__}",
            details={"actual_type": type(raw).__name__},
        )

    try:
        return json.loads(text, parse_constant=_reject_non_finite_constant)
    except SerializationError:
        raise
    except json.JSONDecodeError as exc:
        raise SerializationError(
            f"Invalid JSON input at line {exc.lineno}, column {exc.colno}: {exc.msg}",
            details={"line": exc.lineno, "column": exc.colno, "reason": exc.msg},
        ) from exc


def emit_json(
    data: Any,
    *,
    stream: TextIO = sys.stdout,
    indent: int | None = 2,
) -> None:
    """Write deterministic JSON followed by a single trailing newline to stdout."""
    rendered = dumps_deterministic(data, indent=indent)
    stream.write(rendered + "\n")
    stream.flush()


def load_json_file(path: str | Path) -> Any:
    """Read and strictly parse a UTF-8 JSON file (read-only)."""
    file_path = Path(path)
    try:
        raw_bytes = file_path.read_bytes()
    except OSError as exc:
        raise SerializationError(
            f"Unable to read JSON file '{file_path}': {exc}",
            details={"path": str(file_path), "reason": str(exc)},
        ) from exc
    return loads_strict(raw_bytes)
