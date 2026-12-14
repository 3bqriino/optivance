"""Authorized SERP evidence ingestion and structured feature representation (stdlib only).

Security & epistemic invariants:
- Does NOT scrape Google or Bing and never bypasses CAPTCHAs or bot checks.
- Accepts ONLY user-provided exports, manual observations, or explicitly authorized
  structured datasets.
- Every SERP feature requires explicit source, timestamp, query, locale, and provenance.
- When no SERP source is provided, reports explicit ``status="unavailable"`` without
  inventing rankings or assuming SERP features exist.
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scripts.core.redaction import redact_url

SERP_FEATURE_TYPES: frozenset[str] = frozenset(
    {
        "organic",
        "featured_snippet",
        "ai_overview",
        "people_also_ask",
        "local_pack",
        "image_pack",
        "video",
        "shopping",
        "knowledge_panel",
        "other",
    }
)

ALLOWED_SERP_SOURCES: frozenset[str] = frozenset(
    {
        "user_export",
        "manual_observation",
        "authorized_provider",
    }
)


@dataclass(frozen=True)
class SERPResultEntry:
    position: int
    url: str
    title: str
    domain: str
    result_type: str = "organic"

    def to_dict(self) -> dict[str, Any]:
        return {
            "position": self.position,
            "url": redact_url(self.url),
            "title": self.title,
            "domain": self.domain,
            "result_type": self.result_type,
        }


@dataclass(frozen=True)
class SERPFeatureObservation:
    feature_type: str
    query: str
    locale: str
    observed_at: str
    source: str
    device: str
    evidence_reference: str
    confidence: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "feature_type": self.feature_type,
            "query": self.query,
            "locale": self.locale,
            "observed_at": self.observed_at,
            "source": self.source,
            "device": self.device,
            "evidence_reference": self.evidence_reference,
            "confidence": self.confidence,
            "details": dict(self.details),
        }


@dataclass(frozen=True)
class SERPQuerySnapshot:
    query: str
    locale: str
    device: str
    observed_at: str
    source: str
    organic_results: tuple[SERPResultEntry, ...]
    features: tuple[SERPFeatureObservation, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "locale": self.locale,
            "device": self.device,
            "observed_at": self.observed_at,
            "source": self.source,
            "organic_results": [r.to_dict() for r in self.organic_results],
            "features": [f.to_dict() for f in self.features],
        }


@dataclass(frozen=True)
class SERPImportResult:
    status: str  # "available" | "unavailable" | "invalid"
    snapshots: tuple[SERPQuerySnapshot, ...] = ()
    rejected_records: tuple[dict[str, Any], ...] = ()
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "snapshot_count": len(self.snapshots),
            "snapshots": [s.to_dict() for s in self.snapshots],
            "rejected_records": list(self.rejected_records),
            "reason": self.reason,
        }


def missing_serp_status(reason: str = "No user-supplied or authorized SERP dataset provided.") -> SERPImportResult:
    """Explicit unavailable SERP status (never fabricates rankings or SERP features)."""
    return SERPImportResult(status="unavailable", snapshots=(), rejected_records=(), reason=reason)


def _is_valid_iso_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        _dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def import_serp_observations(raw_input: str | Path | dict[str, Any] | list[dict[str, Any]]) -> SERPImportResult:
    """Validate and ingest user-provided or authorized SERP observation records."""
    if isinstance(raw_input, Path) or (
        isinstance(raw_input, str) and not raw_input.lstrip().startswith(("[", "{")) and Path(raw_input).is_file()
    ):
        payload = json.loads(Path(raw_input).read_text(encoding="utf-8-sig"))
    elif isinstance(raw_input, str):
        payload = json.loads(raw_input)
    else:
        payload = raw_input

    records = payload.get("serp_observations", []) if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        return SERPImportResult(
            status="invalid",
            reason="SERP payload must be a list or an object containing 'serp_observations'.",
        )

    snapshots: list[SERPQuerySnapshot] = []
    rejected: list[dict[str, Any]] = []

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            rejected.append({"index": idx, "reason": "Record must be a JSON object."})
            continue
        query = str(rec.get("query", "")).strip()
        locale = str(rec.get("locale", "")).strip()
        observed_at = rec.get("observed_at")
        source = str(rec.get("source", "")).strip()
        device = str(rec.get("device", "unknown")).strip().lower()

        if not query or not locale:
            rejected.append({"index": idx, "reason": "Missing required 'query' or 'locale'."})
            continue
        if not _is_valid_iso_timestamp(observed_at):
            rejected.append({"index": idx, "query": query, "reason": "Missing or invalid ISO 8601 'observed_at' timestamp."})
            continue
        if source not in ALLOWED_SERP_SOURCES:
            rejected.append(
                {
                    "index": idx,
                    "query": query,
                    "reason": f"Invalid SERP source {source!r}; expected one of {sorted(ALLOWED_SERP_SOURCES)}.",
                }
            )
            continue

        organic_list: list[SERPResultEntry] = []
        for pos_idx, item in enumerate(rec.get("organic_results") or [], start=1):
            if not isinstance(item, dict) or not item.get("url"):
                continue
            pos = item.get("position", pos_idx)
            if not isinstance(pos, int) or pos < 1:
                continue
            url = str(item["url"]).strip()
            domain = str(item.get("domain") or "").strip().lower()
            if not domain and "://" in url:
                domain = url.split("://", 1)[1].split("/", 1)[0].split(":", 1)[0].lower()
            organic_list.append(
                SERPResultEntry(
                    position=pos,
                    url=url,
                    title=str(item.get("title", "")).strip(),
                    domain=domain,
                )
            )

        feature_list: list[SERPFeatureObservation] = []
        for feat in rec.get("features") or []:
            if not isinstance(feat, dict):
                continue
            ftype = str(feat.get("feature_type", "")).strip().lower()
            if ftype not in SERP_FEATURE_TYPES:
                continue
            ev_ref = str(feat.get("evidence_reference", "")).strip()
            if not ev_ref:
                # Never accept unsupported feature claims (e.g. AI Overview without evidence)
                rejected.append(
                    {
                        "index": idx,
                        "query": query,
                        "reason": f"SERP feature '{ftype}' rejected: missing required 'evidence_reference'.",
                    }
                )
                continue
            conf = "High" if source == "authorized_provider" else "Medium"
            feature_list.append(
                SERPFeatureObservation(
                    feature_type=ftype,
                    query=query,
                    locale=locale,
                    observed_at=str(observed_at),
                    source=source,
                    device=device,
                    evidence_reference=ev_ref,
                    confidence=conf,
                    details=dict(feat.get("details") or {}),
                )
            )

        snapshots.append(
            SERPQuerySnapshot(
                query=query,
                locale=locale,
                device=device,
                observed_at=str(observed_at),
                source=source,
                organic_results=tuple(organic_list),
                features=tuple(feature_list),
            )
        )

    status = "available" if snapshots else ("invalid" if rejected else "unavailable")
    return SERPImportResult(
        status=status,
        snapshots=tuple(snapshots),
        rejected_records=tuple(rejected),
        reason="ok" if snapshots else "No valid SERP snapshots imported.",
    )
