"""Optional Bing Webmaster Tools and approval-gated IndexNow adapters (stdlib only).

Security invariants:
- IndexNow is a write-capable URL submission protocol; execution REQUIRES
  ``execution_mode == ExecutionMode.CONTROLLED_EXECUTION`` AND explicit
  ``approved_by`` attribution (blocks unauthorized submissions fail-closed).
- IndexNow submission is NEVER described as guaranteed indexing.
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
from scripts.core.audit_gate import ExecutionMode, parse_execution_mode
from scripts.core.contracts import SCHEMA_VERSION, validate_runtime_contract
from scripts.core.errors import AuditGateError, URLValidationError
from scripts.core.url_safety import validate_url_syntax

TransportFunc = Callable[[str, str, dict[str, str], dict[str, Any] | None], tuple[int, dict[str, Any]]]


class BingWebmasterAdapter(ProviderAdapter):
    """Optional Bing Webmaster Tools read-only adapter."""

    provider_id = "bing_webmaster"
    capabilities = ("search_performance", "crawl_stats", "sitemap_info")
    requires_auth = True
    read_only = True

    def __init__(
        self,
        config: ProviderConfig | None = None,
        *,
        api_key_env: str = "OPTIVANCE_BING_API_KEY",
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
            return ProviderHealth(self.provider_id, False, cred.configured, "unconfigured", "Bing Webmaster disabled.")
        if not cred.configured:
            return ProviderHealth(self.provider_id, False, False, "unconfigured", f"Missing env var '{self._api_key_env}'.")
        return ProviderHealth(self.provider_id, True, True, "healthy", "Bing Webmaster API key configured.")

    def execute(self, operation: str, params: dict[str, Any] | None = None) -> ProviderResponse:
        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        health = self.health_check()
        if not health.available:
            return ProviderResponse(self.provider_id, "unavailable", "bing_api", now_iso, error_code=health.status, error_message=health.message)
        if self._transport is None:
            return ProviderResponse(self.provider_id, "unavailable", "bing_api", now_iso, error_code="no_live_transport_configured")

        req_params = dict(params or {})
        site_url = str(req_params.get("site_url") or self.config.property_id or "").strip()
        start_date = str(req_params.get("start_date", "2026-11-01"))
        end_date = str(req_params.get("end_date", "2026-11-30"))
        endpoint = "https://ssl.bing.com/webmaster/api.svc/json/GetQueryStats"
        status_code, raw = self._transport("GET", endpoint, {}, {"siteUrl": site_url})
        self._quota.record_request(self.provider_id, error=None if status_code == 200 else f"http_{status_code}")
        if status_code != 200:
            return ProviderResponse(self.provider_id, "error", "bing_api", now_iso, error_code=f"http_{status_code}")

        rows = [
            {
                "landing_page": item.get("Url"),
                "query": item.get("Query"),
                "country": None,
                "device": None,
                "clicks": item.get("Clicks"),
                "impressions": item.get("Impressions"),
                "ctr": None,
                "average_position": item.get("AvgClickPosition"),
            }
            for item in (raw.get("d") or [])
        ]
        snapshot = {
            "schema_version": SCHEMA_VERSION,
            "source": "bing_webmaster_api",
            "property_id": site_url,
            "date_range": {"start_date": start_date, "end_date": end_date},
            "data_freshness": {"fetched_at": now_iso, "estimated_lag_days": 1, "truncated": False},
            "rows": rows,
        }
        validate_runtime_contract("performance_snapshot", snapshot, raise_on_error=True)
        return ProviderResponse(self.provider_id, "ok", "bing_api", now_iso, normalized_data=snapshot)


class IndexNowAdapter(ProviderAdapter):
    """Optional approval-gated IndexNow batch URL notification adapter."""

    provider_id = "indexnow"
    capabilities = ("url_submission",)
    requires_auth = True
    read_only = False  # Write-capable: gated by Controlled Execution + approved_by

    def __init__(
        self,
        config: ProviderConfig | None = None,
        *,
        key_env: str = "OPTIVANCE_INDEXNOW_KEY",
        quota_tracker: QuotaTracker | None = None,
        transport: TransportFunc | None = None,
    ) -> None:
        super().__init__(config or ProviderConfig(provider_id=self.provider_id, enabled=False))
        self._key_env = key_env
        self._quota = quota_tracker or QuotaTracker()
        self._transport = transport
        self.submission_history: list[dict[str, Any]] = []

    def health_check(self) -> ProviderHealth:
        cred, _ = load_env_credential(self.provider_id, env_var=self._key_env, auth_mode="api_key")
        if not self.config.enabled:
            return ProviderHealth(self.provider_id, False, cred.configured, "unconfigured", "IndexNow disabled.")
        if not cred.configured:
            return ProviderHealth(self.provider_id, False, False, "unconfigured", f"Missing env var '{self._key_env}'.")
        return ProviderHealth(self.provider_id, True, True, "healthy", "IndexNow key configured (requires Controlled Execution approval).")

    def execute(self, operation: str, params: dict[str, Any] | None = None) -> ProviderResponse:
        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        req_params = dict(params or {})

        # Enforce 4-mode execution safety state machine BEFORE any submission
        raw_mode = req_params.get("execution_mode", ExecutionMode.DISCOVERY)
        approved_by = req_params.get("approved_by")
        try:
            mode = parse_execution_mode(raw_mode)
        except AuditGateError as exc:
            return ProviderResponse(self.provider_id, "auth_error", "indexnow", now_iso, error_code="invalid_execution_mode", error_message=exc.message)

        if mode != ExecutionMode.CONTROLLED_EXECUTION or not isinstance(approved_by, str) or not approved_by.strip():
            return ProviderResponse(
                provider_id=self.provider_id,
                status="auth_error",
                provenance="indexnow",
                fetched_at=now_iso,
                error_code="approval_required",
                error_message="IndexNow URL submission requires execution_mode='Controlled Execution' and non-empty 'approved_by'.",
            )

        health = self.health_check()
        if not health.available:
            return ProviderResponse(self.provider_id, "unavailable", "indexnow", now_iso, error_code=health.status, error_message=health.message)
        if self._transport is None:
            return ProviderResponse(self.provider_id, "unavailable", "indexnow", now_iso, error_code="no_live_transport_configured")

        urls = [str(u).strip() for u in (req_params.get("urls") or []) if str(u).strip()]
        if not urls or len(urls) > 10_000:
            return ProviderResponse(self.provider_id, "error", "indexnow", now_iso, error_code="invalid_batch", error_message="Batch must contain 1..10,000 URLs.")

        # Validate every submitted URL via Phase 3 syntax check
        for u in urls:
            try:
                validate_url_syntax(u)
            except URLValidationError as exc:
                return ProviderResponse(self.provider_id, "error", "indexnow", now_iso, error_code=f"invalid_url:{exc.reason}")

        _, key = load_env_credential(self.provider_id, env_var=self._key_env, auth_mode="api_key")
        host = validate_url_syntax(urls[0]).hostname
        endpoint = "https://api.indexnow.org/indexnow"
        status_code, _ = self._transport(
            "POST",
            endpoint,
            {"Content-Type": "application/json"},
            {"host": host, "key": key, "urlList": urls},
        )
        self._quota.record_request(self.provider_id, error=None if status_code in (200, 202) else f"http_{status_code}")

        record = {
            "submitted_at": now_iso,
            "approved_by": approved_by,
            "host": host,
            "url_count": len(urls),
            "http_status": status_code,
            "accepted": status_code in (200, 202),
            "disclaimer": "IndexNow notification does NOT guarantee search-engine crawling or indexing.",
        }
        self.submission_history.append(record)
        return ProviderResponse(
            provider_id=self.provider_id,
            status="ok" if status_code in (200, 202) else "error",
            provenance="indexnow",
            fetched_at=now_iso,
            normalized_data=record,
            limitations=(
                "IndexNow notification does NOT guarantee search-engine crawling or indexing.",
            ),
        )
