"""Bounded recursive sitemap index traversal via Phase 3 SafeHTTPClient (stdlib only)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from scripts.core.errors import BudgetExceededError, HttpClientError, URLValidationError
from scripts.core.http_client import SafeHTTPClient
from scripts.discovery.sitemap_parser import (
    MAX_SITEMAP_BYTES,
    MAX_SITEMAP_URLS,
    SitemapEntry,
    SitemapSecurityError,
    parse_sitemap_bytes,
)

DEFAULT_MAX_SITEMAP_DEPTH = 3
DEFAULT_MAX_SITEMAP_COUNT = 50


@dataclass
class SitemapDiscoveryResult:
    """Aggregated outcome of bounded sitemap & sitemap-index traversal."""

    fetched_sitemaps: list[str] = field(default_factory=list)
    entries: list[SitemapEntry] = field(default_factory=list)
    failed_sitemaps: list[dict[str, str]] = field(default_factory=list)
    invalid_urls: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def discover_sitemaps_from_url(
    seed_sitemap_urls: list[str],
    *,
    http_client: SafeHTTPClient,
    max_depth: int = DEFAULT_MAX_SITEMAP_DEPTH,
    max_sitemaps: int = DEFAULT_MAX_SITEMAP_COUNT,
    max_bytes_per_sitemap: int = MAX_SITEMAP_BYTES,
    max_urls_per_sitemap: int = MAX_SITEMAP_URLS,
    allow_gzip: bool = True,
    allowed_origins: frozenset[str] | set[str] | None = None,
) -> SitemapDiscoveryResult:
    """Fetch and recursively traverse sitemaps/indexes exclusively through ``SafeHTTPClient``."""
    result = SitemapDiscoveryResult()
    queue: deque[tuple[str, int]] = deque((u, 0) for u in seed_sitemap_urls)
    visited: set[str] = set()

    while queue:
        sitemap_url, depth = queue.popleft()
        if sitemap_url in visited:
            continue
        if len(result.fetched_sitemaps) >= max_sitemaps:
            result.warnings.append(
                f"Reached maximum sitemap count ({max_sitemaps}); remaining sitemaps skipped."
            )
            break
        if depth > max_depth:
            result.warnings.append(
                f"Skipped nested sitemap '{sitemap_url}' exceeding max depth ({max_depth})."
            )
            continue

        visited.add(sitemap_url)
        try:
            resp = http_client.get(sitemap_url, follow_redirects=True)
        except (URLValidationError, HttpClientError, BudgetExceededError) as exc:
            reason = getattr(exc, "reason", None) or getattr(exc, "budget_type", None) or exc.error_code
            result.failed_sitemaps.append({"url": sitemap_url, "reason": str(reason)})
            if isinstance(exc, BudgetExceededError):
                result.warnings.append(f"Stopped sitemap discovery due to budget exhaustion: {reason}.")
                break
            continue

        if resp.status_code != 200:
            result.failed_sitemaps.append(
                {"url": sitemap_url, "reason": f"http_{resp.status_code}"}
            )
            continue

        result.fetched_sitemaps.append(resp.final_url)
        try:
            parsed = parse_sitemap_bytes(
                resp.body,
                max_bytes=min(max_bytes_per_sitemap, MAX_SITEMAP_BYTES),
                max_urls=max_urls_per_sitemap,
                allow_gzip=allow_gzip,
            )
        except SitemapSecurityError as exc:
            result.failed_sitemaps.append({"url": sitemap_url, "reason": exc.reason})
            continue

        result.invalid_urls.extend(parsed.invalid_urls)
        result.warnings.extend(parsed.warnings)

        if parsed.kind == "invalid":
            result.failed_sitemaps.append(
                {"url": sitemap_url, "reason": parsed.error or "invalid_sitemap"}
            )
            continue

        if parsed.kind == "urlset":
            result.entries.extend(parsed.urls)
        elif parsed.kind == "sitemapindex":
            for child in parsed.child_sitemaps:
                if allowed_origins is not None and url_origin(child.loc) not in allowed_origins:
                    result.warnings.append(
                        f"Skipped nested sitemap '{child.loc}' outside the allowed origin(s)."
                    )
                    continue
                if child.loc not in visited:
                    queue.append((child.loc, depth + 1))

    return result


def url_origin(url: str) -> str:
    """Lower-cased scheme://host[:port] of ``url`` ("" when it cannot be parsed)."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return ""
    if not parts.scheme or not parts.netloc:
        return ""
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}"
