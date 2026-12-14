"""Indexability and canonicalization technical SEO audit (stdlib only).

Enforces:
- Strict crawlability vs. indexability separation (ADR-004).
- Detection of noindex-in-sitemap, redirected-in-sitemap, canonicalized-elsewhere-in-sitemap,
  multiple canonical declarations, HTML vs. HTTP Link canonical conflicts, canonical loops,
  and canonical pointing to non-200 targets.
- Never fabricates Google indexing verdicts or claims a canonical tag guarantees Google's
  selected canonical.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.errors import URLValidationError
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult
from scripts.discovery.url_discovery import normalize_url

_CANONICAL_REF = "https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls"
_ROBOTS_META_REF = "https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag"
_SITEMAP_REF = "https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap"


def _make_finding(
    *,
    seq: int,
    category: str,
    affected_url: str,
    title: str,
    description: str,
    evidence_summary: str,
    measured_values: dict[str, Any],
    limitations: list[str],
    evidence_source: str,
    rule_provenance: str,
    source_reference_url: str,
    severity: str,
    confidence: str,
    impact: str,
    effort: str,
    risk: str,
    recommendation: str,
    verification_method: str,
    observed_at: str,
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "finding_id": f"OPT-IDX-{seq:04d}",
        "category": category,
        "affected_url": redact_url(affected_url) if affected_url != "sitewide" else "sitewide",
        "affected_url_count": 1,
        "finding_title": title[:160],
        "description": description,
        "evidence": {
            "summary": evidence_summary,
            "measured_values": measured_values,
            "limitations": limitations,
        },
        "evidence_source": evidence_source,
        "rule_provenance": rule_provenance,
        "source_reference_url": source_reference_url,
        "observed_at": observed_at,
        "severity": severity,
        "confidence": confidence,
        "impact": impact,
        "effort": effort,
        "risk": risk,
        "recommendation": recommendation,
        "verification_method": verification_method,
        "status": "open",
        "suppression_reason": None,
    }


def _safe_norm(url: str) -> str:
    try:
        return normalize_url(url)
    except URLValidationError:
        return url


def audit_indexability(crawl: CrawlResult) -> list[dict[str, Any]]:
    """Run indexability and canonicalization checks over a ``CrawlResult``."""
    findings: list[dict[str, Any]] = []
    seq = 0
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
    default_limitation = (
        "Observed via direct HTTP/HTML inspection; Google Search Console URL Inspection "
        "is not configured, so actual search-engine selected canonical and index state are unverified."
    )

    # Pre-compute normalized declared canonical map for loop & target-status detection
    canonical_map: dict[str, str] = {}
    for url, page in crawl.pages.items():
        all_canons = page.html_canonicals + page.http_canonicals
        if all_canons:
            canonical_map[url] = _safe_norm(all_canons[0])

    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        obs = page.observed_at or now_iso
        in_sitemap = url in crawl.sitemap_urls

        # 1. Multiple HTML canonical declarations
        unique_html_canons = list(dict.fromkeys(_safe_norm(c) for c in page.html_canonicals))
        if len(page.html_canonicals) > 1:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    category="indexability",
                    affected_url=url,
                    title="Multiple HTML rel=canonical link elements declared",
                    description=(
                        f"The page declares {len(page.html_canonicals)} HTML rel='canonical' link elements. "
                        "Search engines may ignore conflicting canonical signals when multiple tags are present."
                    ),
                    evidence_summary=f"Found {len(page.html_canonicals)} HTML canonical tags.",
                    measured_values={
                        "canonical_status": "canonical_conflict",
                        "html_canonicals": [redact_url(c) for c in page.html_canonicals],
                    },
                    limitations=[default_limitation],
                    evidence_source="direct_http",
                    rule_provenance="official_requirement",
                    source_reference_url=_CANONICAL_REF,
                    severity="High",
                    confidence="Confirmed",
                    impact="High",
                    effort="Low",
                    risk="Medium",
                    recommendation="Emit exactly one consistent rel='canonical' link element per HTML document.",
                    verification_method="Fetch HTML and verify exactly one <link rel='canonical'> element exists.",
                    observed_at=obs,
                )
            )

        # 2. Conflict between HTML canonical and HTTP Link canonical header
        unique_http_canons = list(dict.fromkeys(_safe_norm(c) for c in page.http_canonicals))
        if unique_html_canons and unique_http_canons and unique_html_canons[0] != unique_http_canons[0]:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    category="indexability",
                    affected_url=url,
                    title="Conflicting HTML and HTTP Link rel=canonical declarations",
                    description=(
                        "The HTML <link rel='canonical'> target differs from the HTTP Link header "
                        "rel='canonical' target, creating an ambiguous canonical signal."
                    ),
                    evidence_summary=(
                        f"HTML canonical ({redact_url(unique_html_canons[0])}) conflicts with "
                        f"HTTP Link canonical ({redact_url(unique_http_canons[0])})."
                    ),
                    measured_values={
                        "canonical_status": "canonical_conflict",
                        "html_canonical": redact_url(unique_html_canons[0]),
                        "http_canonical": redact_url(unique_http_canons[0]),
                    },
                    limitations=[default_limitation],
                    evidence_source="direct_http",
                    rule_provenance="official_requirement",
                    source_reference_url=_CANONICAL_REF,
                    severity="High",
                    confidence="Confirmed",
                    impact="High",
                    effort="Low",
                    risk="Medium",
                    recommendation="Align HTML and HTTP Link canonical declarations to point to the same preferred URL.",
                    verification_method="Inspect both HTTP response Link header and HTML <link rel='canonical'> tag.",
                    observed_at=obs,
                )
            )

        # 3. Canonical target non-200 or canonical loop
        declared_canon = canonical_map.get(url)
        if declared_canon:
            # Check loop (A -> B -> ... -> A where B != A)
            visited_chain = [url]
            cursor = declared_canon
            loop_found = False
            while cursor and cursor != visited_chain[-1] and len(visited_chain) <= 10:
                if cursor in visited_chain:
                    loop_found = True
                    visited_chain.append(cursor)
                    break
                visited_chain.append(cursor)
                cursor = canonical_map.get(cursor)
            if loop_found:
                seq += 1
                findings.append(
                    _make_finding(
                        seq=seq,
                        category="indexability",
                        affected_url=url,
                        title="Canonical loop detected across crawled pages",
                        description=(
                            "Following declared rel='canonical' URLs forms a cycle, leaving no unambiguous "
                            "preferred canonical URL."
                        ),
                        evidence_summary=f"Canonical loop detected: {' -> '.join(redact_url(u) for u in visited_chain)}.",
                        measured_values={
                            "canonical_status": "canonical_conflict",
                            "canonical_loop": [redact_url(u) for u in visited_chain],
                        },
                        limitations=[default_limitation],
                        evidence_source="direct_http",
                        rule_provenance="official_requirement",
                        source_reference_url=_CANONICAL_REF,
                        severity="High",
                        confidence="Confirmed",
                        impact="High",
                        effort="Medium",
                        risk="High",
                        recommendation="Break the canonical cycle so every duplicate page points to a single self-canonical URL.",
                        verification_method="Crawl all pages in the chain and confirm the canonical target is self-referencing.",
                        observed_at=obs,
                    )
                )

            # Check canonical target status if crawled
            target_page = crawl.pages.get(declared_canon)
            if target_page is not None and target_page.http_status is not None and target_page.http_status != 200:
                seq += 1
                findings.append(
                    _make_finding(
                        seq=seq,
                        category="indexability",
                        affected_url=url,
                        title="Declared canonical target returns non-200 HTTP status",
                        description=(
                            f"The declared canonical target returned HTTP {target_page.http_status}. "
                            "Canonical URLs should resolve cleanly with HTTP 200."
                        ),
                        evidence_summary=(
                            f"Declared canonical {redact_url(declared_canon)} returned HTTP {target_page.http_status}."
                        ),
                        measured_values={
                            "canonical_status": "canonical_conflict",
                            "declared_canonical": redact_url(declared_canon),
                            "target_http_status": target_page.http_status,
                        },
                        limitations=[default_limitation],
                        evidence_source="direct_http",
                        rule_provenance="official_requirement",
                        source_reference_url=_CANONICAL_REF,
                        severity="High",
                        confidence="Confirmed",
                        impact="High",
                        effort="Low",
                        risk="Medium",
                        recommendation="Update rel='canonical' to point to a valid HTTP 200 indexable URL.",
                        verification_method="Fetch the declared canonical URL and verify HTTP 200 status.",
                        observed_at=obs,
                    )
                )

        # 4. Sitemap contradictions (noindex, redirected, canonicalized_elsewhere, non-200)
        if in_sitemap:
            if page.indexability == "noindex":
                seq += 1
                findings.append(
                    _make_finding(
                        seq=seq,
                        category="indexability",
                        affected_url=url,
                        title="Noindex URL is included in XML sitemap",
                        description=(
                            "This URL is listed in an XML sitemap while also serving a noindex directive "
                            "(meta robots or X-Robots-Tag), sending contradictory indexing signals."
                        ),
                        evidence_summary="URL appears in sitemap and carries a noindex directive.",
                        measured_values={
                            "in_sitemap": True,
                            "indexability": page.indexability,
                            "meta_robots": page.meta_robots,
                            "x_robots_tag": page.x_robots_tag,
                        },
                        limitations=[default_limitation],
                        evidence_source="direct_http",
                        rule_provenance="official_requirement",
                        source_reference_url=_ROBOTS_META_REF,
                        severity="High",
                        confidence="Confirmed",
                        impact="High",
                        effort="Low",
                        risk="Medium",
                        recommendation="Remove noindex URLs from XML sitemaps, or remove the noindex directive if the page should be indexed.",
                        verification_method="Re-fetch sitemap and target URL to confirm sitemap contains only indexable canonical URLs.",
                        observed_at=obs,
                    )
                )
            elif page.crawlability == "redirected":
                seq += 1
                findings.append(
                    _make_finding(
                        seq=seq,
                        category="indexability",
                        affected_url=url,
                        title="Redirecting URL is included in XML sitemap",
                        description=(
                            "This sitemap URL redirects to another destination. Sitemaps should list final "
                            "canonical HTTP 200 URLs rather than redirect hops."
                        ),
                        evidence_summary=f"Sitemap URL redirected ({page.redirect_status_codes}) to {redact_url(page.final_url)}.",
                        measured_values={
                            "in_sitemap": True,
                            "redirect_status_codes": page.redirect_status_codes,
                            "final_url": redact_url(page.final_url),
                        },
                        limitations=[default_limitation],
                        evidence_source="xml_sitemap",
                        rule_provenance="official_requirement",
                        source_reference_url=_SITEMAP_REF,
                        severity="Medium",
                        confidence="Confirmed",
                        impact="Medium",
                        effort="Low",
                        risk="Low",
                        recommendation="Replace the redirecting URL in the XML sitemap with its final canonical HTTP 200 URL.",
                        verification_method="Fetch sitemap and verify listed URLs return HTTP 200 without redirects.",
                        observed_at=obs,
                    )
                )
            elif page.indexability == "canonicalized_elsewhere":
                seq += 1
                findings.append(
                    _make_finding(
                        seq=seq,
                        category="indexability",
                        affected_url=url,
                        title="Sitemap URL declares canonical pointing to a different URL",
                        description=(
                            "The XML sitemap lists this URL, but the page declares a rel='canonical' pointing "
                            "to a different URL, creating a contradiction between sitemap and canonical signals."
                        ),
                        evidence_summary=f"Sitemap URL declares canonical {redact_url(declared_canon or '')}.",
                        measured_values={
                            "in_sitemap": True,
                            "canonical_status": "canonicalized_elsewhere",
                            "declared_canonical": redact_url(declared_canon or ""),
                        },
                        limitations=[default_limitation],
                        evidence_source="direct_http",
                        rule_provenance="official_requirement",
                        source_reference_url=_CANONICAL_REF,
                        severity="Medium",
                        confidence="Confirmed",
                        impact="Medium",
                        effort="Low",
                        risk="Medium",
                        recommendation="List only preferred canonical URLs in XML sitemaps and align canonical tags.",
                        verification_method="Verify every sitemap URL is self-canonical.",
                        observed_at=obs,
                    )
                )
            elif page.crawlability == "blocked_by_robots":
                seq += 1
                findings.append(
                    _make_finding(
                        seq=seq,
                        category="crawlability",
                        affected_url=url,
                        title="Robots.txt-blocked URL is listed in XML sitemap",
                        description=(
                            "This URL is listed in an XML sitemap but disallowed by robots.txt. "
                            "Per RFC 9309, Optivance cannot crawl the page and records its indexability as 'unknown'."
                        ),
                        evidence_summary=f"URL in sitemap is disallowed by robots.txt ({page.robots_reason}).",
                        measured_values={
                            "in_sitemap": True,
                            "crawlability": "blocked_by_robots",
                            "indexability": "unknown",
                            "robots_reason": page.robots_reason,
                        },
                        limitations=[
                            "Indexability cannot be determined from crawl data for robots-blocked URLs (ADR-004); "
                            "GSC URL Inspection is required to check whether the URL is indexed."
                        ],
                        evidence_source="robots_txt",
                        rule_provenance="official_requirement",
                        source_reference_url=_SITEMAP_REF,
                        severity="High",
                        confidence="Confirmed",
                        impact="High",
                        effort="Low",
                        risk="High",
                        recommendation="Either remove the URL from XML sitemaps or allow crawling in robots.txt if it should be crawled.",
                        verification_method="Re-evaluate robots.txt rules and inspect XML sitemap contents.",
                        observed_at=obs,
                    )
                )

        # 5. Broken (4xx/5xx) crawled internal URLs
        if page.http_status is not None and page.http_status >= 400:
            seq += 1
            sev = "Critical" if page.http_status >= 500 else "High"
            findings.append(
                _make_finding(
                    seq=seq,
                    category="technical_seo",
                    affected_url=url,
                    title=f"Crawled URL returned HTTP {page.http_status} error status",
                    description=(
                        f"Direct HTTP fetch returned status {page.http_status}. Error pages cannot be indexed "
                        "and degrade crawl efficiency and user experience."
                    ),
                    evidence_summary=f"Direct HTTP GET returned status {page.http_status}.",
                    measured_values={
                        "http_status": page.http_status,
                        "in_sitemap": in_sitemap,
                        "inbound_internal_links": crawl.link_graph.inbound_count(url),
                    },
                    limitations=[],
                    evidence_source="direct_http",
                    rule_provenance="official_requirement",
                    source_reference_url="https://developers.google.com/search/docs/crawling-indexing/http-network-errors",
                    severity=sev,
                    confidence="Confirmed",
                    impact="High",
                    effort="Medium",
                    risk="Low",
                    recommendation="Restore the page, implement an appropriate 301 redirect to a relevant live page, or remove broken internal links and sitemap references.",
                    verification_method="Re-fetch the URL and confirm HTTP 200 or intended permanent redirect/removal of links.",
                    observed_at=obs,
                )
            )

    # 6. F2 — Aggregated site-level recommendation for indexable HTTP 200 pages missing canonical
    missing_canonical_urls: list[str] = []
    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.indexability != "indexable":
            continue
        has_html_canon = bool(page.extracted and page.extracted.canonical_urls)
        has_http_canon = bool(page.http_canonicals)
        if not has_html_canon and not has_http_canon:
            missing_canonical_urls.append(url)

    if missing_canonical_urls:
        seq += 1
        findings.append(
            _make_finding(
                seq=seq,
                category="indexability",
                affected_url="sitewide",
                title="Indexable pages missing self-referencing canonical declaration",
                description=(
                    f"{len(missing_canonical_urls)} crawled indexable HTTP 200 page(s) declare neither an HTML "
                    "<link rel='canonical'> nor an HTTP Link canonical header. Missing a canonical tag is not "
                    "automatic proof of duplicate content, but explicit self-referencing canonicals help "
                    "consolidate parameter or protocol variants."
                ),
                evidence_summary=(
                    f"{len(missing_canonical_urls)} indexable HTTP 200 page(s) lack HTML and HTTP canonical declarations."
                ),
                measured_values={
                    "missing_canonical_count": len(missing_canonical_urls),
                    "sample_urls": [redact_url(u) for u in missing_canonical_urls[:20]],
                },
                limitations=[default_limitation],
                evidence_source="direct_http",
                rule_provenance="industry_practice",
                source_reference_url=_CANONICAL_REF,
                severity="Informational",
                confidence="Confirmed",
                impact="Low",
                effort="Low",
                risk="Low",
                recommendation="Add explicit self-referencing rel='canonical' declarations on indexable HTTP 200 pages.",
                verification_method="Re-crawl sample pages and confirm each indexable HTTP 200 page declares a self-canonical.",
                observed_at=now_iso,
            )
        )
        findings[-1]["affected_url_count"] = len(missing_canonical_urls)

    return findings
