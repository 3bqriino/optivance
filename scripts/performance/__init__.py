"""Optivance performance evidence and provider-neutral measurement foundation."""

from scripts.performance.cwv_evidence import (
    CWV_THRESHOLDS,
    CoreWebVitalsMeasurement,
    LocalPerformanceObservation,
    PerformanceEvidenceBundle,
    ProviderResultEnvelope,
    collect_local_performance_observations,
    missing_provider_envelope,
    normalize_cwv_record,
    rate_cwv_metric,
)

__all__ = [
    "CWV_THRESHOLDS",
    "CoreWebVitalsMeasurement",
    "LocalPerformanceObservation",
    "ProviderResultEnvelope",
    "PerformanceEvidenceBundle",
    "rate_cwv_metric",
    "normalize_cwv_record",
    "missing_provider_envelope",
    "collect_local_performance_observations",
]
