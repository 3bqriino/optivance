"""Competitor classification and bounded public content gap analysis (stdlib only).

Security & epistemic invariants:
- Uses ONLY Phase 4 ``crawl_site()`` (backed by Phase 3 ``SafeHTTPClient``, SSRF protection,
  RFC 9309 robots.txt, and shared ``ExecutionBudget``).
- Never accesses private/authenticated pages and never fabricates competitor traffic,
  revenue, or conversion estimates.
- Distinguishes 5 competitor types instead of conflating every ranking domain with a
  direct business competitor.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from scripts.core.http_client import SafeHTTPClient
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlConfig, CrawlResult, crawl_site
from scripts.search.keyword_research import _meaningful_tokens

COMPETITOR_TYPES: frozenset[str] = frozenset(
    {
        "business_competitor",
        "search_competitor",
        "content_competitor",
        "marketplace_directory",
        "informational_publisher",
    }
)

_KNOWN_MARKETPLACES: frozenset[str] = frozenset(
    {"amazon.com", "ebay.com", "etsy.com", "g2.com", "capterra.com", "yelp.com", "tripadvisor.com"}
)
_KNOWN_PUBLISHERS: frozenset[str] = frozenset(
    {"wikipedia.org", "forbes.com", "nytimes.com", "medium.com", "reddit.com", "quora.com", "youtube.com"}
)


def classify_competitor_domain(
    domain: str,
    *,
    declared_type: str | None = None,
) -> str:
    """Classify a competitor domain into one of the 5 explicit Optivance competitor types."""
    if declared_type is not None:
        clean = declared_type.strip().lower()
        if clean not in COMPETITOR_TYPES:
            raise ValueError(f"Invalid competitor type {declared_type!r}; expected one of {sorted(COMPETITOR_TYPES)}.")
        return clean

    d = domain.strip().lower().removeprefix("www.")
    if d in _KNOWN_MARKETPLACES or any(d.endswith("." + m) for m in _KNOWN_MARKETPLACES):
        return "marketplace_directory"
    if d in _KNOWN_PUBLISHERS or any(d.endswith("." + p) for p in _KNOWN_PUBLISHERS):
        return "informational_publisher"
    return "search_competitor"


@dataclass(frozen=True)
class CompetitorProfile:
    """Public content observations for one competitor domain (zero fabricated traffic)."""

    domain: str
    root_url: str
    competitor_type: str
    pages_crawled: int
    observed_topics: tuple[str, ...]
    observed_titles: tuple[str, ...]
    observed_languages: tuple[str, ...]
    structured_data_types: tuple[str, ...]
    crawl_stopped_reason: str
    limitations: tuple[str, ...] = (
        "Bounded public HTTP crawl only; private pages, traffic, and revenue are not observed.",
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "domain": self.domain,
            "root_url": redact_url(self.root_url),
            "competitor_type": self.competitor_type,
            "pages_crawled": self.pages_crawled,
            "observed_topics": list(self.observed_topics),
            "observed_titles": list(self.observed_titles),
            "observed_languages": list(self.observed_languages),
            "structured_data_types": list(self.structured_data_types),
            "crawl_stopped_reason": self.crawl_stopped_reason,
            "limitations": list(self.limitations),
        }


def _extract_public_topics(crawl: CrawlResult) -> tuple[set[str], list[str], set[str]]:
    topics: set[str] = set()
    titles: list[str] = []
    langs: set[str] = set()
    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.extracted is None:
            continue
        if page.extracted.title and page.extracted.title.strip():
            t = page.extracted.title.strip()
            titles.append(t)
            topics.update(_meaningful_tokens(t.lower()))
        for h in page.extracted.headings:
            if h.level in (1, 2) and h.text.strip():
                topics.update(_meaningful_tokens(h.text.lower()))
        if page.extracted.html_lang:
            langs.add(page.extracted.html_lang)
    return topics, titles, langs


def crawl_competitor_public_content(
    competitor_url: str,
    *,
    http_client: SafeHTTPClient,
    declared_type: str | None = None,
    max_pages: int = 15,
    max_depth: int = 2,
) -> tuple[CompetitorProfile, CrawlResult]:
    """Crawl publicly accessible competitor pages via Phase 4 bounded crawler."""
    crawl = crawl_site(
        competitor_url,
        http_client=http_client,
        config=CrawlConfig(
            max_pages=max_pages,
            max_depth=max_depth,
            scope_policy="same_origin",
            respect_robots_txt=True,
        ),
    )
    topics, titles, langs = _extract_public_topics(crawl)
    domain = competitor_url.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0].lower()
    comp_type = classify_competitor_domain(domain, declared_type=declared_type)

    profile = CompetitorProfile(
        domain=domain,
        root_url=crawl.seed_url,
        competitor_type=comp_type,
        pages_crawled=len(crawl.pages),
        observed_topics=tuple(sorted(topics)),
        observed_titles=tuple(titles[:50]),
        observed_languages=tuple(sorted(langs)),
        structured_data_types=(),
        crawl_stopped_reason=crawl.stopped_reason,
    )
    return profile, crawl


@dataclass(frozen=True)
class CompetitorGapReport:
    """Observed public content gap analysis (not guaranteed ranking opportunities)."""

    target_domain: str
    competitors: tuple[CompetitorProfile, ...]
    competitor_only_topics: tuple[str, ...]
    target_only_topics: tuple[str, ...]
    shared_topics: tuple[str, ...]
    excluded_domains: tuple[str, ...] = ()
    disclaimer: str = (
        "Observed public content gaps only — NOT guaranteed ranking opportunities or traffic estimates."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_domain": self.target_domain,
            "competitors": [c.to_dict() for c in self.competitors],
            "competitor_only_topics": list(self.competitor_only_topics),
            "target_only_topics": list(self.target_only_topics),
            "shared_topics": list(self.shared_topics),
            "excluded_domains": list(self.excluded_domains),
            "disclaimer": self.disclaimer,
        }


def analyze_competitor_gaps(
    target_crawl: CrawlResult,
    competitor_profiles: list[CompetitorProfile],
    *,
    excluded_domains: set[str] | None = None,
) -> CompetitorGapReport:
    """Compare observed public topical coverage between target site and competitors."""
    excluded = {d.strip().lower() for d in (excluded_domains or set())}
    active = [c for c in competitor_profiles if c.domain.lower() not in excluded]

    target_topics, _, _ = _extract_public_topics(target_crawl)
    comp_topics: set[str] = set()
    for comp in active:
        comp_topics.update(comp.observed_topics)

    target_domain = target_crawl.seed_url.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0].lower()
    return CompetitorGapReport(
        target_domain=target_domain,
        competitors=tuple(active),
        competitor_only_topics=tuple(sorted(comp_topics - target_topics)),
        target_only_topics=tuple(sorted(target_topics - comp_topics)),
        shared_topics=tuple(sorted(target_topics & comp_topics)),
        excluded_domains=tuple(sorted(excluded)),
    )
