"""Faceted navigation audit: multi-filter URLs, filter/sort pages duplicating their base page,
session and tracking parameters, and URL-parameter crawl traps (stdlib only).

Uses only URLs actually observed in the crawl (crawled pages and internal link targets).
Parameter roles come from common naming conventions and are labeled heuristics.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from scripts.audits.finding_builder import make_finding, ok_pages, utc_now_iso
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult

_FACET_REF = "https://developers.google.com/search/docs/crawling-indexing/crawling-managing-faceted-navigation"
_CANON_REF = "https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls"

PAGINATION_PARAMS = frozenset({"page", "p", "paged", "pg", "pagenum", "page_no", "start", "offset"})
SORT_PARAMS = frozenset({"sort", "sort_by", "sortby", "orderby", "order", "dir", "direction"})
VIEW_PARAMS = frozenset({"view", "display", "limit", "per_page", "perpage", "show", "grid", "layout", "mode", "count"})
SESSION_PARAMS = frozenset({"sid", "sessionid", "session_id", "phpsessid", "jsessionid", "aspsessionid"})
TRACKING_PREFIXES = ("utm_",)
TRACKING_PARAMS = frozenset({"gclid", "fbclid", "msclkid", "yclid", "mc_cid", "mc_eid", "_ga", "ref", "srsltid"})

_WORD = re.compile(r"[\w\u0600-\u06FF]{2,}")


def param_role(name: str) -> str:
    key = name.strip().lower()
    if key.startswith(TRACKING_PREFIXES) or key in TRACKING_PARAMS:
        return "tracking"
    if key in SESSION_PARAMS:
        return "session"
    if key in PAGINATION_PARAMS:
        return "pagination"
    if key in SORT_PARAMS:
        return "sort"
    if key in VIEW_PARAMS:
        return "view"
    return "filter"


def _base(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


def _params(url: str) -> list[tuple[str, str]]:
    return parse_qsl(urlsplit(url).query, keep_blank_values=True)


def _canonical(page: CrawledPage) -> str | None:
    if page.html_canonicals:
        return page.html_canonicals[0]
    if page.http_canonicals:
        return page.http_canonicals[0]
    return None


def _terms(page: CrawledPage) -> set[str]:
    ext = page.extracted
    return set(_WORD.findall((ext.visible_text_sample if ext else "").casefold()))


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


def audit_faceted_navigation(crawl: CrawlResult, *, trap_threshold: int = 25) -> dict[str, Any]:
    """Return ``{"summary": {...}, "findings": [...]}`` for parameterized internal URLs."""
    now_iso = utc_now_iso()
    observed: set[str] = set(crawl.pages)
    for edge in crawl.link_graph.edges:
        if edge.is_internal and edge.target_url:
            observed.add(edge.target_url)
    # Raw hrefs as written on the page: the crawler normalizes parameter order and drops tracking
    # parameters, which would hide reordered duplicates and utm_ links.
    for url, page in ok_pages(crawl):
        host = urlsplit(url).netloc.lower()
        for link in page.extracted.links:  # type: ignore[union-attr]
            target = (link.resolved_url or "").split("#", 1)[0]
            if target and urlsplit(target).netloc.lower() == host:
                observed.add(target)
    param_urls = sorted(u for u in observed if urlsplit(u).query)

    by_base: dict[str, list[str]] = defaultdict(list)
    role_counts: dict[str, int] = defaultdict(int)
    session_urls: list[str] = []
    tracking_urls: list[str] = []
    for u in param_urls:
        roles = {param_role(k) for k, _ in _params(u)}
        for r in roles:
            role_counts[r] += 1
        if "session" in roles:
            session_urls.append(u)
        if "tracking" in roles:
            tracking_urls.append(u)
        if roles & {"filter", "sort", "view"}:
            by_base[_base(u)].append(u)

    summary: dict[str, Any] = {
        "parameterized_urls_observed": len(param_urls),
        "urls_by_parameter_role": dict(sorted(role_counts.items())),
        "faceted_base_paths": len(by_base),
        "note": (
            "Parameter roles (filter, sort, view, pagination, session, tracking) are inferred from common "
            "parameter names. Only URLs seen in this crawl are counted; the real number of combinations can be larger."
        ),
    }
    findings: list[dict[str, Any]] = []
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="FCT", seq=seq, observed_at=now_iso, **kw))

    # 1. Crawl traps: many combinations, deep combinations, or the same filters in a different order.
    for base in sorted(by_base):
        variants = by_base[base]
        max_filters = max(sum(1 for k, _ in _params(v) if param_role(k) == "filter") for v in variants)
        order_keys: dict[tuple[tuple[str, str], ...], set[str]] = defaultdict(set)
        for v in variants:
            pairs = tuple(sorted((k.lower(), val) for k, val in _params(v) if param_role(k) != "tracking"))
            order_keys[pairs].add(v)
        reordered = sum(len(s) - 1 for s in order_keys.values() if len(s) > 1)
        if len(variants) >= trap_threshold or max_filters >= 4 or reordered:
            reasons = []
            if len(variants) >= trap_threshold:
                reasons.append(f"{len(variants)} filter/sort URLs for one path")
            if max_filters >= 4:
                reasons.append(f"up to {max_filters} filters combined in one URL")
            if reordered:
                reasons.append(f"{reordered} URL(s) repeat the same filters in a different order")
            add(
                category="crawlability",
                affected_url=base,
                affected_url_count=len(variants),
                title="Filter URLs can create a crawl trap",
                description=(
                    "Filter and sort links on this page produce many URL combinations. Crawlers can spend their "
                    "time on near-identical combinations instead of your real pages. Seen: " + "; ".join(reasons) + "."
                ),
                evidence_summary="; ".join(reasons) + ".",
                measured_values={
                    "variant_count": len(variants),
                    "max_filters_in_one_url": max_filters,
                    "reordered_duplicates": reordered,
                    "sample_urls": [redact_url(v) for v in variants[:10]],
                },
                recommendation=(
                    "Keep one fixed parameter order, link only to filter combinations worth indexing, and stop "
                    "crawlers from following the rest (robots.txt Disallow for deep combinations, or fragment/"
                    "JavaScript filters that do not create new URLs). Do not rely on nofollow alone."
                ),
                verification_method="Re-crawl the path and confirm the number of filter URLs drops and order is consistent.",
                source_reference_url=_FACET_REF,
                severity="Medium",
                confidence="Medium",
                impact="Medium",
                effort="Medium",
                risk="Medium",
                limitations=["Bounded crawl; the full combination space was not enumerated."],
            )

    # 2. Crawled multi-filter pages that stay indexable with a self canonical.
    multi_indexable: dict[str, list[str]] = defaultdict(list)
    # 3. Filter/sort/view pages that duplicate their base page without pointing to it.
    duplicates: dict[str, list[dict[str, Any]]] = defaultdict(list)
    crawled_ok = dict(ok_pages(crawl))
    for url, page in crawled_ok.items():
        params = _params(url)
        roles = [param_role(k) for k, _ in params]
        if not set(roles) & {"filter", "sort", "view"}:
            continue
        canon = _canonical(page)
        canon_base = _base(canon) if canon else None
        points_to_base = canon is not None and canon_base == _base(url) and not urlsplit(canon).query
        if page.indexability == "indexable" and not points_to_base and roles.count("filter") >= 2:
            multi_indexable[_base(url)].append(url)
        base_page = crawled_ok.get(_base(url)) or crawled_ok.get(_base(url) + "/")
        if base_page is None or points_to_base or page.indexability != "indexable":
            continue
        same_hash = page.content_hash is not None and page.content_hash == base_page.content_hash
        sim = _jaccard(_terms(page), _terms(base_page))
        same_title = (page.extracted.title or "").strip() == (base_page.extracted.title or "").strip()  # type: ignore[union-attr]
        if same_hash or (same_title and sim >= 0.9):
            duplicates[_base(url)].append({"url": redact_url(url), "text_similarity": round(sim, 3)})

    for base in sorted(multi_indexable):
        urls = multi_indexable[base]
        add(
            category="indexability",
            affected_url=base,
            affected_url_count=len(urls),
            title=f"{len(urls)} multi-filter URL(s) are indexable",
            description=(
                "Pages that combine two or more filters are open to indexing and canonicalize to themselves. "
                "Most such combinations are thin variations of the category page."
            ),
            evidence_summary=f"{len(urls)} crawled URL(s) with >=2 filter parameters, indexable, no canonical to the base.",
            measured_values={"urls": [redact_url(u) for u in urls[:10]]},
            recommendation=(
                "Keep indexable only the filter pages people search for (for example a brand + category). Point "
                "the others' canonical to the category page or add noindex."
            ),
            verification_method="Re-crawl and confirm multi-filter URLs canonicalize to the base or are noindex.",
            source_reference_url=_FACET_REF,
            severity="Medium",
            confidence="High",
            impact="Medium",
            effort="Medium",
        )
    for base in sorted(duplicates):
        items = duplicates[base]
        add(
            category="indexability",
            affected_url=base,
            affected_url_count=len(items),
            title=f"{len(items)} filter/sort URL(s) duplicate their base page",
            description=(
                "These parameter URLs show the same title and nearly the same text as the base page, "
                "but do not point their canonical to it, so search engines see duplicates."
            ),
            evidence_summary=f"{len(items)} URL(s) identical or >=90% similar to {redact_url(base)}.",
            measured_values={"base_url": redact_url(base), "duplicates": items[:10]},
            recommendation="Set rel=canonical on sort/view/filter URLs to the base page URL without parameters.",
            verification_method="Re-fetch the parameter URLs and confirm their canonical is the base page.",
            source_reference_url=_CANON_REF,
            severity="Medium",
            confidence="High",
            impact="Medium",
            effort="Low",
            limitations=["Text similarity uses the first 4,000 characters of visible text."],
        )

    if session_urls:
        add(
            category="crawlability",
            affected_url="sitewide",
            affected_url_count=len(session_urls),
            title="Internal links carry session IDs in the URL",
            description="Session parameters create a new URL for every visit, so the same page is crawled endlessly.",
            evidence_summary=f"{len(session_urls)} URL(s) with session parameters.",
            measured_values={"sample_urls": [redact_url(u) for u in session_urls[:10]]},
            recommendation="Keep sessions in cookies, not URLs, and remove session parameters from all internal links.",
            verification_method="Re-crawl and confirm no internal URL contains a session parameter.",
            source_reference_url=_FACET_REF,
            severity="Medium",
            confidence="High",
            impact="Medium",
            effort="Medium",
        )
    if tracking_urls:
        add(
            category="internal_linking",
            affected_url="sitewide",
            affected_url_count=len(tracking_urls),
            title="Internal links carry tracking parameters (utm_, gclid, ...)",
            description=(
                "Tracking parameters on internal links make extra URLs for the same page and can overwrite "
                "the original traffic source in analytics."
            ),
            evidence_summary=f"{len(tracking_urls)} internal URL(s) with tracking parameters.",
            measured_values={"sample_urls": [redact_url(u) for u in tracking_urls[:10]]},
            recommendation="Link internally to clean URLs; keep utm_ parameters for links from other sites and campaigns.",
            verification_method="Re-crawl and confirm internal links have no tracking parameters.",
            source_reference_url=_CANON_REF,
            severity="Low",
            confidence="High",
            impact="Low",
            effort="Low",
        )

    return {"summary": summary, "findings": findings}
