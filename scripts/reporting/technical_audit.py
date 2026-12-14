"""Unified Tier 1 Technical SEO Audit pipeline, deduplication, prioritization, and reporting (stdlib only)."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Any

from scripts.audits.hreflang import audit_hreflang
from scripts.audits.indexability import audit_indexability
from scripts.audits.on_page import audit_on_page
from scripts.audits.structured_data import audit_structured_data
from scripts.core.audit_gate import AuditGate, ExecutionMode
from scripts.core.budgets import BudgetConfig, ExecutionBudget
from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.http_client import DEFAULT_USER_AGENT, SafeHTTPClient
from scripts.core.redaction import redact_data, redact_url
from scripts.core.url_safety import validate_url_syntax
from scripts.crawler.crawl_site import CrawlConfig, CrawlResult, crawl_site
from scripts.discovery.robots_parser import fetch_and_parse_robots
from scripts.discovery.sitemap_index import discover_sitemaps_from_url
from scripts.performance.cwv_evidence import collect_local_performance_observations

_SEVERITY_RANK = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Informational": 4}
_IMPACT_RANK = {"High": 0, "Medium": 1, "Low": 2}
_EFFORT_RANK = {"Low": 0, "Medium": 1, "High": 2}


def _link_graph_findings(crawl: CrawlResult, *, observed_at: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    seq = 0

    for broken in crawl.link_analysis.broken_internal_links:
        seq += 1
        findings.append(
            {
                "schema_version": SCHEMA_VERSION,
                "finding_id": f"OPT-LNK-{seq:04d}",
                "category": "internal_linking",
                "affected_url": redact_url(str(broken["source_url"])),
                "affected_url_count": 1,
                "finding_title": "Internal link points to broken destination",
                "description": (
                    f"Page links internally to {redact_url(str(broken['target_url']))}, "
                    f"which returned HTTP {broken['status_code']}."
                ),
                "evidence": {
                    "summary": f"Internal link target returned HTTP {broken['status_code']}.",
                    "measured_values": {
                        "source_url": redact_url(str(broken["source_url"])),
                        "target_url": redact_url(str(broken["target_url"])),
                        "status_code": broken["status_code"],
                    },
                    "limitations": [],
                },
                "evidence_source": "direct_http",
                "rule_provenance": "industry_practice",
                "source_reference_url": "https://developers.google.com/search/docs/crawling-indexing/links-crawlable",
                "observed_at": observed_at,
                "severity": "Medium",
                "confidence": "Confirmed",
                "impact": "Medium",
                "effort": "Low",
                "risk": "Low",
                "recommendation": "Update or remove the broken internal link so it points to a valid HTTP 200 URL.",
                "verification_method": "Re-crawl source page and verify all internal link targets return HTTP 200.",
                "status": "open",
                "suppression_reason": None,
            }
        )

    for orphan_url in crawl.link_analysis.orphan_candidates:
        seq += 1
        findings.append(
            {
                "schema_version": SCHEMA_VERSION,
                "finding_id": f"OPT-LNK-{seq:04d}",
                "category": "internal_linking",
                "affected_url": redact_url(orphan_url),
                "affected_url_count": 1,
                "finding_title": "Orphan page candidate (no observed inbound internal links)",
                "description": (
                    "This URL was discovered (for example via XML sitemap) but received zero inbound "
                    "internal links within the crawled page set. Labeled 'orphan_candidate' because "
                    "uncrawled pages or external discovery sources may still link to it."
                ),
                "evidence": {
                    "summary": "0 observed inbound internal links within the bounded crawl.",
                    "measured_values": {
                        "label": "orphan_candidate",
                        "inbound_internal_links": 0,
                    },
                    "limitations": [
                        "Bounded crawl scope; completeness across the entire site is not guaranteed."
                    ],
                },
                "evidence_source": "direct_http",
                "rule_provenance": "industry_practice",
                "source_reference_url": "https://developers.google.com/search/docs/crawling-indexing/links-crawlable",
                "observed_at": observed_at,
                "severity": "Low",
                "confidence": "Medium",
                "impact": "Medium",
                "effort": "Low",
                "risk": "Low",
                "recommendation": "Add relevant contextual internal links to this page if it should be discoverable, or remove it from sitemaps if obsolete.",
                "verification_method": "Re-crawl linking hub pages and confirm inbound_internal_links >= 1.",
                "status": "open",
                "suppression_reason": None,
            }
        )

    return findings


def deduplicate_and_prioritize_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deterministically deduplicate findings by (category, affected_url, finding_title) and prioritize."""
    seen: set[tuple[str, str, str]] = set()
    unique: list[dict[str, Any]] = []
    for item in findings:
        key = (
            str(item.get("category", "")),
            str(item.get("affected_url", "")),
            str(item.get("finding_title", "")),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(dict(item))

    unique.sort(
        key=lambda f: (
            _SEVERITY_RANK.get(str(f.get("severity")), 99),
            _IMPACT_RANK.get(str(f.get("impact")), 99),
            _EFFORT_RANK.get(str(f.get("effort")), 99),
            str(f.get("category", "")),
            str(f.get("affected_url", "")),
            str(f.get("finding_title", "")),
        )
    )

    for idx, item in enumerate(unique, start=1):
        item["finding_id"] = f"OPT-TECH-{idx:04d}"

    return unique


@dataclass(frozen=True)
class TechnicalAuditReport:
    """Complete Tier 1 Technical SEO Audit output validated through AuditGate."""

    website_profile: dict[str, Any]
    url_inventory: list[dict[str, Any]]
    findings: list[dict[str, Any]]
    rejected_findings: list[dict[str, Any]]
    robots_summary: dict[str, Any]
    sitemap_summary: dict[str, Any]
    link_graph_summary: dict[str, Any]
    structured_data_entities: list[dict[str, Any]]
    performance_evidence: dict[str, Any]
    crawl_metadata: dict[str, Any]
    execution_mode: str

    def to_dict(self) -> dict[str, Any]:
        return redact_data(
            {
                "execution_mode": self.execution_mode,
                "website_profile": self.website_profile,
                "crawl_metadata": self.crawl_metadata,
                "robots_summary": self.robots_summary,
                "sitemap_summary": self.sitemap_summary,
                "link_graph_summary": self.link_graph_summary,
                "structured_data_entities": self.structured_data_entities,
                "performance_evidence": self.performance_evidence,
                "url_inventory": self.url_inventory,
                "findings": self.findings,
                "rejected_findings_count": len(self.rejected_findings),
            }
        )


def run_technical_audit(
    target_url: str,
    *,
    http_client: SafeHTTPClient | None = None,
    max_pages: int = 50,
    max_depth: int = 3,
    scope_policy: str = "same_origin",
    sitemap_urls: list[str] | None = None,
    user_agent: str = DEFAULT_USER_AGENT,
    allow_local_targets: bool = False,
    local_targets_env: str | None = None,
    max_requests: int = 100,
    max_execution_seconds: float = 120.0,
) -> TechnicalAuditReport:
    """Execute a complete, bounded, zero-dependency Tier 1 Technical SEO audit."""
    parsed_target = validate_url_syntax(target_url)
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")

    if http_client is None:
        budget = ExecutionBudget(
            BudgetConfig(
                max_requests=max_requests,
                max_requests_per_host=max_requests,
                max_execution_seconds=max_execution_seconds,
            )
        )
        client = SafeHTTPClient(
            user_agent=user_agent,
            budget=budget,
            allow_local_targets=allow_local_targets,
            local_targets_env=local_targets_env,
        )
    else:
        client = http_client

    # 1. Fetch & parse RFC 9309 robots.txt
    robots_res = fetch_and_parse_robots(target_url, http_client=client)

    # 2. Discover sitemaps from robots.txt + explicit user-supplied sitemaps
    seed_sitemaps: list[str] = list(robots_res.parser.sitemaps)
    for sm in sitemap_urls or []:
        if sm not in seed_sitemaps:
            seed_sitemaps.append(sm)

    sm_res = discover_sitemaps_from_url(seed_sitemaps, http_client=client) if seed_sitemaps else None
    discovered_sm_urls = [e.loc for e in sm_res.entries] if sm_res else []
    sm_hreflangs: dict[str, list[tuple[str, str]]] = {}
    if sm_res:
        for entry in sm_res.entries:
            if entry.hreflang_alternates:
                sm_hreflangs[entry.loc] = list(entry.hreflang_alternates)

    # 3. Run bounded BFS crawl
    crawl = crawl_site(
        target_url,
        http_client=client,
        config=CrawlConfig(
            max_pages=max_pages,
            max_depth=max_depth,
            scope_policy=scope_policy,
            respect_robots_txt=True,
            user_agent=user_agent,
        ),
        sitemap_urls=discovered_sm_urls,
        sitemap_hreflangs=sm_hreflangs,
        robots_override=robots_res.parser,
    )

    # 4. Run all technical SEO audit modules
    raw_findings: list[dict[str, Any]] = []
    raw_findings.extend(audit_indexability(crawl))
    raw_findings.extend(audit_on_page(crawl))
    sd_result = audit_structured_data(crawl)
    raw_findings.extend(sd_result.findings)
    raw_findings.extend(audit_hreflang(crawl))
    raw_findings.extend(_link_graph_findings(crawl, observed_at=now_iso))

    # 5. Deduplicate, prioritize, and gate every finding through Phase 3 AuditGate
    prioritized = deduplicate_and_prioritize_findings(raw_findings)
    gate = AuditGate(default_mode=ExecutionMode.DISCOVERY)
    accepted_findings: list[dict[str, Any]] = []
    rejected_findings: list[dict[str, Any]] = []
    for finding in prioritized:
        decision = gate.evaluate_finding(finding, execution_mode=ExecutionMode.DISCOVERY)
        if decision.allowed:
            accepted_findings.append(finding)
        else:
            rejected_findings.append({"finding": finding, "violations": list(decision.violations)})

    # 6. Collect Tier 1 local performance observations (no fabricated CWV)
    perf_bundle = collect_local_performance_observations(crawl)

    # 7. Build WebsiteProfile contract
    languages = sorted(
        {
            p.extracted.html_lang
            for p in crawl.pages.values()
            if p.extracted is not None and p.extracted.html_lang
        }
    )
    website_profile: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "website_url": parsed_target.normalized_url,
        "canonical_host": parsed_target.hostname,
        "website_type": "unknown",
        "rendering_model": "unknown",
        "sitemap_locations": list(sm_res.fetched_sitemaps) if sm_res else [],
        "robots_txt_url": robots_res.robots_url,
        "known_integrations": [
            {"provider": "gsc_api", "status": "unconfigured", "access_level": "unknown"},
            {"provider": "psi_crux_api", "status": "unconfigured", "access_level": "unknown"},
            {"provider": "playwright", "status": "unavailable", "access_level": "read_only"},
        ],
        "observed_at": now_iso,
    }
    if languages:
        website_profile["primary_language"] = languages[0]
        if len(languages) > 1:
            website_profile["additional_languages"] = languages[1:]

    return TechnicalAuditReport(
        website_profile=website_profile,
        url_inventory=crawl.inventory_records,
        findings=accepted_findings,
        rejected_findings=rejected_findings,
        robots_summary={
            "robots_url": robots_res.robots_url,
            "redirect_count": robots_res.redirect_count,
            **robots_res.parser.to_metadata(),
        },
        sitemap_summary={
            "seed_sitemaps": seed_sitemaps,
            "fetched_sitemaps": list(sm_res.fetched_sitemaps) if sm_res else [],
            "discovered_url_count": len(discovered_sm_urls),
            "failed_sitemaps": list(sm_res.failed_sitemaps) if sm_res else [],
            "warnings": list(sm_res.warnings) if sm_res else [],
        },
        link_graph_summary={
            "total_edges": crawl.link_analysis.total_edges,
            "internal_edges": crawl.link_analysis.internal_edges,
            "external_edges": crawl.link_analysis.external_edges,
            "broken_internal_links_count": len(crawl.link_analysis.broken_internal_links),
            "redirecting_internal_links_count": len(crawl.link_analysis.redirecting_internal_links),
            "orphan_candidates": list(crawl.link_analysis.orphan_candidates),
            "deep_pages": list(crawl.link_analysis.deep_pages),
        },
        structured_data_entities=[
            {
                "url": redact_url(e.url),
                "format": e.format,
                "schema_type": e.schema_type,
                "json_syntax_valid": e.json_syntax_valid,
                "jsonld_structure_valid": e.jsonld_structure_valid,
                "schema_org_context": e.schema_org_context,
                "rich_result_eligibility": e.rich_result_eligibility,
                "rich_result_display": e.rich_result_display,
                "missing_properties": list(e.missing_properties),
            }
            for e in sd_result.entities
        ],
        performance_evidence=perf_bundle.to_dict(),
        crawl_metadata={
            "seed_url": redact_url(crawl.seed_url),
            "pages_processed": len(crawl.pages),
            "inventory_urls": len(crawl.inventory_records),
            "stopped_reason": crawl.stopped_reason,
            "warnings": list(crawl.warnings),
            "budget_snapshot": client.budget.snapshot() if client.budget is not None else None,
        },
        execution_mode=ExecutionMode.DISCOVERY.value,
    )


def render_markdown_report(report: TechnicalAuditReport) -> str:
    """Render a clean, human-readable Markdown summary of a ``TechnicalAuditReport``."""
    data = report.to_dict()
    profile = data["website_profile"]
    meta = data["crawl_metadata"]
    robots = data["robots_summary"]
    sitemaps = data["sitemap_summary"]
    links = data["link_graph_summary"]
    perf = data["performance_evidence"]
    findings = data["findings"]

    lines = [
        f"# Optivance Technical SEO Audit Report",
        "",
        f"- **Target URL:** `{profile['website_url']}`",
        f"- **Execution Mode:** `{data['execution_mode']}` (Read-Only)",
        f"- **Observed At:** `{profile['observed_at']}`",
        f"- **Pages Processed:** `{meta['pages_processed']}` (Inventory URLs: `{meta['inventory_urls']}`, Stopped: `{meta['stopped_reason']}`)",
        f"- **Robots.txt Status:** `{robots['fetch_status']}` (HTTP `{robots['http_status']}`)",
        f"- **Sitemaps Fetched:** `{len(sitemaps['fetched_sitemaps'])}` (`{sitemaps['discovered_url_count']}` URLs discovered)",
        f"- **Internal Links:** `{links['internal_edges']}` (Broken: `{links['broken_internal_links_count']}`, Orphan Candidates: `{len(links['orphan_candidates'])}`)",
        f"- **Field Core Web Vitals:** `{'Available' if perf['field_cwv_available'] else 'Unavailable (no CrUX/PSI provider configured)'}`",
        "",
        f"## Prioritized Findings ({len(findings)})",
        "",
    ]

    if not findings:
        lines.append("No technical SEO findings were detected within the bounded crawl scope.")
    else:
        lines.append("| ID | Severity | Confidence | Category | Affected URL | Title |")
        lines.append("|---|---|---|---|---|---|")
        for f in findings:
            lines.append(
                f"| `{f['finding_id']}` | {f['severity']} | {f['confidence']} | "
                f"`{f['category']}` | `{f['affected_url']}` | {f['finding_title']} |"
            )

    lines.append("")
    lines.append("## Evidence & Honesty Notes")
    lines.append("")
    lines.append("- Tier 1 deterministic audit (Python standard library only; zero paid APIs).")
    lines.append("- Local HTTP/HTML performance observations are NOT substitutes for CrUX field Core Web Vitals.")
    lines.append("- Google Search Console indexing verdicts and rich-result display are unverified without first-party integrations.")
    return "\n".join(lines) + "\n"
