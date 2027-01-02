"""Shared helpers for v1.2 audit modules: finding construction and page-level schema access (stdlib only)."""

from __future__ import annotations

import datetime as _dt
import json
from typing import Any, Iterator

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult, is_redirect_alias


def utc_now_iso() -> str:
    return _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def make_finding(
    *,
    prefix: str,
    seq: int,
    category: str,
    affected_url: str,
    title: str,
    description: str,
    evidence_summary: str,
    measured_values: dict[str, Any],
    recommendation: str,
    verification_method: str,
    observed_at: str,
    source_reference_url: str,
    severity: str = "Low",
    confidence: str = "Medium",
    impact: str = "Medium",
    effort: str = "Low",
    risk: str = "Low",
    rule_provenance: str = "industry_practice",
    evidence_source: str = "direct_http",
    affected_url_count: int = 1,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    """Build a ``schemas/finding.schema.json``-compliant finding."""
    return {
        "schema_version": SCHEMA_VERSION,
        "finding_id": f"OPT-{prefix}-{seq:04d}",
        "category": category,
        "affected_url": "sitewide" if affected_url == "sitewide" else redact_url(affected_url),
        "affected_url_count": max(1, int(affected_url_count)),
        "finding_title": title[:160],
        "description": description,
        "evidence": {
            "summary": evidence_summary,
            "measured_values": measured_values,
            "limitations": list(limitations or []),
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


def ok_pages(crawl: CrawlResult) -> Iterator[tuple[str, CrawledPage]]:
    """Yield (url, page) for HTTP 200 pages with parsed HTML, in deterministic order, without redirect sources."""
    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status == 200 and page.extracted is not None and not is_redirect_alias(crawl, url):
            yield url, page


def _type_names(node: dict[str, Any]) -> list[str]:
    t = node.get("@type")
    vals = t if isinstance(t, list) else [t]
    return [v.strip().rsplit("/", 1)[-1] for v in vals if isinstance(v, str) and v.strip()]


def jsonld_nodes(page: CrawledPage) -> list[dict[str, Any]]:
    """Every typed JSON-LD node on the page (top level, @graph and nested), syntax errors skipped."""
    out: list[dict[str, Any]] = []
    ext = page.extracted
    if ext is None:
        return out

    def walk(node: Any, depth: int) -> None:
        if depth > 8:
            return
        if isinstance(node, dict):
            if node.get("@type") is not None:
                out.append(node)
            for k, v in node.items():
                if k != "@context":
                    walk(v, depth + 1)
        elif isinstance(node, list):
            for v in node:
                walk(v, depth + 1)

    for block in ext.json_ld_blocks:
        try:
            walk(json.loads(block), 0)
        except (ValueError, TypeError, RecursionError):
            continue
    return out


def nodes_of_type(page: CrawledPage, *type_names: str) -> list[dict[str, Any]]:
    wanted = {t.lower() for t in type_names}
    return [n for n in jsonld_nodes(page) if any(t.lower() in wanted for t in _type_names(n))]


def microdata_of_type(page: CrawledPage, *type_names: str) -> list[dict[str, list[str]]]:
    ext = page.extracted
    if ext is None:
        return []
    wanted = {t.lower() for t in type_names}
    out = []
    for item in ext.microdata_items:
        if item.itemtype and item.itemtype.rstrip("/").rsplit("/", 1)[-1].lower() in wanted:
            out.append(item.properties)
    return out


def first_str(value: Any) -> str | None:
    """First non-empty scalar string from a JSON-LD value (string, number, list or {"@value"/"name"})."""
    if isinstance(value, list):
        for v in value:
            got = first_str(v)
            if got:
                return got
        return None
    if isinstance(value, dict):
        for key in ("@value", "name", "@id", "url"):
            if key in value:
                return first_str(value[key])
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None
