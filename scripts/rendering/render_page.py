"""Optional Tier 2 Playwright JavaScript rendering helper (DISABLED BY DEFAULT).

SECURITY DECISION (Phase 4 Audit):
- External JavaScript rendering via Playwright is **DISABLED BY DEFAULT** because
  ``page.route()`` URL validation callbacks do NOT socket-pin Chromium's internal
  C++ DNS resolver (leaving a DNS-rebinding TOCTOU window between URL validation
  and Chromium's TCP connection).
- Until a tested network-isolated browser transport (e.g., network namespace /
  egress-enforcing proxy) is implemented and verified, ``render_page_safe()``
  validates the requested URL via Phase 3 ``url_safety.py`` (returning ``blocked``
  for unsafe URLs) and otherwise returns ``status="unavailable"`` so Tier 1
  static HTML inspection remains authoritative and safe.
- Browser rendering is NEVER claimed to be SSRF-proof.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from typing import Any

from scripts.core.errors import URLValidationError
from scripts.core.url_safety import ResolverFunc, validate_url
from scripts.crawler.html_extract import extract_html_signals

DEFAULT_RENDER_TIMEOUT_MS = 15_000
DEFAULT_MAX_SUBRESOURCES = 100
EXTERNAL_RENDERING_ENABLED_BY_DEFAULT = False


def is_playwright_available() -> bool:
    """Return True iff the optional ``playwright`` package is importable."""
    return importlib.util.find_spec("playwright") is not None


def check_browser_request_allowed(
    url: str,
    *,
    resource_type: str = "document",
    request_count: int = 1,
    max_requests: int = DEFAULT_MAX_SUBRESOURCES,
    resolver: ResolverFunc | None = None,
    allow_local_targets: bool = False,
    local_targets_env: str | None = None,
) -> tuple[bool, str]:
    """Deterministically validate whether a browser request (document or subresource) is safe.

    Never applies ``allow_local_targets`` to subresources or non-document requests.
    """
    if request_count > max_requests:
        return False, f"max_subresources_exceeded:{max_requests}"

    is_subresource = resource_type != "document"
    try:
        validate_url(
            url,
            resolver=resolver,
            is_redirect=is_subresource,  # Subresources NEVER receive local target allowlist
            allow_local_targets=(allow_local_targets and not is_subresource),
            local_targets_env=local_targets_env,
        )
    except URLValidationError as exc:
        return False, f"ssrf_blocked:{exc.reason}"
    return True, "allowed"


@dataclass(frozen=True)
class DOMParityComparison:
    """Comparison between raw Tier 1 HTML and Tier 2 JS-rendered DOM."""

    url: str
    raw_title: str | None
    rendered_title: str | None
    title_changed: bool
    raw_canonical: str | None
    rendered_canonical: str | None
    canonical_changed: bool
    raw_meta_robots: tuple[str, ...]
    rendered_meta_robots: tuple[str, ...]
    meta_robots_changed: bool
    raw_h1_count: int
    rendered_h1_count: int
    raw_link_count: int
    rendered_link_count: int
    raw_jsonld_count: int
    rendered_jsonld_count: int
    raw_text_length: int
    rendered_text_length: int
    js_dependent_signals: tuple[str, ...]
    confidence: str  # "Confirmed" when observed deterministically via rendered_dom, else "Medium"

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "title_changed": self.title_changed,
            "canonical_changed": self.canonical_changed,
            "meta_robots_changed": self.meta_robots_changed,
            "raw_h1_count": self.raw_h1_count,
            "rendered_h1_count": self.rendered_h1_count,
            "raw_link_count": self.raw_link_count,
            "rendered_link_count": self.rendered_link_count,
            "raw_jsonld_count": self.raw_jsonld_count,
            "rendered_jsonld_count": self.rendered_jsonld_count,
            "raw_text_length": self.raw_text_length,
            "rendered_text_length": self.rendered_text_length,
            "js_dependent_signals": list(self.js_dependent_signals),
            "confidence": self.confidence,
        }


def compare_raw_and_rendered_dom(
    raw_html: str | bytes,
    rendered_html: str | bytes,
    *,
    url: str,
) -> DOMParityComparison:
    """Compare raw HTML signals against JS-rendered DOM signals."""
    raw = extract_html_signals(raw_html, base_url=url)
    ren = extract_html_signals(rendered_html, base_url=url)

    raw_canon = raw.canonical_urls[0] if raw.canonical_urls else None
    ren_canon = ren.canonical_urls[0] if ren.canonical_urls else None

    signals: list[str] = []
    if raw.title != ren.title:
        signals.append("title_js_modified")
    if raw_canon != ren_canon:
        signals.append("canonical_js_modified")
    if tuple(raw.meta_robots) != tuple(ren.meta_robots):
        signals.append("meta_robots_js_modified")
    if len([h for h in raw.headings if h.level == 1]) != len([h for h in ren.headings if h.level == 1]):
        signals.append("h1_js_modified")
    if len(ren.links) > len(raw.links):
        signals.append("links_js_injected")
    if len(ren.json_ld_blocks) > len(raw.json_ld_blocks):
        signals.append("structured_data_js_injected")
    if len(ren.visible_text_sample) > max(len(raw.visible_text_sample) * 2, len(raw.visible_text_sample) + 200):
        signals.append("main_content_js_rendered")

    return DOMParityComparison(
        url=url,
        raw_title=raw.title,
        rendered_title=ren.title,
        title_changed=(raw.title != ren.title),
        raw_canonical=raw_canon,
        rendered_canonical=ren_canon,
        canonical_changed=(raw_canon != ren_canon),
        raw_meta_robots=tuple(raw.meta_robots),
        rendered_meta_robots=tuple(ren.meta_robots),
        meta_robots_changed=(tuple(raw.meta_robots) != tuple(ren.meta_robots)),
        raw_h1_count=len([h for h in raw.headings if h.level == 1]),
        rendered_h1_count=len([h for h in ren.headings if h.level == 1]),
        raw_link_count=len(raw.links),
        rendered_link_count=len(ren.links),
        raw_jsonld_count=len(raw.json_ld_blocks),
        rendered_jsonld_count=len(ren.json_ld_blocks),
        raw_text_length=len(raw.visible_text_sample),
        rendered_text_length=len(ren.visible_text_sample),
        js_dependent_signals=tuple(signals),
        confidence="Confirmed",
    )


@dataclass(frozen=True)
class RenderResult:
    """Structured output of an optional Playwright render attempt."""

    url: str
    status: str  # "rendered" | "unavailable" | "blocked" | "error"
    rendered_html: str | None = None
    http_status: int | None = None
    blocked_requests: tuple[dict[str, str], ...] = ()
    reason: str = ""
    limitations: tuple[str, ...] = field(default_factory=tuple)


def render_page_safe(
    url: str,
    *,
    timeout_ms: int = DEFAULT_RENDER_TIMEOUT_MS,
    max_subresources: int = DEFAULT_MAX_SUBRESOURCES,
    resolver: ResolverFunc | None = None,
    allow_local_targets: bool = False,
    local_targets_env: str | None = None,
) -> RenderResult:
    """Optional Playwright render interface — DISABLED BY DEFAULT pending browser network isolation.

    - Unsafe URLs (non-HTTP(S), private IPs, metadata endpoints) return ``status="blocked"``.
    - Valid external URLs return ``status="unavailable"`` with reason
      ``"external_browser_rendering_disabled_by_default"`` until a verified
      network-isolated browser transport is implemented (Chromium's internal DNS
      resolver is not socket-pinned by ``page.route()`` alone).
    - Tier 1 technical SEO audits operate fully without Playwright.
    """
    # Always validate the initial target URL through Phase 3 url_safety first
    allowed, check_reason = check_browser_request_allowed(
        url,
        resource_type="document",
        request_count=1,
        max_requests=max_subresources,
        resolver=resolver,
        allow_local_targets=allow_local_targets,
        local_targets_env=local_targets_env,
    )
    if not allowed:
        return RenderResult(
            url=url,
            status="blocked",
            reason=check_reason,
            limitations=("Blocked by Phase 3 URL/SSRF validation prior to browser launch.",),
        )

    # Phase 4 Audit Security Decision: external browser rendering disabled by default
    # until a network-isolated browser transport prevents DNS rebinding in Chromium.
    return RenderResult(
        url=url,
        status="unavailable",
        reason="external_browser_rendering_disabled_by_default",
        limitations=(
            "External Playwright rendering is disabled by default because Chromium's "
            "internal DNS resolver is not socket-pinned by page.route() callbacks "
            "(unresolved DNS-rebinding limitation). Tier 1 static HTTP/HTML inspection "
            "remains authoritative.",
        ),
    )
