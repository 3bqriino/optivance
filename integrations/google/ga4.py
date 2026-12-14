"""Optional Google Analytics 4 (GA4) Reporting API adapter (stdlib only).

Never assumes arbitrary GA4 events are conversions; requires explicit
``conversion_events`` configuration in ``ProviderConfig.extra``.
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

TransportFunc = Callable[[str, str, dict[str, str], dict[str, Any] | None], tuple[int, dict[str, Any]]]


class GA4Adapter(ProviderAdapter):
    """Optional Google Analytics 4 read-only reporting adapter."""

    provider_id = "google_analytics_4"
    capabilities = ("analytics_reporting", "landing_page_metrics")
    requires_auth = True
    read_only = True

    def __init__(
        self,
        config: ProviderConfig | None = None,
        *,
        token_env: str = "OPTIVANCE_GA4_ACCESS_TOKEN",
        expires_env: str = "OPTIVANCE_GA4_TOKEN_EXPIRES_AT",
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
            return ProviderHealth(self.provider_id, False, cred.configured, "unconfigured", "GA4 adapter disabled.")
        if cred.expired:
            return ProviderHealth(self.provider_id, False, False, "expired_credentials", "GA4 OAuth token expired.")
        if not cred.configured:
            return ProviderHealth(self.provider_id, False, False, "unconfigured", f"Missing env var '{self._token_env}'.")
        return ProviderHealth(self.provider_id, True, True, "healthy", "GA4 read-only OAuth credentials configured.")

    def execute(self, operation: str, params: dict[str, Any] | None = None) -> ProviderResponse:
        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        health = self.health_check()
        if not health.available:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="auth_error" if health.status == "expired_credentials" else "unavailable",
                provenance="ga4_api",
                fetched_at=now_iso,
                error_code=health.status,
                error_message=health.message,
            )
        if self._transport is None:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="unavailable",
                provenance="ga4_api",
                fetched_at=now_iso,
                error_code="no_live_transport_configured",
                error_message="Live GA4 HTTP transport not attached in offline Tier 1 mode.",
            )

        _, token = load_env_credential(
            self.provider_id, env_var=self._token_env, auth_mode="oauth2_readonly", expires_at_env=self._expires_env
        )
        req_params = dict(params or {})
        prop_id = str(req_params.get("property_id") or self.config.property_id or "").strip()
        if not prop_id:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="error",
                provenance="ga4_api",
                fetched_at=now_iso,
                error_code="invalid_params",
                error_message="GA4 requires 'property_id'.",
            )

        endpoint = f"https://analyticsdata.googleapis.com/v1beta/properties/{prop_id}:runReport"
        status_code, raw = self._transport(
            "POST",
            endpoint,
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            req_params,
        )
        self._quota.record_request(
            self.provider_id, rate_limited=(status_code == 429), error=None if status_code == 200 else f"http_{status_code}"
        )
        if status_code != 200:
            return ProviderResponse(
                provider_id=self.provider_id,
                status="auth_error" if status_code in (401, 403) else ("rate_limited" if status_code == 429 else "error"),
                provenance="ga4_api",
                fetched_at=now_iso,
                retryable=(status_code == 429),
                error_code=f"http_{status_code}",
                error_message=f"GA4 Data API returned HTTP {status_code}.",
            )

        configured_conversions = set(self.config.extra.get("conversion_events") or ())
        normalized_rows: list[dict[str, Any]] = []
        for row in raw.get("rows") or []:
            event_name = row.get("event_name")
            is_key_event = bool(event_name and event_name in configured_conversions)
            normalized_rows.append(
                {
                    "landing_page": row.get("landing_page"),
                    "sessions": row.get("sessions"),
                    "users": row.get("users"),
                    "event_name": event_name,
                    "event_count": row.get("event_count"),
                    "is_configured_conversion": is_key_event,
                }
            )

        return ProviderResponse(
            provider_id=self.provider_id,
            status="ok",
            provenance="ga4_api",
            fetched_at=now_iso,
            normalized_data={
                "property_id": prop_id,
                "configured_conversion_events": sorted(configured_conversions),
                "rows": normalized_rows,
            },
            limitations=(
                "Only events explicitly listed in 'conversion_events' are treated as conversions."
                if configured_conversions
                else "No conversion_events configured; events are reported without conversion classification.",
            ),
        )
