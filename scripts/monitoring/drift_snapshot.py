"""Portable, integrity-checked Monitoring Snapshot model (stdlib only)."""

from __future__ import annotations

import datetime as _dt
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scripts.core.errors import SecurityError
from scripts.core.redaction import redact_data
from scripts.core.serialization import dumps_deterministic, loads_strict


def _compute_payload_sha256(body: dict[str, Any]) -> str:
    canonical = dumps_deterministic(body)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class MonitoringSnapshot:
    snapshot_id: str
    site_id: str
    collected_at: str
    source_provider: str
    source_date_range: tuple[str, str] | None
    data_coverage: dict[str, Any]
    pages: tuple[dict[str, Any], ...] = ()
    technical_findings: tuple[dict[str, Any], ...] = ()
    search_performance: dict[str, Any] | None = None
    indexing_observations: tuple[dict[str, Any], ...] = ()
    cwv_observations: tuple[dict[str, Any], ...] = ()
    content_metrics: dict[str, Any] = field(default_factory=dict)
    conversion_observations: dict[str, Any] | None = None
    missing_data: tuple[str, ...] = ()
    confidence: str = "Confirmed"
    provenance: str = "tier1_deterministic_crawl"
    snapshot_sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        body = redact_data(
            {
                "snapshot_version": "1.0.0",
                "snapshot_id": self.snapshot_id,
                "site_id": self.site_id,
                "collected_at": self.collected_at,
                "source_provider": self.source_provider,
                "source_date_range": list(self.source_date_range) if self.source_date_range else None,
                "data_coverage": dict(self.data_coverage),
                "pages": list(self.pages),
                "technical_findings": list(self.technical_findings),
                "search_performance": self.search_performance,
                "indexing_observations": list(self.indexing_observations),
                "cwv_observations": list(self.cwv_observations),
                "content_metrics": dict(self.content_metrics),
                "conversion_observations": self.conversion_observations,
                "missing_data": list(self.missing_data),
                "confidence": self.confidence,
                "provenance": self.provenance,
            }
        )
        digest = _compute_payload_sha256(body)
        body["snapshot_sha256"] = digest
        return body


def create_monitoring_snapshot(
    *,
    snapshot_id: str,
    site_id: str,
    source_provider: str = "optivance_tier1",
    source_date_range: tuple[str, str] | None = None,
    pages: list[dict[str, Any]] | None = None,
    technical_findings: list[dict[str, Any]] | None = None,
    search_performance: dict[str, Any] | None = None,
    indexing_observations: list[dict[str, Any]] | None = None,
    cwv_observations: list[dict[str, Any]] | None = None,
    content_metrics: dict[str, Any] | None = None,
    conversion_observations: dict[str, Any] | None = None,
    collected_at: str | None = None,
    confidence: str = "Confirmed",
    provenance: str = "tier1_deterministic_crawl",
) -> MonitoringSnapshot:
    now_iso = collected_at or _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
    missing: list[str] = []
    if search_performance is None:
        missing.append("search_performance")
    if not indexing_observations:
        missing.append("indexing_observations")
    if not cwv_observations:
        missing.append("cwv_observations")
    if conversion_observations is None:
        missing.append("conversion_observations")

    snap = MonitoringSnapshot(
        snapshot_id=snapshot_id,
        site_id=site_id,
        collected_at=now_iso,
        source_provider=source_provider,
        source_date_range=source_date_range,
        data_coverage={"pages_count": len(pages or []), "findings_count": len(technical_findings or [])},
        pages=tuple(pages or ()),
        technical_findings=tuple(technical_findings or ()),
        search_performance=search_performance,
        indexing_observations=tuple(indexing_observations or ()),
        cwv_observations=tuple(cwv_observations or ()),
        content_metrics=dict(content_metrics or {}),
        conversion_observations=conversion_observations,
        missing_data=tuple(missing),
        confidence=confidence,
        provenance=provenance,
    )
    digest = snap.to_dict()["snapshot_sha256"]
    return MonitoringSnapshot(
        snapshot_id=snap.snapshot_id,
        site_id=snap.site_id,
        collected_at=snap.collected_at,
        source_provider=snap.source_provider,
        source_date_range=snap.source_date_range,
        data_coverage=snap.data_coverage,
        pages=snap.pages,
        technical_findings=snap.technical_findings,
        search_performance=snap.search_performance,
        indexing_observations=snap.indexing_observations,
        cwv_observations=snap.cwv_observations,
        content_metrics=snap.content_metrics,
        conversion_observations=snap.conversion_observations,
        missing_data=snap.missing_data,
        confidence=snap.confidence,
        provenance=snap.provenance,
        snapshot_sha256=digest,
    )


def verify_snapshot_integrity(raw: dict[str, Any]) -> bool:
    """Verify SHA-256 integrity digest of a serialized snapshot (defends against snapshot poisoning)."""
    if not isinstance(raw, dict):
        return False
    expected = raw.get("snapshot_sha256")
    if not isinstance(expected, str) or len(expected) != 64:
        return False
    body = {k: v for k, v in raw.items() if k != "snapshot_sha256"}
    return _compute_payload_sha256(body) == expected


def save_snapshot(snapshot: MonitoringSnapshot, path: Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(dumps_deterministic(snapshot.to_dict(), indent=2) + "\n", encoding="utf-8")
    return p


def load_snapshot(path: Path, *, verify_integrity: bool = True) -> dict[str, Any]:
    raw = loads_strict(Path(path).read_bytes())
    if not isinstance(raw, dict) or "snapshot_id" not in raw or "site_id" not in raw:
        raise SecurityError("Malformed monitoring snapshot structure.", code="MALFORMED_SNAPSHOT")
    if verify_integrity and not verify_snapshot_integrity(raw):
        raise SecurityError(
            "Monitoring snapshot failed SHA-256 integrity verification (possible tampering/poisoning).",
            code="SNAPSHOT_INTEGRITY_FAILED",
        )
    return raw
