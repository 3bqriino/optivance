"""Module 7.1 — Provider-Neutral Integration Foundation (stdlib only).

Implements:
- ``ProviderAdapter`` abstract base class with normalized ``ProviderResponse``.
- ``FallbackLadder`` explicit 5-tier fallback (live provider -> user export ->
  fresh cache -> deterministic local analysis -> explicit unavailable).
- ``QuotaTracker`` (in-memory + optional JSON persistence; never invents quota limits).
- ``ProviderRegistry`` (explicit registration and activation; never auto-activates).
"""

from __future__ import annotations

import datetime as _dt
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scripts.core.redaction import redact_data
from scripts.core.serialization import dumps_deterministic, loads_strict


@dataclass(frozen=True)
class ProviderConfig:
    provider_id: str
    enabled: bool = False  # Explicit activation required; never enabled merely by import
    property_id: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderHealth:
    provider_id: str
    available: bool
    configured: bool
    status: str  # "healthy" | "unconfigured" | "expired_credentials" | "rate_limited" | "error"
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "available": self.available,
            "configured": self.configured,
            "status": self.status,
            "message": self.message,
        }


@dataclass(frozen=True)
class ProviderResponse:
    """Normalized provider response envelope preventing raw provider payload leakage."""

    provider_id: str
    status: str  # "ok" | "unavailable" | "rate_limited" | "auth_error" | "error"
    provenance: str
    fetched_at: str
    normalized_data: Any = None
    retryable: bool = False
    retry_after_seconds: float | None = None
    error_code: str | None = None
    error_message: str = ""
    limitations: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return redact_data(
            {
                "provider_id": self.provider_id,
                "status": self.status,
                "provenance": self.provenance,
                "fetched_at": self.fetched_at,
                "normalized_data": self.normalized_data,
                "retryable": self.retryable,
                "retry_after_seconds": self.retry_after_seconds,
                "error_code": self.error_code,
                "error_message": self.error_message,
                "limitations": list(self.limitations),
            }
        )


class ProviderAdapter(ABC):
    """Provider-neutral interface for optional Optivance integrations."""

    provider_id: str = "base"
    capabilities: tuple[str, ...] = ()
    requires_auth: bool = True
    read_only: bool = True

    def __init__(self, config: ProviderConfig | None = None) -> None:
        self.config = config or ProviderConfig(provider_id=self.provider_id, enabled=False)

    @abstractmethod
    def health_check(self) -> ProviderHealth:
        """Return availability and configuration state without making unauthorized calls."""

    @abstractmethod
    def execute(self, operation: str, params: dict[str, Any] | None = None) -> ProviderResponse:
        """Execute a named normalized operation and return a ``ProviderResponse``."""


class QuotaTracker:
    """Thread-safe provider quota tracker (never invents unknown daily limits)."""

    def __init__(self, *, persistence_path: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._path = Path(persistence_path) if persistence_path else None
        self._state: dict[str, dict[str, Any]] = {}
        if self._path and self._path.is_file():
            raw = loads_strict(self._path.read_bytes())
            if isinstance(raw, dict):
                self._state = raw

    def record_request(
        self,
        provider_id: str,
        *,
        cost: int = 1,
        daily_limit: int | None = None,
        remaining: int | None = None,
        reset_at: str | None = None,
        rate_limited: bool = False,
        retry_after_seconds: float | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        with self._lock:
            entry = self._state.setdefault(
                provider_id,
                {
                    "requests": 0,
                    "quota_consumed": 0,
                    "daily_limit": None,
                    "remaining_quota": None,
                    "reset_at": None,
                    "rate_limit_hits": 0,
                    "last_retry_after_seconds": None,
                    "errors": 0,
                    "last_request_at": None,
                },
            )
            entry["requests"] += 1
            entry["quota_consumed"] += max(0, cost)
            if daily_limit is not None:
                entry["daily_limit"] = daily_limit
            if remaining is not None:
                entry["remaining_quota"] = remaining
            if reset_at is not None:
                entry["reset_at"] = reset_at
            if rate_limited:
                entry["rate_limit_hits"] += 1
            if retry_after_seconds is not None:
                entry["last_retry_after_seconds"] = retry_after_seconds
            if error:
                entry["errors"] += 1
            entry["last_request_at"] = now_iso
            snap = dict(entry)
            if self._path is not None:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                self._path.write_text(dumps_deterministic(self._state, indent=2) + "\n", encoding="utf-8")
            return snap

    def get_status(self, provider_id: str) -> dict[str, Any]:
        with self._lock:
            return dict(self._state.get(provider_id, {"requests": 0, "quota_consumed": 0, "daily_limit": None}))


@dataclass(frozen=True)
class FallbackResult:
    source_tier: str  # "live_provider" | "user_export" | "fresh_cache" | "local_analysis" | "unavailable"
    available: bool
    data: Any
    provenance: str
    attempted_tiers: tuple[str, ...]
    limitations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return redact_data(
            {
                "source_tier": self.source_tier,
                "available": self.available,
                "data": self.data,
                "provenance": self.provenance,
                "attempted_tiers": list(self.attempted_tiers),
                "limitations": list(self.limitations),
            }
        )


class FallbackLadder:
    """Explicit 5-step fallback ladder never fabricating unavailable provider data."""

    def resolve(
        self,
        *,
        live_provider_fn: Callable[[], Any | None] | None = None,
        user_export_fn: Callable[[], Any | None] | None = None,
        fresh_cache_fn: Callable[[], Any | None] | None = None,
        local_analysis_fn: Callable[[], Any | None] | None = None,
        unavailable_reason: str = "No live provider, user export, cache, or local substitute available.",
    ) -> FallbackResult:
        attempted: list[str] = []
        steps: tuple[tuple[str, Callable[[], Any | None] | None, str, tuple[str, ...]], ...] = (
            ("live_provider", live_provider_fn, "authorized_live_provider", ()),
            (
                "user_export",
                user_export_fn,
                "user_supplied_export",
                ("Derived from user-supplied export rather than live API query.",),
            ),
            (
                "fresh_cache",
                fresh_cache_fn,
                "cached_evidence",
                ("Served from cached evidence; verify freshness timestamp.",),
            ),
            (
                "local_analysis",
                local_analysis_fn,
                "tier1_local_deterministic",
                ("Tier 1 local deterministic observation; not a substitute for first-party provider telemetry.",),
            ),
        )

        for tier_name, fn, prov, limits in steps:
            if fn is None:
                continue
            attempted.append(tier_name)
            val = fn()
            if val is not None:
                return FallbackResult(
                    source_tier=tier_name,
                    available=True,
                    data=val,
                    provenance=prov,
                    attempted_tiers=tuple(attempted),
                    limitations=limits,
                )

        attempted.append("unavailable")
        return FallbackResult(
            source_tier="unavailable",
            available=False,
            data=None,
            provenance="missing_optional_provider",
            attempted_tiers=tuple(attempted),
            limitations=(unavailable_reason,),
        )


class ProviderRegistry:
    """Explicit opt-in registry for optional Optivance provider adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, ProviderAdapter] = {}

    def register(self, adapter: ProviderAdapter) -> None:
        self._adapters[adapter.provider_id] = adapter

    def get(self, provider_id: str) -> ProviderAdapter | None:
        return self._adapters.get(provider_id)

    def list_providers(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for pid in sorted(self._adapters):
            ad = self._adapters[pid]
            health = ad.health_check()
            result.append(
                {
                    "provider_id": pid,
                    "enabled": ad.config.enabled,
                    "capabilities": list(ad.capabilities),
                    "requires_auth": ad.requires_auth,
                    "read_only": ad.read_only,
                    "health": health.to_dict(),
                }
            )
        return result

    def find_by_capability(self, capability: str) -> list[ProviderAdapter]:
        return [
            ad
            for ad in self._adapters.values()
            if ad.config.enabled and capability in ad.capabilities
        ]
