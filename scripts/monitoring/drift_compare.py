"""Deterministic drift comparison and alert qualification (stdlib only).

Safety & epistemic invariants:
- Rejects tampered/malformed snapshots.
- Rejects comparing incompatible source providers or mismatched date-range lengths.
- Classifies alerts as ``CRITICAL``, ``WARNING``, or ``INFO`` without claiming
  causation from temporal correlation.
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Any

from scripts.monitoring.drift_snapshot import verify_snapshot_integrity

_SEVERITY_ORDER = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1, "Informational": 0}


@dataclass(frozen=True)
class DriftAlert:
    level: str  # "CRITICAL" | "WARNING" | "INFO"
    category: str
    target: str
    summary: str
    magnitude: str
    confidence: str
    evidence_quality: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "category": self.category,
            "target": self.target,
            "summary": self.summary,
            "magnitude": self.magnitude,
            "confidence": self.confidence,
            "evidence_quality": self.evidence_quality,
        }


@dataclass(frozen=True)
class DriftComparisonResult:
    status: str  # "compared" | "baseline_missing" | "incompatible_comparison_rejected" | "invalid_snapshot"
    baseline_id: str | None
    current_id: str | None
    alerts: tuple[DriftAlert, ...] = ()
    summary_counts: dict[str, int] | None = None
    reason: str = ""
    non_causation_note: str = (
        "Drift alerts report observed temporal differences between snapshots only; "
        "temporal correlation does not establish causation."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "baseline_id": self.baseline_id,
            "current_id": self.current_id,
            "summary_counts": dict(self.summary_counts or {}),
            "alerts": [a.to_dict() for a in self.alerts],
            "reason": self.reason,
            "non_causation_note": self.non_causation_note,
        }


def _range_days(dr: Any) -> int | None:
    if not isinstance(dr, (list, tuple)) or len(dr) != 2:
        return None
    try:
        d1 = _dt.date.fromisoformat(str(dr[0]))
        d2 = _dt.date.fromisoformat(str(dr[1]))
        return (d2 - d1).days
    except ValueError:
        return None


def compare_snapshots(
    baseline: Any,
    current: Any,
    *,
    verify_integrity: bool = True,
) -> DriftComparisonResult:
    """Compare two ``MonitoringSnapshot`` instances or dicts and emit qualified drift alerts."""
    if hasattr(baseline, "to_dict") and callable(baseline.to_dict):
        baseline = baseline.to_dict()
    if hasattr(current, "to_dict") and callable(current.to_dict):
        current = current.to_dict()
    if baseline is None:
        return DriftComparisonResult(
            status="baseline_missing",
            baseline_id=None,
            current_id=current.get("snapshot_id") if isinstance(current, dict) else None,
            reason="Baseline snapshot is missing; store current snapshot as initial baseline.",
        )
    if not isinstance(baseline, dict) or not isinstance(current, dict):
        return DriftComparisonResult(
            status="invalid_snapshot",
            baseline_id=None,
            current_id=None,
            reason="Both baseline and current snapshots must be valid JSON objects.",
        )

    if verify_integrity:
        if not verify_snapshot_integrity(baseline) or not verify_snapshot_integrity(current):
            return DriftComparisonResult(
                status="invalid_snapshot",
                baseline_id=str(baseline.get("snapshot_id")),
                current_id=str(current.get("snapshot_id")),
                reason="Snapshot failed SHA-256 integrity verification (possible tampering).",
            )

    # Reject incompatible source providers or mismatched date-window lengths
    if baseline.get("source_provider") != current.get("source_provider"):
        return DriftComparisonResult(
            status="incompatible_comparison_rejected",
            baseline_id=str(baseline.get("snapshot_id")),
            current_id=str(current.get("snapshot_id")),
            reason=(
                f"Cannot compare incompatible source providers: "
                f"{baseline.get('source_provider')!r} vs {current.get('source_provider')!r}."
            ),
        )

    b_days = _range_days(baseline.get("source_date_range"))
    c_days = _range_days(current.get("source_date_range"))
    if b_days is not None and c_days is not None and abs(b_days - c_days) > 2:
        return DriftComparisonResult(
            status="incompatible_comparison_rejected",
            baseline_id=str(baseline.get("snapshot_id")),
            current_id=str(current.get("snapshot_id")),
            reason=f"Incompatible comparison date ranges ({b_days} days vs {c_days} days).",
        )

    alerts: list[DriftAlert] = []

    # 1. Findings diff (new, resolved, severity changes)
    def _fkey(f: dict[str, Any]) -> tuple[str, str, str]:
        return (str(f.get("category", "")), str(f.get("affected_url", "")), str(f.get("finding_title", "")))

    b_findings = {_fkey(f): f for f in (baseline.get("technical_findings") or []) if isinstance(f, dict)}
    c_findings = {_fkey(f): f for f in (current.get("technical_findings") or []) if isinstance(f, dict)}

    for key, f in sorted(c_findings.items()):
        if key not in b_findings:
            sev = str(f.get("severity", "Medium"))
            lvl = "CRITICAL" if sev in {"Critical", "High"} else "WARNING"
            alerts.append(
                DriftAlert(
                    level=lvl,
                    category="new_finding",
                    target=key[1],
                    summary=f"New {sev} finding: {key[2]}",
                    magnitude=sev,
                    confidence=str(f.get("confidence", "Confirmed")),
                    evidence_quality="direct_observation",
                )
            )
        else:
            old_sev = str(b_findings[key].get("severity", "Medium"))
            new_sev = str(f.get("severity", "Medium"))
            if _SEVERITY_ORDER.get(new_sev, 0) > _SEVERITY_ORDER.get(old_sev, 0):
                alerts.append(
                    DriftAlert(
                        level="WARNING",
                        category="severity_escalation",
                        target=key[1],
                        summary=f"Severity escalated {old_sev} -> {new_sev}: {key[2]}",
                        magnitude=f"{old_sev}->{new_sev}",
                        confidence="Confirmed",
                        evidence_quality="direct_observation",
                    )
                )

    for key in sorted(b_findings):
        if key not in c_findings:
            alerts.append(
                DriftAlert(
                    level="INFO",
                    category="resolved_finding",
                    target=key[1],
                    summary=f"Resolved finding: {key[2]}",
                    magnitude="resolved",
                    confidence="Confirmed",
                    evidence_quality="direct_observation",
                )
            )

    # 2. Page-level indexability, canonical, robots, and redirect drift
    b_pages = {str(p.get("url")): p for p in (baseline.get("pages") or []) if isinstance(p, dict) and p.get("url")}
    c_pages = {str(p.get("url")): p for p in (current.get("pages") or []) if isinstance(p, dict) and p.get("url")}

    for url in sorted(set(b_pages) & set(c_pages)):
        bp, cp = b_pages[url], c_pages[url]
        if bp.get("indexability") == "indexable" and cp.get("indexability") in {"noindex", "non_200"}:
            alerts.append(
                DriftAlert(
                    level="CRITICAL",
                    category="indexability_regression",
                    target=url,
                    summary=f"Page indexability regressed from 'indexable' to '{cp.get('indexability')}'.",
                    magnitude="indexable->non-indexable",
                    confidence="Confirmed",
                    evidence_quality="direct_observation",
                )
            )
        if bp.get("crawlability") == "crawlable" and cp.get("crawlability") == "blocked_by_robots":
            alerts.append(
                DriftAlert(
                    level="CRITICAL",
                    category="robots_regression",
                    target=url,
                    summary="Page became blocked_by_robots.",
                    magnitude="crawlable->blocked_by_robots",
                    confidence="Confirmed",
                    evidence_quality="direct_observation",
                )
            )
        if bp.get("canonical_url") != cp.get("canonical_url"):
            alerts.append(
                DriftAlert(
                    level="WARNING",
                    category="canonical_change",
                    target=url,
                    summary=f"Declared canonical changed: {bp.get('canonical_url')} -> {cp.get('canonical_url')}.",
                    magnitude="canonical_changed",
                    confidence="Confirmed",
                    evidence_quality="direct_observation",
                )
            )

    # 3. CWV regression check (matching metric + device + measurement_type)
    def _cwv_key(m: dict[str, Any]) -> tuple[str, str, str, str]:
        return (str(m.get("target")), str(m.get("metric")), str(m.get("device")), str(m.get("measurement_type")))

    b_cwv = {_cwv_key(m): m for m in (baseline.get("cwv_observations") or []) if isinstance(m, dict)}
    c_cwv = {_cwv_key(m): m for m in (current.get("cwv_observations") or []) if isinstance(m, dict)}
    rating_rank = {"good": 0, "needs_improvement": 1, "poor": 2}
    for k in sorted(set(b_cwv) & set(c_cwv)):
        br = str(b_cwv[k].get("rating", ""))
        cr = str(c_cwv[k].get("rating", ""))
        if rating_rank.get(cr, 0) > rating_rank.get(br, 0):
            alerts.append(
                DriftAlert(
                    level="CRITICAL" if cr == "poor" else "WARNING",
                    category="cwv_regression",
                    target=k[0],
                    summary=f"{k[1]} ({k[3]}/{k[2]}) regressed from '{br}' to '{cr}'.",
                    magnitude=f"{b_cwv[k].get('value')}->{c_cwv[k].get('value')} {c_cwv[k].get('unit')}",
                    confidence="High",
                    evidence_quality=k[3],
                )
            )

    # 4. Search performance aggregate clicks/CTR drift
    b_perf = baseline.get("search_performance")
    c_perf = current.get("search_performance")
    if isinstance(b_perf, dict) and isinstance(c_perf, dict):
        b_clicks = sum(float(r.get("clicks") or 0) for r in (b_perf.get("rows") or []))
        c_clicks = sum(float(r.get("clicks") or 0) for r in (c_perf.get("rows") or []))
        if b_clicks > 0:
            pct = round(((c_clicks - b_clicks) / b_clicks) * 100.0, 2)
            if pct <= -20.0:
                alerts.append(
                    DriftAlert(
                        level="CRITICAL" if pct <= -40.0 else "WARNING",
                        category="search_clicks_drop",
                        target=str(current.get("site_id")),
                        summary=f"Observed search clicks declined by {pct}% ({b_clicks:.0f} -> {c_clicks:.0f}).",
                        magnitude=f"{pct}%",
                        confidence="High",
                        evidence_quality="provider_telemetry",
                    )
                )

    counts = {
        "CRITICAL": sum(1 for a in alerts if a.level == "CRITICAL"),
        "WARNING": sum(1 for a in alerts if a.level == "WARNING"),
        "INFO": sum(1 for a in alerts if a.level == "INFO"),
    }
    return DriftComparisonResult(
        status="compared",
        baseline_id=str(baseline.get("snapshot_id")),
        current_id=str(current.get("snapshot_id")),
        alerts=tuple(alerts),
        summary_counts=counts,
        reason="ok",
    )
