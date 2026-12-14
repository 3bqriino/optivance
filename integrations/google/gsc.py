"""Optional Google Search Console (Search Analytics + URL Inspection) adapter (stdlib only).

Uses OAuth 2.0 read-only scope (``webmasters.readonly``). Never scrapes GSC UI.
Normalizes Search Analytics responses strictly into ``schemas/performance-snapshot.schema.json``.
"""

from __future__ import annotations

import datetime as _dt
from collections.abc import Callable
from typing import Any

from integrations.auth import load_env_credential, safe_auth_error_message
from integrations.base import (
    ProviderAdapter,
    ProviderConfig,
    ProviderHealth,
    ProviderResponse,
    QuotaTracker,
)
from scripts.core.contracts import SCHEMA_VERSION, validate_runtime_contract

TransportFunc = Callable[[str, str, dict[str, str], dict[str, Any] | None], tuple[int, dict[str, Any]]]


class GSCAdapter(ProviderAdapter):
    """Optional Google Search Console Search Analytics & URL Inspection adapter."""

    provider_id = "google_search_console"
    capabilities = ("search_analytics", "url_inspection")
    requires_auth = True
    read_only = True

    def __init__(
        self,
        config: ProviderConfig | None = None,
        *,
        token_env: str = "OPTIVANCE_GSC_ACCESS_TOKEN",
        expires_env: str = "OPTIVANCE_GSC_TOKEN_EXPIRES_AT",
        quota_tracker: QuotaTracker | None = None,
        transport: TransportFunc | None = None,
    ) -> None:
        super().__init__(config or ProviderConfig(provider_id=self.provider_id, enabled=False))
        self._token_env = token_env
        self._expires_env = expires_env
        self._quota = quota_tracker or QuotaTracker()
        self._transport = transport

    def health_check(self) -> ProviderHealth:
        cred, _ = load_env_credential(
            self.provider_id,
            env_var=self._token_env,
            auth_mode="oauth2_readonly",
            expires_at_env=self._expires_env,
        )
        if not self.config.enabled:
            return ProviderHealth(
                provider_id=self.provider_id,
                available=False,
                configured=cred.configured,
                status="unconfigured",
                message="Provider is registered but disabled (explicit activation required).",
            )
        if cred.expired:
            return ProviderHealth(
                provider_id=self.provider_id,
                available=False,
                configured=False,
                status="expired_credentials",
                message="OAuth 2.0 access token is expired; refresh via authorized OAuth flow.",
            )
        if not cred.configured:
            return ProviderHealth(
                provider_id=self.provider_id,
                available=False,
                configured=False,
                status="unconfigured",
                message=f"Missing OAuth 2.0 read-only token in env var '{self._token_env}'.",
            )
        return ProviderHealth(
            provider_id=self.provider_id,
            available=True,
            configured=True,
            status="healthy",
            message="Configured with read-only OAuth 2.0 credentials.",
        )

    def execute(self, operation: str, params: dict[str, Any] | None = None) -> ProviderResponse:
        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        health = self.health_check()
        if not health.available:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="auth_error" if health.status == "expired_credentials" else "unavailable",
                provenance="gsc_api",
                fetched_at=now_iso,
                error_code=health.status,
                error_message=health.message,
            )

        _, token = load_env_credential(
            self.provider_id,
            env_var=self._token_env,
            auth_mode="oauth2_readonly",
            expires_at_env=self._expires_env,
        )
        if self._transport is None:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="unavailable",
                provenance="gsc_api",
                fetched_at=now_iso,
                error_code="no_live_transport_configured",
                error_message="Live Google OAuth HTTP transport not attached in offline Tier 1 mode.",
            )

        req_params = dict(params or {})
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        if operation == "search_analytics":
            site_url = str(req_params.get("site_url") or self.config.property_id or "").strip()
            start_date = str(req_params.get("start_date", "")).strip()
            end_date = str(req_params.get("end_date", "")).strip()
            if not site_url or not start_date or not end_date:
                return ProviderResponse(
                    provider_id=self.provider_id,
                    status="error",
                    provenance="gsc_api",
                    fetched_at=now_iso,
                    error_code="invalid_params",
                    error_message="search_analytics requires 'site_url', 'start_date', and 'end_date'.",
                )
            endpoint = f"https://www.googleapis.com/webmasters/v3/sites/{site_url}/searchAnalytics/query"
            status_code, raw = self._transport("POST", endpoint, headers, req_params)
            self._quota.record_request(
                self.provider_id,
                rate_limited=(status_code == 429),
                error=None if status_code == 200 else f"http_{status_code}",
            )
            if status_code in (401, 403):
                return ProviderResponse(
                    provider_id=self.provider_id,
                    status="auth_error",
                    provenance="gsc_api",
                    fetched_at=now_iso,
                    error_code=f"http_{status_code}",
                    error_message=safe_auth_error_message("GSC authorization rejected or revoked."),
                )
            if status_code == 429:
                return ProviderResponse(
                    provider_id=self.provider_id,
                    status="rate_limited",
                    provenance="gsc_api",
                    fetched_at=now_iso,
                    retryable=True,
                    error_code="http_429",
                    error_message="GSC API quota/rate limit reached.",
                )
            if status_code != 200:
                return ProviderResponse(
                    provider_id=self.provider_id,
                    status="error",
                    provenance="gsc_api",
                    fetched_at=now_iso,
                    error_code=f"http_{status_code}",
                    error_message=f"GSC Search Analytics returned HTTP {status_code}.",
                )
            snapshot = self._normalize_search_analytics(site_url, start_date, end_date, raw, now_iso)
            return ProviderResponse(
                provider_id=self.provider_id,
                status="ok",
                provenance="gsc_api",
                fetched_at=now_iso,
                normalized_data=snapshot,
                limitations=("GSC Search Analytics typically carries 2-3 days freshness lag and row aggregation.",),
            )

        if operation == "url_inspection":
            inspect_url = str(req_params.get("inspection_url", "")).strip()
            site_url = str(req_params.get("site_url") or self.config.property_id or "").strip()
            if not inspect_url or not site_url:
                return ProviderResponse(
                    provider_id=self.provider_id,
                    status="error",
                    provenance="url_inspection_api",
                    fetched_at=now_iso,
                    error_code="invalid_params",
                    error_message="url_inspection requires 'inspection_url' and 'site_url'.",
                )
            endpoint = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
            status_code, raw = self._transport(
                "POST",
                endpoint,
                headers,
                {"inspectionUrl": inspect_url, "siteUrl": site_url},
            )
            self._quota.record_request(
                self.provider_id,
                rate_limited=(status_code == 429),
                error=None if status_code == 200 else f"http_{status_code}",
            )
            if status_code != 200:
                return ProviderResponse(
                    provider_id=self.provider_id,
                    status="auth_error" if status_code in (401, 403) else ("rate_limited" if status_code == 429 else "error"),
                    provenance="url_inspection_api",
                    fetched_at=now_iso,
                    retryable=(status_code == 429),
                    error_code=f"http_{status_code}",
                    error_message=f"GSC URL Inspection returned HTTP {status_code}.",
                )
            idx_res = (raw.get("inspectionResult") or {}).get("indexStatusResult") or {}
            normalized = {
                "inspection_url": inspect_url,
                "verdict": idx_res.get("verdict", "VERDICT_UNSPECIFIED"),
                "coverage_state": idx_res.get("coverageState", "unknown"),
                "indexing_state": idx_res.get("indexingState", "unknown"),
                "last_crawl_time": idx_res.get("lastCrawlTime"),
                "google_canonical": idx_res.get("googleCanonical"),
                "user_canonical": idx_res.get("userCanonical"),
                "inspected_at": now_iso,
                "disclaimer": "URL Inspection reflects indexed-state telemetry only and does not guarantee future indexing.",
            }
            return ProviderResponse(
                provider_id=self.provider_id,
                status="ok",
                provenance="url_inspection_api",
                fetched_at=now_iso,
                normalized_data=normalized,
                limitations=(
                    "URL Inspection reflects indexed-state telemetry only and does not guarantee future indexing.",
                ),
            )

        return ProviderResponse(
            provider_id=self.provider_id,
            status="error",
            provenance="gsc_api",
            fetched_at=now_iso,
            error_code="unsupported_operation",
            error_message=f"Unsupported GSC operation: {operation!r}.",
        )

    @staticmethod
    def _normalize_search_analytics(
        site_url: str,
        start_date: str,
        end_date: str,
        raw: dict[str, Any],
        fetched_at: str,
    ) -> dict[str, Any]:
        rows: list[dict[str, Any]] = []
        for item in raw.get("rows") or []:
            keys = item.get("keys") or []
            row_obj: dict[str, Any] = {
                "landing_page": keys[0] if len(keys) > 0 else None,
                "query": keys[1] if len(keys) > 1 else None,
                "country": keys[2] if len(keys) > 2 else None,
                "device": keys[3].lower() if len(keys) > 3 and isinstance(keys[3], str) else None,
                "clicks": item.get("clicks"),
                "impressions": item.get("impressions"),
                "ctr": item.get("ctr"),
                "average_position": item.get("position"),
            }
            rows.append(row_obj)

        snapshot = {
            "schema_version": SCHEMA_VERSION,
            "source": "gsc_api",
            "property_id": site_url,
            "date_range": {"start_date": start_date, "end_date": end_date},
            "data_freshness": {
                "fetched_at": fetched_at,
                "estimated_lag_days": 2,
                "truncated": len(rows) >= 25000,
                "notes": "Normalized from Google Search Console Search Analytics API.",
            },
            "rows": rows,
        }
        validate_runtime_contract("performance_snapshot", snapshot, raise_on_error=True)
        return snapshot
