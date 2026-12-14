"""Deterministic redirect chain tracing via Phase 3 SafeHTTPClient (stdlib only)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from scripts.core.errors import BudgetExceededError, HttpClientError, URLValidationError
from scripts.core.http_client import RedirectHop, SafeHTTPClient
from scripts.core.url_safety import validate_url_syntax


@dataclass(frozen=True)
class RedirectTrace:
    """Complete trace of redirect hops for a single URL."""

    original_url: str
    hops: tuple[RedirectHop, ...] = ()
    final_url: str | None = None
    final_status: int | None = None
    redirect_count: int = 0
    loop_detected: bool = False
    cross_origin_hops: int = 0
    https_downgrade_blocked: bool = False
    failure_reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.failure_reason is None


def trace_redirects(
    url: str,
    *,
    http_client: SafeHTTPClient,
    method: str = "GET",
) -> RedirectTrace:
    """Trace redirects for ``url`` exclusively through Phase 3 ``SafeHTTPClient``."""
    try:
        resp = http_client.request(method, url, follow_redirects=True)
    except URLValidationError as exc:
        return RedirectTrace(
            original_url=url,
            https_downgrade_blocked=(exc.reason == "https_downgrade_blocked"),
            failure_reason=exc.reason,
        )
    except HttpClientError as exc:
        return RedirectTrace(
            original_url=url,
            loop_detected=(exc.reason == "redirect_loop"),
            failure_reason=exc.reason,
        )
    except BudgetExceededError as exc:
        return RedirectTrace(
            original_url=url,
            failure_reason=f"budget_exceeded:{exc.budget_type}",
        )

    cross_origin = 0
    for hop in resp.redirect_history:
        try:
            o_from = validate_url_syntax(hop.from_url).origin
            o_to = validate_url_syntax(hop.to_url).origin
            if o_from != o_to:
                cross_origin += 1
        except URLValidationError:
            pass

    return RedirectTrace(
        original_url=url,
        hops=resp.redirect_history,
        final_url=resp.final_url,
        final_status=resp.status_code,
        redirect_count=len(resp.redirect_history),
        cross_origin_hops=cross_origin,
    )
