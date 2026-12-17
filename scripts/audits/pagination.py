"""Pagination audit: paginated series, links between pages, canonicals and unreachable pages (stdlib only).

Follows Google's pagination guidance: each page in a series keeps its own canonical, pages link to each
other with crawlable <a href> links, and rel=next/prev is not used by Google (reported, never required).
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from scripts.audits.faceted_navigation import PAGINATION_PARAMS
from scripts.audits.finding_builder import make_finding, ok_pages, utc_now_iso
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult

_PAGINATION_REF = "https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading"
_PATH_PAGE = re.compile(r"^(?P<prefix>.*?)/(?:page|pages|p|صفحة)[/-](?P<num>\d{1,5})/?$", re.IGNORECASE)
_FRAGMENT_PAGE = re.compile(r"#.*\b(?:page|p|pg)[=/-]?\d+", re.IGNORECASE)


def page_position(url: str) -> tuple[str, int] | None:
    """Return (series_key, page_number) for a paginated URL, or None. Page 1 of a series is its base URL."""
    parts = urlsplit(url)
    m = _PATH_PAGE.match(parts.path)
    params = parse_qsl(parts.query, keep_blank_values=True)
    if m:
        base_path = (m.group("prefix") or "") + "/"
        key = urlunsplit((parts.scheme, parts.netloc, base_path, urlencode(params), ""))
        return key, int(m.group("num"))
    for i, (k, v) in enumerate(params):
        if k.lower() in PAGINATION_PARAMS and v.isdigit() and k.lower() not in {"start", "offset"}:
            rest = params[:i] + params[i + 1 :]
            key = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(rest), ""))
            return key, int(v)
    return None


def _norm(url: str) -> str:
    parts = urlsplit(url)
    path = parts.path if parts.path.endswith("/") else parts.path + "/"
    return urlunsplit((parts.scheme, parts.netloc.lower(), path, parts.query, ""))


def audit_pagination(crawl: CrawlResult) -> dict[str, Any]:
    """Return ``{"summary": {...}, "findings": [...]}`` for paginated series observed in the crawl."""
    now_iso = utc_now_iso()
    observed: set[str] = set(crawl.pages) | set(crawl.sitemap_urls)
    for edge in crawl.link_graph.edges:
        if edge.is_internal and edge.target_url:
            observed.add(edge.target_url)

    series: dict[str, dict[int, str]] = defaultdict(dict)
    for u in sorted(observed):
        pos = page_position(u)
        if pos and pos[1] >= 1:
            series[pos[0]].setdefault(pos[1], u)
    for key in list(series):
        if 1 not in series[key]:
            for cand in (key, key.rstrip("/")):
                if cand in observed or cand in crawl.pages:
                    series[key][1] = cand
                    break
        if len([n for n in series[key] if n >= 2]) == 0:
            del series[key]

    pages = dict(ok_pages(crawl))
    rel_next_prev = sum(1 for p in pages.values() if p.extracted and p.extracted.pagination_links)
    summary: dict[str, Any] = {
        "series_detected": len(series),
        "paginated_urls_observed": sum(len(v) for v in series.values()),
        "pages_with_rel_next_prev": rel_next_prev,
        "series": [
            {"base": redact_url(k), "pages_observed": sorted(v)[:50]} for k, v in sorted(series.items())[:20]
        ],
        "note": (
            "Google does not use rel=next/prev. What matters: crawlable <a href> links between pages and a "
            "self-referencing canonical on every page."
        ),
    }
    findings: list[dict[str, Any]] = []
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="PAG", seq=seq, observed_at=now_iso, **kw))

    def outlinks(url: str) -> set[str]:
        return {_norm(e.target_url) for e in crawl.link_graph.outbound_internal.get(url, [])}

    for key in sorted(series):
        members = series[key]
        first = members.get(1)
        canon_to_first: list[str] = []
        noindexed: list[str] = []
        missing_next: list[dict[str, Any]] = []
        unreachable: list[str] = []
        for num in sorted(members):
            url = members[num]
            page = pages.get(url)
            if num >= 2 and page is not None:
                canon = (page.html_canonicals or page.http_canonicals or [None])[0]
                if canon and first and _norm(canon) == _norm(first) and _norm(canon) != _norm(url):
                    canon_to_first.append(url)
                if page.indexability == "noindex":
                    noindexed.append(url)
            nxt = members.get(num + 1)
            if page is not None and nxt is not None and _norm(nxt) not in outlinks(url):
                missing_next.append({"page": num, "url": redact_url(url), "next_url": redact_url(nxt)})
            if num >= 2 and crawl.link_graph.inbound_count(url) == 0 and not any(
                _norm(url) in outlinks(src) for src in members.values() if src in pages
            ):
                unreachable.append(url)

        if canon_to_first:
            add(
                category="indexability",
                affected_url=key,
                affected_url_count=len(canon_to_first),
                title="Paginated pages canonicalize to page 1",
                description=(
                    "Pages 2+ point their canonical to the first page. Google may then ignore them, and the "
                    "products or articles linked only from those pages can be missed."
                ),
                evidence_summary=f"{len(canon_to_first)} page(s) in the series with rel=canonical -> page 1.",
                measured_values={"page_1": redact_url(first or key), "urls": [redact_url(u) for u in canon_to_first[:10]]},
                recommendation="Give every page in the series its own self-referencing canonical (page 2 -> page 2).",
                verification_method="Fetch pages 2+ and confirm each canonical references its own URL.",
                source_reference_url=_PAGINATION_REF,
                rule_provenance="official_requirement",
                severity="Medium",
                confidence="Confirmed",
                impact="Medium",
                effort="Low",
            )
        if noindexed:
            add(
                category="indexability",
                affected_url=key,
                affected_url_count=len(noindexed),
                title="Paginated pages are set to noindex",
                description=(
                    "noindex on pages 2+ is allowed, but over time Google may stop following their links, so items "
                    "listed only on deep pages can be discovered less often."
                ),
                evidence_summary=f"{len(noindexed)} page(s) in the series with noindex.",
                measured_values={"urls": [redact_url(u) for u in noindexed[:10]]},
                recommendation=(
                    "Prefer leaving paginated pages indexable with self canonicals. If you keep noindex, make sure "
                    "every item is also linked from somewhere indexable (category, sitemap)."
                ),
                verification_method="Confirm deep items are reachable through indexable pages or the XML sitemap.",
                source_reference_url=_PAGINATION_REF,
                severity="Low",
                confidence="Confirmed",
                impact="Low",
                effort="Low",
            )
        if missing_next:
            add(
                category="internal_linking",
                affected_url=key,
                affected_url_count=len(missing_next),
                title="Paginated pages do not link to the next page",
                description=(
                    "A crawled page in the series has no <a href> link to the next page. Crawlers only follow real "
                    "links; buttons, infinite scroll or rel=next alone are not enough."
                ),
                evidence_summary=f"{len(missing_next)} page(s) without an <a href> link to the next page.",
                measured_values={"gaps": missing_next[:10]},
                recommendation="Add plain <a href> links to the next page (and ideally to page 1 and the previous page).",
                verification_method="Fetch each page's HTML and confirm an <a href> to the next page exists.",
                source_reference_url=_PAGINATION_REF,
                rule_provenance="official_requirement",
                severity="Medium",
                confidence="High",
                impact="Medium",
                effort="Low",
                limitations=["Links added by JavaScript after load are not seen in raw HTML."],
            )
        if unreachable:
            add(
                category="internal_linking",
                affected_url=key,
                affected_url_count=len(unreachable),
                title="Paginated pages cannot be reached through links",
                description=(
                    "These pages of the series were found (for example in the sitemap) but no crawled page links to them."
                ),
                evidence_summary=f"{len(unreachable)} paginated URL(s) with 0 observed inbound internal links.",
                measured_values={"urls": [redact_url(u) for u in unreachable[:10]]},
                recommendation="Link every page of the series from the previous page with a crawlable <a href> link.",
                verification_method="Re-crawl the series and confirm every page has at least one inbound link.",
                source_reference_url=_PAGINATION_REF,
                severity="Low",
                confidence="Medium",
                impact="Medium",
                effort="Low",
                limitations=["Bounded crawl; uncrawled pages may link to these URLs."],
            )

    fragment_sources: list[str] = []
    for url, page in pages.items():
        assert page.extracted is not None
        if any(_FRAGMENT_PAGE.search(link.href or "") for link in page.extracted.links):
            fragment_sources.append(url)
    if fragment_sources:
        add(
            category="crawlability",
            affected_url="sitewide",
            affected_url_count=len(fragment_sources),
            title="Pagination uses URL fragments (#page=2)",
            description="Search engines ignore everything after # in a URL, so fragment-based pages are never crawled separately.",
            evidence_summary=f"{len(fragment_sources)} page(s) with links like #page=N.",
            measured_values={"sample_urls": [redact_url(u) for u in fragment_sources[:10]]},
            recommendation="Use real URLs for each page (?page=2 or /page/2/) instead of # fragments.",
            verification_method="Confirm pagination links point to distinct URLs without fragments.",
            source_reference_url=_PAGINATION_REF,
            rule_provenance="official_requirement",
            severity="Medium",
            confidence="High",
            impact="Medium",
            effort="Medium",
        )

    return {"summary": summary, "findings": findings}
