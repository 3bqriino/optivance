"""Minimal, bounded, credential-safe response cache for Tier 1 (stdlib only).

Design properties:
- Cache keys are SHA-256 hashes of normalized ``(origin, method, normalized_url)``
  so cross-origin cache confusion is impossible and credentials are never part of
  the key.
- Authenticated requests (containing ``Authorization``, ``Cookie``, ``X-Api-Key``,
  ``X-Auth-Token``, or ``Proxy-Authorization``) and responses with ``Set-Cookie``
  or ``Cache-Control: no-store`` / ``private`` are NEVER cached.
- Bounded by both ``max_entries`` and ``max_total_bytes`` with deterministic LRU
  eviction.
- Supports optional JSON-backed disk inspection/loading with fail-safe handling
  of malformed cache entries (corrupted entries are evicted as cache misses).
- Documented limitation: This is a minimal deterministic cache, not a full
  RFC 9111 browser cache (does not implement ``Vary`` negotiation, ETag
  revalidation, or range requests).
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl

from scripts.core.http_client import HTTPResponse, RedirectHop
from scripts.core.redaction import SENSITIVE_QUERY_PARAMS
from scripts.core.url_safety import validate_url_syntax

DEFAULT_TTL_SECONDS = 300.0
DEFAULT_MAX_ENTRIES = 256
DEFAULT_MAX_TOTAL_BYTES = 20 * 1024 * 1024  # 20 MiB

CACHEABLE_STATUS_CODES: frozenset[int] = frozenset({200, 301, 308, 404, 410})
NON_CACHEABLE_REQUEST_HEADERS: frozenset[str] = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "x-api-key",
        "x-auth-token",
    }
)
STRIPPED_RESPONSE_HEADERS: frozenset[str] = frozenset(
    {
        "set-cookie",
        "authorization",
        "proxy-authenticate",
        "www-authenticate",
    }
)
_MAX_AGE_RE = re.compile(r"(?:^|,)\s*max-age\s*=\s*(\d+)\s*(?:,|$)", re.IGNORECASE)


def build_cache_key(method: str, url: str) -> tuple[str, str]:
    """Derive a deterministic, credential-free cache key from normalized URL identity.

    Returns ``(cache_key_hex, origin)``. Raises ``URLValidationError`` if the URL
    fails syntax validation (e.g., contains embedded credentials or invalid scheme).
    """
    parsed = validate_url_syntax(url)
    upper_method = method.upper()
    canonical = f"{parsed.origin}|{upper_method}|{parsed.normalized_url}"
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return digest, parsed.origin


def _has_sensitive_request_headers(headers: dict[str, str] | None) -> bool:
    if not headers:
        return False
    return any(k.lower() in NON_CACHEABLE_REQUEST_HEADERS for k in headers)


def _has_sensitive_query_params(url: str) -> bool:
    parsed = validate_url_syntax(url)
    if not parsed.query:
        return False
    return any(k.lower() in SENSITIVE_QUERY_PARAMS for k, _ in parse_qsl(parsed.query, keep_blank_values=True))


def _parse_cache_control(headers: tuple[tuple[str, str], ...]) -> tuple[bool, float | None]:
    """Return ``(cacheable, max_age_override)`` from Cache-Control headers."""
    values = [v for k, v in headers if k.lower() == "cache-control"]
    if not values:
        return True, None
    combined = ",".join(values).lower()
    directives = {part.strip() for part in combined.split(",") if part.strip()}
    if "no-store" in directives or "private" in directives or "no-cache" in directives:
        return False, None
    match = _MAX_AGE_RE.search(combined)
    if match:
        max_age = int(match.group(1))
        if max_age <= 0:
            return False, 0.0
        return True, float(max_age)
    return True, None


@dataclass
class _CacheRecord:
    key: str
    origin: str
    response: HTTPResponse
    expires_at: float
    size_bytes: int


class SafeResponseCache:
    """Bounded, origin-isolated, credential-safe in-memory LRU cache."""

    def __init__(
        self,
        *,
        default_ttl_seconds: float = DEFAULT_TTL_SECONDS,
        max_entries: int = DEFAULT_MAX_ENTRIES,
        max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if default_ttl_seconds <= 0:
            raise ValueError("default_ttl_seconds must be > 0")
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1")
        if max_total_bytes < 1:
            raise ValueError("max_total_bytes must be >= 1")

        self.default_ttl_seconds = default_ttl_seconds
        self.max_entries = max_entries
        self.max_total_bytes = max_total_bytes
        self._clock = clock
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, _CacheRecord] = OrderedDict()
        self._total_bytes = 0

    def get(
        self,
        method: str,
        url: str,
        *,
        request_headers: dict[str, str] | None = None,
    ) -> HTTPResponse | None:
        """Retrieve a cached response if present, unexpired, and origin-matched."""
        if _has_sensitive_request_headers(request_headers):
            return None
        if _has_sensitive_query_params(url):
            return None

        key, origin = build_cache_key(method, url)
        now = self._clock()

        with self._lock:
            record = self._entries.get(key)
            if record is None:
                return None
            if record.origin != origin:
                # Defensive cross-origin guard
                self._remove_key_locked(key)
                return None
            if now >= record.expires_at:
                self._remove_key_locked(key)
                return None
            self._entries.move_to_end(key)
            resp = record.response
            return HTTPResponse(
                requested_url=resp.requested_url,
                final_url=resp.final_url,
                method=resp.method,
                status_code=resp.status_code,
                reason=resp.reason,
                headers=resp.headers,
                body=resp.body,
                redirect_history=resp.redirect_history,
                pinned_ip=resp.pinned_ip,
                resolved_ips=resp.resolved_ips,
                elapsed_ms=0.0,
                truncated=resp.truncated,
                bytes_read=resp.bytes_read,
                from_cache=True,
            )

    def put(
        self,
        method: str,
        url: str,
        response: HTTPResponse,
        *,
        request_headers: dict[str, str] | None = None,
        ttl_seconds: float | None = None,
    ) -> bool:
        """Store a cacheable response. Returns True if stored, False if skipped."""
        if _has_sensitive_request_headers(request_headers):
            return False
        if _has_sensitive_query_params(url):
            return False
        if response.status_code not in CACHEABLE_STATUS_CODES:
            return False
        if response.truncated:
            return False
        if any(k.lower() == "set-cookie" for k, _ in response.headers):
            return False

        cacheable, max_age = _parse_cache_control(response.headers)
        if not cacheable:
            return False

        effective_ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl_seconds
        if max_age is not None:
            effective_ttl = min(effective_ttl, max_age)
        if effective_ttl <= 0:
            return False

        key, origin = build_cache_key(method, url)
        size_bytes = len(response.body)
        if size_bytes > self.max_total_bytes:
            return False

        sanitized_headers = tuple(
            (k, v)
            for k, v in response.headers
            if k.lower() not in STRIPPED_RESPONSE_HEADERS
        )
        sanitized_response = HTTPResponse(
            requested_url=response.requested_url,
            final_url=response.final_url,
            method=response.method,
            status_code=response.status_code,
            reason=response.reason,
            headers=sanitized_headers,
            body=response.body,
            redirect_history=response.redirect_history,
            pinned_ip=response.pinned_ip,
            resolved_ips=response.resolved_ips,
            elapsed_ms=response.elapsed_ms,
            truncated=response.truncated,
            bytes_read=response.bytes_read,
            from_cache=False,
        )

        expires_at = self._clock() + effective_ttl
        record = _CacheRecord(
            key=key,
            origin=origin,
            response=sanitized_response,
            expires_at=expires_at,
            size_bytes=size_bytes,
        )

        with self._lock:
            self._evict_expired_locked()
            if key in self._entries:
                self._remove_key_locked(key)

            while (
                len(self._entries) >= self.max_entries
                or (self._total_bytes + size_bytes > self.max_total_bytes and self._entries)
            ):
                oldest_key = next(iter(self._entries))
                self._remove_key_locked(oldest_key)

            if self._total_bytes + size_bytes > self.max_total_bytes:
                return False

            self._entries[key] = record
            self._total_bytes += size_bytes
            return True

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._total_bytes = 0

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "entries": len(self._entries),
                "max_entries": self.max_entries,
                "total_bytes": self._total_bytes,
                "max_total_bytes": self.max_total_bytes,
            }

    def save_entry_to_file(self, method: str, url: str, path: Path) -> bool:
        """Persist a single cached entry as JSON (excluding credentials)."""
        key, origin = build_cache_key(method, url)
        with self._lock:
            record = self._entries.get(key)
            if record is None or self._clock() >= record.expires_at:
                return False
            remaining_ttl = max(0.0, record.expires_at - self._clock())
            payload = {
                "cache_format_version": "1",
                "key": record.key,
                "origin": origin,
                "remaining_ttl_seconds": remaining_ttl,
                "response": {
                    "requested_url": record.response.requested_url,
                    "final_url": record.response.final_url,
                    "method": record.response.method,
                    "status_code": record.response.status_code,
                    "reason": record.response.reason,
                    "headers": [[k, v] for k, v in record.response.headers],
                    "body_b64": base64.b64encode(record.response.body).decode("ascii"),
                    "redirect_history": [
                        {
                            "status_code": h.status_code,
                            "from_url": h.from_url,
                            "to_url": h.to_url,
                            "pinned_ip": h.pinned_ip,
                        }
                        for h in record.response.redirect_history
                    ],
                    "pinned_ip": record.response.pinned_ip,
                    "resolved_ips": list(record.response.resolved_ips),
                    "truncated": record.response.truncated,
                },
            }
        path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
        return True

    def load_entry_from_file(self, method: str, url: str, path: Path) -> HTTPResponse | None:
        """Safely load a persisted cache entry; malformed or mismatched entries return None."""
        try:
            key, origin = build_cache_key(method, url)
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return None
            if raw.get("cache_format_version") != "1":
                return None
            if raw.get("key") != key or raw.get("origin") != origin:
                return None
            ttl = raw.get("remaining_ttl_seconds")
            if not isinstance(ttl, (int, float)) or ttl <= 0:
                return None
            resp_data = raw.get("response")
            if not isinstance(resp_data, dict):
                return None
            status_code = resp_data.get("status_code")
            if not isinstance(status_code, int) or status_code not in CACHEABLE_STATUS_CODES:
                return None
            body = base64.b64decode(resp_data["body_b64"], validate=True)
            headers = tuple(
                (str(k), str(v))
                for k, v in resp_data.get("headers", [])
                if str(k).lower() not in STRIPPED_RESPONSE_HEADERS
            )
            hops = tuple(
                RedirectHop(
                    status_code=int(h["status_code"]),
                    from_url=str(h["from_url"]),
                    to_url=str(h["to_url"]),
                    pinned_ip=str(h["pinned_ip"]),
                )
                for h in resp_data.get("redirect_history", [])
            )
            response = HTTPResponse(
                requested_url=str(resp_data["requested_url"]),
                final_url=str(resp_data["final_url"]),
                method=str(resp_data["method"]),
                status_code=status_code,
                reason=str(resp_data.get("reason", "")),
                headers=headers,
                body=body,
                redirect_history=hops,
                pinned_ip=str(resp_data.get("pinned_ip", "")),
                resolved_ips=tuple(str(ip) for ip in resp_data.get("resolved_ips", [])),
                elapsed_ms=0.0,
                truncated=bool(resp_data.get("truncated", False)),
                bytes_read=len(body),
                from_cache=True,
            )
            if not self.put(method, url, response, ttl_seconds=float(ttl)):
                return None
            return response
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _remove_key_locked(self, key: str) -> None:
        removed = self._entries.pop(key, None)
        if removed is not None:
            self._total_bytes = max(0, self._total_bytes - removed.size_bytes)

    def _evict_expired_locked(self) -> None:
        now = self._clock()
        expired = [k for k, rec in self._entries.items() if now >= rec.expires_at]
        for k in expired:
            self._remove_key_locked(k)
