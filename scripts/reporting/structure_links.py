"""v1.3 "Structure & links" checks bundled for the technical audit, GUI and client reports (stdlib only).

Runs internal link suggestions, the schema generator, the topical authority map, crawl budget,
E-E-A-T evidence and content quality on one crawl.
"""

from __future__ import annotations

from typing import Any, Iterable

from scripts.audits.crawl_budget import audit_crawl_budget
from scripts.audits.internal_links import suggest_internal_links
from scripts.audits.schema_generator import generate_schema
from scripts.content.content_quality import analyze_content_quality
from scripts.content.eeat import analyze_eeat
from scripts.content.topical_authority import build_topic_map
from scripts.crawler.crawl_site import CrawlResult

CHECKS = ("internal_links", "schema", "topical_authority", "crawl_budget", "eeat", "content_quality")


def run_structure_checks(
    crawl: CrawlResult,
    *,
    log_summary: dict[str, Any] | None = None,
    only: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Return ``{"<check>": {...}, "findings": [...]}`` for the selected checks (all by default)."""
    wanted = set(only or CHECKS)
    unknown = wanted - set(CHECKS)
    if unknown:
        raise ValueError(f"Unknown check(s) {sorted(unknown)}; expected any of {list(CHECKS)}.")
    out: dict[str, Any] = {}
    findings: list[dict[str, Any]] = []
    if "internal_links" in wanted:
        res = suggest_internal_links(crawl)
        out["internal_links"] = {**res["summary"], "links": res["suggestions"]}
        findings.extend(res["findings"])
    if "schema" in wanted:
        out["schema"] = generate_schema(crawl)
    if "topical_authority" in wanted:
        res = build_topic_map(crawl)
        out["topical_authority"] = {**res["summary"], "map": res["topics"]}
        findings.extend(res["findings"])
    if "crawl_budget" in wanted:
        res = audit_crawl_budget(crawl, log_summary=log_summary)
        out["crawl_budget"] = res["summary"]
        findings.extend(res["findings"])
    if "eeat" in wanted:
        res = analyze_eeat(crawl)
        out["eeat"] = {**res["summary"], "articles": res["articles"]}
        findings.extend(res["findings"])
    if "content_quality" in wanted:
        res = analyze_content_quality(crawl)
        out["content_quality"] = res["summary"]
        findings.extend(res["findings"])
    out["findings"] = findings
    return out
