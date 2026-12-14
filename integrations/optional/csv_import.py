"""Zero-dependency CSV import adapter for user-supplied SEO datasets (stdlib only, no pandas).

Supports 6 dataset types with explicit column mapping, type & ISO-date validation,
duplicate detection, provenance metadata, and strict rejection of unknown columns
or malformed rows (never silently reinterpreting unknown columns).
"""

from __future__ import annotations

import csv
import datetime as _dt
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.redaction import redact_text, redact_url

# Required and optional canonical columns per dataset type
DATASET_SCHEMAS: dict[str, dict[str, tuple[str, ...]]] = {
    "search_performance": {
        "required": ("landing_page", "clicks", "impressions"),
        "optional": ("query", "country", "device", "ctr", "average_position", "date"),
    },
    "analytics": {
        "required": ("landing_page", "sessions"),
        "optional": ("users", "conversions", "event_name", "date"),
    },
    "backlinks": {
        "required": ("source_url", "target_url"),
        "optional": ("anchor_text", "first_seen", "rel"),
    },
    "keyword_metrics": {
        "required": ("keyword",),
        "optional": ("search_volume", "keyword_difficulty", "cpc", "intent", "language"),
    },
    "crawl_exports": {
        "required": ("url", "http_status"),
        "optional": ("title", "canonical_url", "indexability", "crawlability"),
    },
    "performance_metrics": {
        "required": ("url", "metric", "value"),
        "optional": ("unit", "measurement_type", "device", "date"),
    },
}

_INT_COLS: frozenset[str] = frozenset({"clicks", "impressions", "sessions", "users", "conversions", "search_volume", "http_status"})
_FLOAT_COLS: frozenset[str] = frozenset({"ctr", "average_position", "keyword_difficulty", "cpc", "value"})
_DATE_COLS: frozenset[str] = frozenset({"date", "first_seen"})
_URL_COLS: frozenset[str] = frozenset({"url", "landing_page", "source_url", "target_url", "canonical_url"})


@dataclass(frozen=True)
class CSVImportResult:
    dataset_type: str
    status: str  # "ok" | "partial" | "rejected"
    rows: tuple[dict[str, Any], ...]
    rejected_rows: tuple[dict[str, Any], ...]
    duplicate_count: int
    unknown_columns: tuple[str, ...]
    source_metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_type": self.dataset_type,
            "status": self.status,
            "valid_row_count": len(self.rows),
            "rejected_row_count": len(self.rejected_rows),
            "duplicate_count": self.duplicate_count,
            "unknown_columns": list(self.unknown_columns),
            "source_metadata": dict(self.source_metadata),
            "rows": list(self.rows),
            "rejected_rows": list(self.rejected_rows),
        }


def _normalize_date(raw: str) -> str | None:
    clean = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return _dt.datetime.strptime(clean, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def import_csv_dataset(
    csv_input: str | Path,
    *,
    dataset_type: str,
    column_mapping: dict[str, str] | None = None,
    reject_unknown_columns: bool = True,
) -> CSVImportResult:
    """Strictly parse and validate a CSV dataset using stdlib ``csv`` (no pandas)."""
    if dataset_type not in DATASET_SCHEMAS:
        raise ValueError(f"Unknown dataset_type {dataset_type!r}; expected one of {sorted(DATASET_SCHEMAS)}.")

    source_name = "<inline_csv>"
    if isinstance(csv_input, Path) or (
        isinstance(csv_input, str) and "\n" not in csv_input and Path(csv_input).is_file()
    ):
        p = Path(csv_input)
        source_name = p.name
        raw_text = p.read_text(encoding="utf-8-sig")
    else:
        raw_text = str(csv_input)

    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
    schema = DATASET_SCHEMAS[dataset_type]
    allowed_cols = set(schema["required"]) | set(schema["optional"])
    col_map = {k.strip().lower(): v.strip().lower() for k, v in (column_mapping or {}).items()}

    reader = csv.DictReader(io.StringIO(raw_text))
    raw_fields = [f.strip() for f in (reader.fieldnames or []) if f]
    mapped_fields = [col_map.get(f.lower(), f.lower()) for f in raw_fields]
    unknown = tuple(sorted(c for c in mapped_fields if c not in allowed_cols))

    missing_req = [req for req in schema["required"] if req not in mapped_fields]
    source_meta = {
        "source_file": source_name,
        "imported_at": now_iso,
        "provenance": "user_export",
        "schema_version": SCHEMA_VERSION,
    }

    if missing_req or (reject_unknown_columns and unknown):
        reasons = []
        if missing_req:
            reasons.append(f"Missing required columns: {missing_req}")
        if unknown:
            reasons.append(f"Unknown unmapped columns rejected: {list(unknown)}")
        return CSVImportResult(
            dataset_type=dataset_type,
            status="rejected",
            rows=(),
            rejected_rows=({"row": 0, "reason": "; ".join(reasons)},),
            duplicate_count=0,
            unknown_columns=unknown,
            source_metadata=source_meta,
        )

    valid_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []
    seen_fingerprints: set[str] = set()
    dup_count = 0

    for row_idx, raw_row in enumerate(reader, start=1):
        norm_row: dict[str, Any] = {}
        row_err: str | None = None

        for orig_k, orig_v in raw_row.items():
            if not orig_k:
                continue
            canon_k = col_map.get(orig_k.strip().lower(), orig_k.strip().lower())
            if canon_k not in allowed_cols:
                continue
            val_str = (orig_v or "").strip()
            if val_str == "":
                norm_row[canon_k] = None
                continue

            # Defend against CSV formula injection (=, +, -, @ prefix on strings)
            if val_str[0] in ("=", "+", "@") and canon_k not in _FLOAT_COLS and canon_k not in _INT_COLS:
                row_err = f"Potentially unsafe formula-prefixed cell in column '{canon_k}'."
                break

            if canon_k in _INT_COLS:
                try:
                    ival = int(float(val_str))
                    if ival < 0:
                        raise ValueError("negative")
                    norm_row[canon_k] = ival
                except ValueError:
                    row_err = f"Invalid non-negative integer in '{canon_k}': {val_str!r}"
                    break
            elif canon_k in _FLOAT_COLS:
                try:
                    fval = float(val_str)
                    if fval < 0:
                        raise ValueError("negative")
                    norm_row[canon_k] = fval
                except ValueError:
                    row_err = f"Invalid non-negative number in '{canon_k}': {val_str!r}"
                    break
            elif canon_k in _DATE_COLS:
                iso_d = _normalize_date(val_str)
                if iso_d is None:
                    row_err = f"Invalid date in '{canon_k}': {val_str!r}"
                    break
                norm_row[canon_k] = iso_d
            elif canon_k in _URL_COLS:
                norm_row[canon_k] = redact_url(val_str)
            else:
                norm_row[canon_k] = redact_text(val_str)

        if row_err is None:
            for req in schema["required"]:
                if norm_row.get(req) is None:
                    row_err = f"Missing required value in column '{req}'."
                    break

        if row_err is not None:
            rejected_rows.append({"row": row_idx, "reason": row_err})
            continue

        fp = repr(sorted(norm_row.items()))
        if fp in seen_fingerprints:
            dup_count += 1
            continue
        seen_fingerprints.add(fp)
        valid_rows.append(norm_row)

    status = "ok" if valid_rows and not rejected_rows else ("partial" if valid_rows else "rejected")
    return CSVImportResult(
        dataset_type=dataset_type,
        status=status,
        rows=tuple(valid_rows),
        rejected_rows=tuple(rejected_rows),
        duplicate_count=dup_count,
        unknown_columns=unknown,
        source_metadata=source_meta,
    )
