"""Deterministic URL normalization, deduplication, and UrlInventory builder (stdlib only)."""

from __future__ import annotations

import datetime as _dt
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlencode, urljoin

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.url_safety import validate_url_syntax

# Known tracking parameters stripped only when strip_tracking_params=True.
# Page-identity parameters (e.g. id, page, lang, q, category, sort) are ALWAYS preserved.
DEFAULT_TRACKING_PARAMS: frozenset[str] = frozenset(
    {
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "utm_id",
        "gclid",
        "fbclid",
        "msclkid",
        "mc_cid",
        "mc_eid",
    }
)

VALID_DISCOVERY_SOURCES: frozenset[str] = frozenset(
    {
        "seed",
        "sitemap",
        "internal_link",
        "gsc",
        "analytics",
        "user_supplied",
        "redirect_target",
    }
)


def normalize_url(
    raw_url: str,
    *,
    base_url: str | None = None,
    strip_tracking_params: bool = True,
    tracking_params: frozenset[str] = DEFAULT_TRACKING_PARAMS,
    trailing_slash_policy: str = "preserve",  # "preserve" | "strip" | "add"
) -> str:
    """Deterministically normalize a URL while preserving page-identity parameters.

    - Resolves relative URLs against ``base_url`` when provided.
    - Lowercases scheme and IDNA-normalized hostname, strips default ports (:80/:443).
    - Removes fragments (#...).
    - Strips only configured tracking parameters; sorts remaining query parameters
      deterministically while preserving duplicate keys and values.
    """
    candidate = raw_url.strip()
    if base_url is not None:
        candidate = urljoin(base_url, candidate)

    parsed = validate_url_syntax(candidate)
    path = parsed.path or "/"
    if trailing_slash_policy == "strip" and path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    elif trailing_slash_policy == "add" and not path.endswith("/"):
        # Avoid adding trailing slash to obvious file paths with extensions
        last_segment = path.rsplit("/", 1)[-1]
        if "." not in last_segment:
            path = path + "/"

    query = parsed.query
    if query:
        pairs = parse_qsl(query, keep_blank_values=True)
        filtered: list[tuple[str, str]] = []
        for k, v in pairs:
            if strip_tracking_params and k.lower() in tracking_params:
                continue
            filtered.append((k, v))
        filtered.sort(key=lambda item: (item[0], item[1]))
        query = urlencode(filtered, doseq=True)

    return f"{parsed.origin}{path}?{query}" if query else f"{parsed.origin}{path}"


@dataclass
class DiscoveredURL:
    """Tracked discovered URL preserving original, normalized, canonical, and provenance."""

    original_url: str
    normalized_url: str
    discovery_sources: list[str] = field(default_factory=list)
    canonical_url: str | None = None
    lastmod: str | None = None
    hreflang_alternates: dict[str, str] = field(default_factory=dict)
    discovered_from: list[str] = field(default_factory=list)

    def to_inventory_record(
        self,
        *,
        observed_at: str | None = None,
        http_status: int | None = None,
        final_url: str | None = None,
        redirect_chain: list[str] | None = None,
        robots_txt_allowed: bool | None = None,
        meta_robots: list[str] | None = None,
        x_robots_tag: list[str] | None = None,
        crawlability: str = "unknown",
        indexability: str = "unknown",
        crawl_depth: int | None = None,
        inbound_internal_links: int | None = None,
        content_hash: str | None = None,
        rendered_dom_checked: bool = False,
        gsc_index_verdict: str | None = None,
    ) -> dict[str, Any]:
        """Convert to a ``schemas/url-inventory.schema.json``-compliant record."""
        ts = (
            observed_at
            if observed_at is not None
            else _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        )
        # ADR-004 enforcement: blocked_by_robots cannot claim indexable/noindex without GSC verdict
        eff_indexability = indexability
        if crawlability == "blocked_by_robots" and not gsc_index_verdict:
            if eff_indexability in {"indexable", "noindex"}:
                eff_indexability = "unknown"

        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "url": self.normalized_url,
            "final_url": final_url or self.normalized_url,
            "discovery_source": list(self.discovery_sources) or ["user_supplied"],
            "http_status": http_status,
            "redirect_chain": list(redirect_chain or []),
            "canonical_url": self.canonical_url,
            "robots_directives": {
                "robots_txt_allowed": robots_txt_allowed,
                "meta_robots": list(meta_robots or []),
                "x_robots_tag": list(x_robots_tag or []),
            },
            "crawlability": crawlability,
            "indexability": eff_indexability,
            "crawl_depth": crawl_depth,
            "inbound_internal_links": inbound_internal_links,
            "content_hash": content_hash,
            "rendered_dom_checked": rendered_dom_checked,
            "gsc_index_verdict": gsc_index_verdict,
            "last_observed_at": ts,
        }
        return record


class URLInventoryBuilder:
    """Deterministic, auditable URL discovery deduplicator."""

    def __init__(
        self,
        *,
        strip_tracking_params: bool = True,
        trailing_slash_policy: str = "preserve",
    ) -> None:
        self._strip_tracking = strip_tracking_params
        self._trailing_slash_policy = trailing_slash_policy
        self._entries: dict[str, DiscoveredURL] = {}

    def add(
        self,
        raw_url: str,
        *,
        source: str,
        base_url: str | None = None,
        discovered_from: str | None = None,
        lastmod: str | None = None,
        hreflang_alternates: dict[str, str] | None = None,
    ) -> DiscoveredURL:
        if source not in VALID_DISCOVERY_SOURCES:
            raise ValueError(
                f"Invalid discovery_source {source!r}; expected one of {sorted(VALID_DISCOVERY_SOURCES)}."
            )
        norm = normalize_url(
            raw_url,
            base_url=base_url,
            strip_tracking_params=self._strip_tracking,
            trailing_slash_policy=self._trailing_slash_policy,
        )
        entry = self._entries.get(norm)
        if entry is None:
            entry = DiscoveredURL(
                original_url=raw_url,
                normalized_url=norm,
                discovery_sources=[source],
                lastmod=lastmod,
                hreflang_alternates=dict(hreflang_alternates or {}),
                discovered_from=[discovered_from] if discovered_from else [],
            )
            self._entries[norm] = entry
        else:
            if source not in entry.discovery_sources:
                entry.discovery_sources.append(source)
            if discovered_from and discovered_from not in entry.discovered_from:
                entry.discovered_from.append(discovered_from)
            if lastmod and not entry.lastmod:
                entry.lastmod = lastmod
            if hreflang_alternates:
                entry.hreflang_alternates.update(hreflang_alternates)
        return entry

    def add_many(self, urls: Iterable[str], *, source: str, base_url: str | None = None) -> list[DiscoveredURL]:
        return [self.add(u, source=source, base_url=base_url) for u in urls]

    def get(self, normalized_url: str) -> DiscoveredURL | None:
        return self._entries.get(normalized_url)

    def all_urls(self) -> list[DiscoveredURL]:
        return [self._entries[k] for k in sorted(self._entries)]

    def __len__(self) -> int:
        return len(self._entries)
