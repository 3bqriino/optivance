"""Core Web Vitals evidence model and Tier 1 local technical performance observations (stdlib only).

Design invariants:
- Strictly separates ``field`` (CrUX/RUM), ``lab`` (Lighthouse/synthetic), and
  ``local_observation`` (Tier 1 HTTP/HTML measurements).
- Never fabricates Core Web Vitals field data when no PSI/CrUX provider is configured.
- Uses official web.dev Core Web Vitals 75th-percentile thresholds (verified 2026-12-13):
  - LCP: Good <= 2500 ms, Needs Improvement <= 4000 ms, Poor > 4000 ms.
  - INP: Good <= 200 ms, Needs Improvement <= 500 ms, Poor > 500 ms.
  - CLS: Good <= 0.1, Needs Improvement <= 0.25, Poor > 0.25.
"""

from __future__ import annotations

import datetime as _dt
import math
from dataclasses import dataclass, field
from typing import Any

from scripts.core.errors import OptivanceError
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult

# Official web.dev Core Web Vitals thresholds: (good_max, needs_improvement_max, canonical_unit)
CWV_THRESHOLDS: dict[str, tuple[float, float, str]] = {
    "LCP": (2500.0, 4000.0, "ms"),
    "INP": (200.0, 500.0, "ms"),
    "CLS": (0.1, 0.25, "score"),
}

ALLOWED_CWV_MEASUREMENT_TYPES: frozenset[str] = frozenset({"field", "lab"})
ALLOWED_DEVICES: frozenset[str] = frozenset({"mobile", "desktop"})
ALLOWED_SCOPES: frozenset[str] = frozenset({"url", "origin"})


class PerformanceValidationError(OptivanceError):
    """Raised when a performance provider payload is malformed or mixes evidence types."""

    error_code = "PERFORMANCE_VALIDATION_ERROR"
    exit_code = 16


def rate_cwv_metric(metric: str, value: float, *, unit: str | None = None) -> tuple[float, str, str]:
    """Validate and rate a Core Web Vital metric against official web.dev thresholds.

    Returns ``(normalized_value, canonical_unit, rating)``.
    """
    m = metric.upper().strip()
    if m not in CWV_THRESHOLDS:
        raise PerformanceValidationError(
            f"Unsupported Core Web Vital metric {metric!r}; expected one of {sorted(CWV_THRESHOLDS)}."
        )
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise PerformanceValidationError(f"Metric value must be a finite non-negative number, got {value!r}.")

    good_max, ni_max, canonical_unit = CWV_THRESHOLDS[m]
    norm_val = float(value)
    if unit is not None:
        u = unit.strip().lower()
        if m in {"LCP", "INP"}:
            if u == "s":
                norm_val = norm_val * 1000.0
            elif u != "ms":
                raise PerformanceValidationError(f"Invalid unit {unit!r} for {m}; expected 'ms' or 's'.")
        elif m == "CLS":
            if u not in {"score", "unitless", ""}:
                raise PerformanceValidationError(f"Invalid unit {unit!r} for CLS; expected 'score' or 'unitless'.")

    if norm_val <= good_max:
        rating = "good"
    elif norm_val <= ni_max:
        rating = "needs_improvement"
    else:
        rating = "poor"
    return round(norm_val, 4), canonical_unit, rating


@dataclass(frozen=True)
class CoreWebVitalsMeasurement:
    """Normalized Core Web Vital measurement preserving field vs. lab provenance."""

    metric: str  # "LCP" | "INP" | "CLS"
    value: float
    unit: str
    rating: str  # "good" | "needs_improvement" | "poor"
    measurement_type: str  # "field" | "lab"
    measurement_source: str  # e.g. "crux_api", "psi_lab", "user_export"
    device: str  # "mobile" | "desktop"
    scope: str  # "url" | "origin"
    target: str
    provider_identity: str
    evidence_provenance: str
    date_range: tuple[str, str] | None = None
    sample_metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric,
            "value": self.value,
            "unit": self.unit,
            "rating": self.rating,
            "measurement_type": self.measurement_type,
            "measurement_source": self.measurement_source,
            "device": self.device,
            "scope": self.scope,
            "target": redact_url(self.target),
            "provider_identity": self.provider_identity,
            "evidence_provenance": self.evidence_provenance,
            "date_range": list(self.date_range) if self.date_range else None,
            "sample_metadata": dict(self.sample_metadata),
        }


def normalize_cwv_record(raw: dict[str, Any]) -> CoreWebVitalsMeasurement:
    """Validate and normalize a provider-supplied CWV measurement dictionary."""
    if not isinstance(raw, dict):
        raise PerformanceValidationError("CWV record must be a dictionary.")

    metric = str(raw.get("metric", "")).upper().strip()
    norm_val, unit, rating = rate_cwv_metric(
        metric,
        raw.get("value"),  # type: ignore[arg-type]
        unit=raw.get("unit"),
    )

    mtype = str(raw.get("measurement_type", "")).strip().lower()
    if mtype not in ALLOWED_CWV_MEASUREMENT_TYPES:
        raise PerformanceValidationError(
            f"Invalid measurement_type {mtype!r}; must be 'field' or 'lab' (never mix with local observations)."
        )

    device = str(raw.get("device", "")).strip().lower()
    if device not in ALLOWED_DEVICES:
        raise PerformanceValidationError(f"Invalid device {device!r}; must be 'mobile' or 'desktop'.")

    scope = str(raw.get("scope", "url")).strip().lower()
    if scope not in ALLOWED_SCOPES:
        raise PerformanceValidationError(f"Invalid scope {scope!r}; must be 'url' or 'origin'.")

    date_range_val: tuple[str, str] | None = None
    raw_dr = raw.get("date_range")
    if raw_dr is not None:
        if not isinstance(raw_dr, (list, tuple)) or len(raw_dr) != 2:
            raise PerformanceValidationError("date_range must be a 2-element [start_date, end_date] sequence.")
        try:
            start_d = _dt.date.fromisoformat(str(raw_dr[0]))
            end_d = _dt.date.fromisoformat(str(raw_dr[1]))
        except ValueError as exc:
            raise PerformanceValidationError("date_range entries must be ISO 8601 YYYY-MM-DD dates.") from exc
        if start_d > end_d:
            raise PerformanceValidationError("date_range start_date must not be after end_date.")
        date_range_val = (str(raw_dr[0]), str(raw_dr[1]))

    target = str(raw.get("target", "")).strip()
    if not target:
        raise PerformanceValidationError("CWV record requires a non-empty 'target' URL or origin.")

    provider_id = str(raw.get("provider_identity", "")).strip()
    source = str(raw.get("measurement_source", "")).strip()
    provenance = str(raw.get("evidence_provenance", "")).strip()
    if not provider_id or not source or not provenance:
        raise PerformanceValidationError(
            "CWV record requires non-empty 'provider_identity', 'measurement_source', and 'evidence_provenance'."
        )

    return CoreWebVitalsMeasurement(
        metric=metric,
        value=norm_val,
        unit=unit,
        rating=rating,
        measurement_type=mtype,
        measurement_source=source,
        device=device,
        scope=scope,
        target=target,
        provider_identity=provider_id,
        evidence_provenance=provenance,
        date_range=date_range_val,
        sample_metadata=dict(raw.get("sample_metadata") or {}),
    )


@dataclass(frozen=True)
class ProviderResultEnvelope:
    """Provider-neutral measurement result envelope for Phase 7 integration compatibility."""

    provider_id: str
    status: str  # "available" | "unavailable" | "error"
    measurement_type: str  # "field" | "lab" | "search_telemetry" | "none"
    evidence_provenance: str
    fetched_at: str
    quota_metadata: dict[str, Any] = field(default_factory=dict)
    data: Any = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "status": self.status,
            "measurement_type": self.measurement_type,
            "evidence_provenance": self.evidence_provenance,
            "fetched_at": self.fetched_at,
            "quota_metadata": dict(self.quota_metadata),
            "data": self.data,
            "reason": self.reason,
        }


def missing_provider_envelope(provider_id: str, *, reason: str = "Provider is not configured in Tier 1.") -> ProviderResultEnvelope:
    """Return an explicit unavailable provider envelope (never fabricates metrics)."""
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
    return ProviderResultEnvelope(
        provider_id=provider_id,
        status="unavailable",
        measurement_type="none",
        evidence_provenance="missing_optional_provider",
        fetched_at=now_iso,
        quota_metadata={},
        data=None,
        reason=reason,
    )


@dataclass(frozen=True)
class LocalPerformanceObservation:
    """Tier 1 deterministic technical performance observation (NOT Core Web Vitals field data)."""

    url: str
    http_status: int | None
    elapsed_ms: float
    decoded_html_bytes: int
    redirect_count: int
    content_encoding: str | None
    cache_control: str | None
    image_count: int
    images_missing_dimensions: int
    render_blocking_scripts: int
    render_blocking_stylesheets: int
    compression_negotiated: bool = False
    requested_encoding: str = "identity"
    transfer_size_note: str = (
        "decoded_html_bytes measures uncompressed/decoded HTML bytes received under "
        "Accept-Encoding: identity; on-wire compressed transfer size was not negotiated "
        "and server compression support was not tested."
    )
    evidence_type: str = "local_observation"
    disclaimer: str = (
        "Tier 1 deterministic HTTP/HTML observation only; NOT a substitute for "
        "real-user Core Web Vitals (CrUX field data) or Lighthouse lab audits."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": redact_url(self.url),
            "http_status": self.http_status,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "decoded_html_bytes": self.decoded_html_bytes,
            "compression_negotiated": self.compression_negotiated,
            "requested_encoding": self.requested_encoding,
            "transfer_size_note": self.transfer_size_note,
            "redirect_count": self.redirect_count,
            "content_encoding": self.content_encoding,
            "cache_control": self.cache_control,
            "image_count": self.image_count,
            "images_missing_dimensions": self.images_missing_dimensions,
            "render_blocking_scripts": self.render_blocking_scripts,
            "render_blocking_stylesheets": self.render_blocking_stylesheets,
            "evidence_type": self.evidence_type,
            "disclaimer": self.disclaimer,
        }


@dataclass(frozen=True)
class PerformanceEvidenceBundle:
    """Combined performance evidence keeping field, lab, and local observations strictly separate."""

    field_cwv: tuple[CoreWebVitalsMeasurement, ...]
    lab_cwv: tuple[CoreWebVitalsMeasurement, ...]
    local_observations: tuple[LocalPerformanceObservation, ...]
    provider_envelopes: tuple[ProviderResultEnvelope, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "field_cwv": [m.to_dict() for m in self.field_cwv],
            "lab_cwv": [m.to_dict() for m in self.lab_cwv],
            "local_observations": [o.to_dict() for o in self.local_observations],
            "provider_envelopes": [e.to_dict() for e in self.provider_envelopes],
            "field_cwv_available": len(self.field_cwv) > 0,
            "lab_cwv_available": len(self.lab_cwv) > 0,
        }


def collect_local_performance_observations(
    crawl: CrawlResult,
    *,
    field_measurements: list[CoreWebVitalsMeasurement] | None = None,
    lab_measurements: list[CoreWebVitalsMeasurement] | None = None,
) -> PerformanceEvidenceBundle:
    """Collect deterministic Tier 1 local observations while reporting missing CWV providers honestly."""
    observations: list[LocalPerformanceObservation] = []
    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status is None:
            continue
        ext = page.extracted
        img_count = len(ext.images) if ext else 0
        missing_dims = (
            sum(1 for img in ext.images if not img.width or not img.height) if ext else 0
        )
        rb_scripts = len(ext.render_blocking_scripts) if ext else 0
        rb_styles = len(ext.render_blocking_stylesheets) if ext else 0

        observations.append(
            LocalPerformanceObservation(
                url=url,
                http_status=page.http_status,
                elapsed_ms=page.elapsed_ms,
                decoded_html_bytes=page.response_bytes,
                redirect_count=len(page.redirect_chain),
                content_encoding=page.content_encoding,
                compression_negotiated=bool(
                    page.content_encoding and page.content_encoding.strip().lower() not in {"identity", ""}
                ),
                cache_control=page.cache_control,
                image_count=img_count,
                images_missing_dimensions=missing_dims,
                render_blocking_scripts=rb_scripts,
                render_blocking_stylesheets=rb_styles,
            )
        )

    field_tuple = tuple(m for m in (field_measurements or []) if m.measurement_type == "field")
    lab_tuple = tuple(m for m in (lab_measurements or []) if m.measurement_type == "lab")

    envelopes: list[ProviderResultEnvelope] = []
    if not field_tuple:
        envelopes.append(
            missing_provider_envelope(
                "crux_psi_field",
                reason="No CrUX/PSI field provider configured; field Core Web Vitals are unavailable.",
            )
        )
    if not lab_tuple:
        envelopes.append(
            missing_provider_envelope(
                "psi_lighthouse_lab",
                reason="No PSI/Lighthouse lab provider configured; lab Core Web Vitals are unavailable.",
            )
        )

    return PerformanceEvidenceBundle(
        field_cwv=field_tuple,
        lab_cwv=lab_tuple,
        local_observations=tuple(observations),
        provider_envelopes=tuple(envelopes),
    )
