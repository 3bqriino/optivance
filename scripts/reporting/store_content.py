"""v1.2 "Stores & content" checks bundled for the technical audit, GUI and client reports (stdlib only).

Runs e-commerce SEO, faceted navigation, pagination, image SEO, content freshness and keyword
cannibalization on one crawl and returns their summaries plus all findings.
"""

from __future__ import annotations

from typing import Any, Iterable

from scripts.audits.ecommerce import audit_ecommerce
from scripts.audits.faceted_navigation import audit_faceted_navigation
from scripts.audits.image_seo import audit_images
from scripts.audits.pagination import audit_pagination
from scripts.content.cannibalization import analyze_cannibalization
from scripts.content.freshness import analyze_freshness
from scripts.crawler.crawl_site import CrawlResult

CHECKS = ("ecommerce", "faceted_navigation", "pagination", "images", "freshness", "cannibalization")


def run_store_content_checks(
    crawl: CrawlResult,
    *,
    http_client: Any | None = None,
    sitemap_lastmod: dict[str, str] | None = None,
    image_size_checks: int = 15,
    gsc_rows: Iterable[dict[str, Any]] | None = None,
    gsc_source: str = "user_export",
    only: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Return ``{"<check>": summary..., "findings": [...]}`` for the selected checks (all by default)."""
    wanted = set(only or CHECKS)
    unknown = wanted - set(CHECKS)
    if unknown:
        raise ValueError(f"Unknown check(s) {sorted(unknown)}; expected any of {list(CHECKS)}.")
    out: dict[str, Any] = {}
    findings: list[dict[str, Any]] = []

    if "ecommerce" in wanted:
        res = audit_ecommerce(crawl)
        out["ecommerce"] = res["summary"]
        findings.extend(res["findings"])
    if "faceted_navigation" in wanted:
        res = audit_faceted_navigation(crawl)
        out["faceted_navigation"] = res["summary"]
        findings.extend(res["findings"])
    if "pagination" in wanted:
        res = audit_pagination(crawl)
        out["pagination"] = res["summary"]
        findings.extend(res["findings"])
    if "images" in wanted:
        res = audit_images(crawl, http_client=http_client, max_size_checks=image_size_checks)
        out["images"] = res["summary"]
        findings.extend(res["findings"])
    if "freshness" in wanted:
        res = analyze_freshness(crawl, sitemap_lastmod=sitemap_lastmod)
        out["freshness"] = {**res["summary"], "update_queue": res["update_queue"][:20]}
        findings.extend(res["findings"])
    if "cannibalization" in wanted:
        res = analyze_cannibalization(crawl, gsc_rows=gsc_rows, gsc_source=gsc_source)
        out["cannibalization"] = {**res["summary"], "groups": res["groups"][:20]}
        findings.extend(res["findings"])

    out["findings"] = findings
    return out
