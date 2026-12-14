"""Optional Google PageSpeed Insights (Lab) & Chrome UX Report (Field) adapter (stdlib only).

Strictly separates ``lab`` (Lighthouse) and ``field`` (CrUX) evidence using
Phase 4 ``normalize_cwv_record()``.
"""

from __future__ import annotations

import datetime as _dt
from collections.abc import Callable
from typing import Any

from integrations.auth import load_env_credential
from integrations.base import (
    ProviderAdapter,
    ProviderConfig,
    ProviderHealth,
    ProviderResponse,
    QuotaTracker,
)
from scripts.performance.cwv_evidence import normalize_cwv_record

TransportFunc = Callable[[str, str, dict[str, str], dict[str, Any] | None], tuple[int, dict[str, Any]]]


class PSICrUXAdapter(ProviderAdapter):
    """Optional PageSpeed Insights (lab) and Chrome UX Report (field) adapter."""

    provider_id = "google_psi_crux"
    capabilities = ("psi_lab", "crux_field")
    requires_auth = False
    read_only = True

    def __init__(
        self,
        config: ProviderConfig | None = None,
        *,
        api_key_env: str = "OPTIVANCE_PSI_API_KEY",
        quota_tracker: QuotaTracker | None = None,
        transport: TransportFunc | None = None,
    ) -> None:
        super().__init__(config or ProviderConfig(provider_id=self.provider_id, enabled=False))
        self._api_key_env = api_key_env
        self._quota = quota_tracker or QuotaTracker()
        self._transport = transport

    def health_check(self) -> ProviderHealth:
        cred, _ = load_env_credential(self.provider_id, env_var=self._api_key_env, auth_mode="api_key")
        if not self.config.enabled:
            return ProviderHealth(
                provider_id=self.provider_id,
                available=False,
                configured=cred.configured,
                status="unconfigured",
                message="PSI/CrUX adapter is registered but disabled.",
            )
        return ProviderHealth(
            provider_id=self.provider_id,
            available=True,
            configured=cred.configured,
            status="healthy",
            message="PSI/CrUX adapter enabled (API key configured)." if cred.configured else "PSI/CrUX adapter enabled (public quota mode).",
        )

    def execute(self, operation: str, params: dict[str, Any] | None = None) -> ProviderResponse:
        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        health = self.health_check()
        if not health.available:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="unavailable",
                provenance="psi_crux_api",
                fetched_at=now_iso,
                error_code=health.status,
                error_message=health.message,
            )
        if self._transport is None:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="unavailable",
                provenance="psi_crux_api",
                fetched_at=now_iso,
                error_code="no_live_transport_configured",
                error_message="Live HTTP transport not attached in offline Tier 1 mode.",
            )

        req_params = dict(params or {})
        target = str(req_params.get("url", "")).strip()
        device = str(req_params.get("strategy", "mobile")).strip().lower()
        if not target:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="error",
                provenance="psi_crux_api",
                fetched_at=now_iso,
                error_code="invalid_params",
                error_message="Requires 'url' parameter.",
            )

        endpoint = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
        status_code, raw = self._transport("GET", endpoint, {}, {"url": target, "strategy": device})
        self._quota.record_request(
            self.provider_id,
            rate_limited=(status_code == 429),
            error=None if status_code == 200 else f"http_{status_code}",
        )
        if status_code != 200:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="rate_limited" if status_code == 429 else "error",
                provenance="psi_crux_api",
                fetched_at=now_iso,
                retryable=(status_code == 429),
                error_code=f"http_{status_code}",
                error_message=f"PSI API returned HTTP {status_code}.",
            )

        field_metrics: list[dict[str, Any]] = []
        lab_metrics: list[dict[str, Any]] = []

        # 1. Field data (CrUX) — strictly separated
        crux = (raw.get("loadingExperience") or {}).get("metrics") or {}
        for api_key, metric_name, unit, scale in (
            ("LARGEST_CONTENTFUL_PAINT_MS", "LCP", "ms", 1.0),
            ("INTERACTION_TO_NEXT_PAINT", "INP", "ms", 1.0),
            ("CUMULATIVE_LAYOUT_SHIFT_SCORE", "CLS", "score", 0.01),
        ):
            if api_key in crux and isinstance(crux[api_key].get("percentile"), (int, float)):
                m = normalize_cwv_record(
                    {
                        "metric": metric_name,
                        "value": crux[api_key]["percentile"] * scale,
                        "unit": unit,
                        "measurement_type": "field",
                        "measurement_source": "crux_api",
                        "device": device if device in {"mobile", "desktop"} else "mobile",
                        "scope": "url",
                        "target": target,
                        "provider_identity": self.provider_id,
                        "evidence_provenance": "psi_crux_field_28d",
                    }
                )
                field_metrics.append(m.to_dict())

        # 2. Lab data (Lighthouse) — strictly separated
        audits = (raw.get("lighthouseResult") or {}).get("audits") or {}
        for audit_key, metric_name, unit in (
            ("largest-contentful-paint", "LCP", "ms"),
            ("cumulative-layout-shift", "CLS", "score"),
        ):
            if audit_key in audits and isinstance(audits[audit_key].get("numericValue"), (int, float)):
                m = normalize_cwv_record(
                    {
                        "metric": metric_name,
                        "value": audits[audit_key]["numericValue"],
                        "unit": unit,
                        "measurement_type": "lab",
                        "measurement_source": "psi_lighthouse",
                        "device": device if device in {"mobile", "desktop"} else "mobile",
                        "scope": "url",
                        "target": target,
                        "provider_identity": self.provider_id,
                        "evidence_provenance": "psi_lighthouse_lab",
                    }
                )
                lab_metrics.append(m.to_dict())

        return ProviderResponse(
            provider_id=self.provider_id,
            status="ok",
            provenance="psi_crux_api",
            fetched_at=now_iso,
            normalized_data={
                "target": target,
                "device": device,
                "field_cwv": field_metrics,
                "lab_cwv": lab_metrics,
                "field_data_available": len(field_metrics) > 0,
                "lab_data_available": len(lab_metrics) > 0,
                "report_timestamp": now_iso,
            },
        )
