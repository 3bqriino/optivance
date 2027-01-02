"""Unified Tier 1 Technical SEO Audit pipeline, deduplication, prioritization, and reporting (stdlib only)."""

from __future__ import annotations

import datetime as _dt
import os
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from scripts.ai_visibility.answer_readiness import evaluate_answer_readiness
from scripts.audits.hreflang import audit_hreflang, is_valid_hreflang_code
from scripts.audits.indexability import audit_indexability
from scripts.audits.on_page import audit_on_page
from scripts.audits.structured_data import audit_structured_data
from scripts.core.audit_gate import AuditGate, ExecutionMode
from scripts.core.budgets import BudgetConfig, ExecutionBudget
from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.errors import SiteNotReadError
from scripts.core.http_client import DEFAULT_USER_AGENT, SafeHTTPClient
from scripts.core.redaction import redact_data, redact_url
from scripts.core.url_safety import build_scoped_local_target, validate_url_syntax
from scripts.crawler.crawl_site import CrawlConfig, CrawlResult, crawl_site, is_redirect_alias, unread_site_reason
from scripts.discovery.robots_parser import fetch_and_parse_robots
from scripts.discovery.sitemap_index import discover_sitemaps_from_url
from scripts.performance.cwv_evidence import collect_local_performance_observations
from scripts.reporting.store_content import run_store_content_checks
from scripts.reporting.structure_links import run_structure_checks
from scripts.search.keyword_research import detect_query_language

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

    orphan_candidates = list(crawl.link_analysis.orphan_candidates)
    # Phase D — Aggregate unverified orphan candidates when bounded crawl coverage is incomplete
    crawl_incomplete = (
        crawl.stopped_reason != "queue_exhausted"
        or len(crawl.pages) < len(crawl.inventory_records)
        or any(u not in crawl.pages for u in orphan_candidates)
    )
    if orphan_candidates and crawl_incomplete:
        seq += 1
        findings.append(
            {
                "schema_version": SCHEMA_VERSION,
                "finding_id": f"OPT-LNK-{seq:04d}",
                "category": "internal_linking",
                "affected_url": "sitewide",
                "affected_url_count": len(orphan_candidates),
                "finding_title": (
                    f"Bounded crawl incomplete: {len(orphan_candidates)} unverified orphan page candidate(s) aggregated"
                ),
                "description": (
                    f"{len(orphan_candidates)} discovered URL(s) had zero observed inbound internal links within "
                    f"the bounded crawl ({len(crawl.pages)} pages processed out of {len(crawl.inventory_records)} "
                    f"inventory URLs; stopped_reason={crawl.stopped_reason!r}). Aggregated into a single summary "
                    "finding because uncrawled pages may still link to these URLs."
                ),
                "evidence": {
                    "summary": (
                        f"{len(orphan_candidates)} unverified orphan_candidate URL(s) aggregated due to incomplete "
                        f"crawl coverage ({len(crawl.pages)}/{len(crawl.inventory_records)} URLs crawled)."
                    ),
                    "measured_values": {
                        "label": "unverified_orphan_candidates_summary",
                        "orphan_candidate_count": len(orphan_candidates),
                        "pages_crawled": len(crawl.pages),
                        "inventory_urls": len(crawl.inventory_records),
                        "stopped_reason": crawl.stopped_reason,
                        "sample_urls": [redact_url(u) for u in orphan_candidates[:20]],
                    },
                    "limitations": [
                        "Bounded crawl coverage is incomplete; uncrawled pages may link to these candidates. "
                        "Do not treat unverified candidates as confirmed orphan pages."
                    ],
                },
                "evidence_source": "direct_http",
                "rule_provenance": "industry_practice",
                "source_reference_url": "https://developers.google.com/search/docs/crawling-indexing/links-crawlable",
                "observed_at": observed_at,
                "severity": "Informational",
                "confidence": "Low",
                "impact": "Low",
                "effort": "Low",
                "risk": "Low",
                "recommendation": "Run a broader crawl covering hub/archive pages before confirming whether these URLs are true orphans.",
                "verification_method": "Increase crawl budget to cover site navigation and re-evaluate inbound link counts.",
                "status": "open",
                "suppression_reason": None,
            }
        )
    else:
        for orphan_url in orphan_candidates:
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
    content_signals_summary: dict[str, Any] = field(default_factory=dict)
    # v1.2 "Stores & content" summaries (e-commerce, facets, pagination, images, freshness, cannibalization).
    store_content_summary: dict[str, Any] = field(default_factory=dict)
    # v1.3 "Structure & links" summaries (internal links, schema, topics, crawl budget, E-E-A-T, quality).
    structure_summary: dict[str, Any] = field(default_factory=dict)
    # In-memory crawl for follow-up analyses (monitoring, GUI); never serialized.
    crawl: Any = field(default=None, repr=False, compare=False)
    sitemap_lastmod: dict[str, str] = field(default_factory=dict, repr=False, compare=False)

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
                "content_signals_summary": self.content_signals_summary,
                "store_content_summary": self.store_content_summary,
                "structure_summary": self.structure_summary,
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
    extra_seed_urls: list[str] | None = None,
    image_size_checks: int = 15,
    store_content_checks: bool = True,
    structure_checks: bool = True,
) -> TechnicalAuditReport:
    """Execute a complete, bounded, zero-dependency Tier 1 Technical SEO audit."""
    parsed_target = validate_url_syntax(target_url)
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")

    if http_client is None:
        effective_local_env = local_targets_env
        if allow_local_targets and effective_local_env is None and not os.environ.get("OPTIVANCE_LOCAL_TARGETS", "").strip():
            # OPT-05: Narrowly scope --allow-local-targets to the exact initial seed host:port
            effective_local_env = build_scoped_local_target(target_url)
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
            local_targets_env=effective_local_env,
        )
    else:
        client = http_client

    # 1. Fetch & parse RFC 9309 robots.txt
    robots_res = fetch_and_parse_robots(target_url, http_client=client)

    # 2. Discover sitemaps from robots.txt + user-supplied sitemaps + OPT-04 conventional fallback
    seed_sitemaps: list[str] = list(robots_res.parser.sitemaps)
    sitemap_discovery_source = "robots" if seed_sitemaps else "none"
    for sm in sitemap_urls or []:
        if sm not in seed_sitemaps:
            seed_sitemaps.append(sm)
            if sitemap_discovery_source == "none":
                sitemap_discovery_source = "user_supplied"

    sitemap_attempted: list[dict[str, Any]] = []
    sitemap_warnings: list[str] = []
    sm_res = None

    if seed_sitemaps:
        sm_res = discover_sitemaps_from_url(seed_sitemaps, http_client=client)
        failed_map = {str(f.get("url")): f for f in sm_res.failed_sitemaps if isinstance(f, dict)}
        for u in seed_sitemaps:
            if u in sm_res.fetched_sitemaps:
                sitemap_attempted.append({"url": redact_url(u), "source": sitemap_discovery_source, "outcome": "fetched", "http_status": 200})
            elif u in failed_map:
                reason = str(failed_map[u].get("reason", "error"))
                sitemap_attempted.append({"url": redact_url(u), "source": sitemap_discovery_source, "outcome": reason, "http_status": failed_map[u].get("http_status")})
            else:
                sitemap_attempted.append({"url": redact_url(u), "source": sitemap_discovery_source, "outcome": "not_fetched", "http_status": None})
        sitemap_warnings.extend(sm_res.warnings)
    elif robots_res.parser.fetch_status not in {"ssrf_blocked"}:
        # OPT-04: Try conventional /sitemap.xml and /sitemap_index.xml (bounded to 2 candidates)
        fallback_candidates = [
            f"{parsed_target.origin}/sitemap.xml",
            f"{parsed_target.origin}/sitemap_index.xml",
        ]
        for cand in fallback_candidates:
            cand_res = discover_sitemaps_from_url([cand], http_client=client)
            if cand_res.fetched_sitemaps and cand_res.entries:
                sm_res = cand_res
                sitemap_discovery_source = "default_path"
                sitemap_attempted.append({"url": redact_url(cand), "source": "default_path", "outcome": "fetched", "http_status": 200})
                sitemap_warnings.extend(cand_res.warnings)
                break
            elif cand_res.failed_sitemaps:
                finfo = cand_res.failed_sitemaps[0]
                reason = str(finfo.get("reason", "error"))
                http_st = finfo.get("http_status")
                outcome = "not_found" if http_st == 404 or "404" in reason else ("budget_exhausted" if "budget" in reason else reason)
                sitemap_attempted.append({"url": redact_url(cand), "source": "default_path", "outcome": outcome, "http_status": http_st})
                if "budget" in reason:
                    sitemap_warnings.append("Sitemap fallback stopped due to request budget exhaustion.")
                    break
            else:
                sitemap_attempted.append({"url": redact_url(cand), "source": "default_path", "outcome": "invalid_or_empty", "http_status": 200 if cand_res.fetched_sitemaps else None})
        if sm_res is None:
            sitemap_warnings.append(
                "No XML sitemap found in robots.txt or at conventional locations (/sitemap.xml, /sitemap_index.xml)."
            )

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
        extra_seed_urls=extra_seed_urls,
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

    # v1.2 Stores & content: e-commerce, faceted navigation, pagination, images, freshness, cannibalization
    store_content_summary: dict[str, Any] = {}
    sitemap_lastmod = {e.loc: e.lastmod for e in sm_res.entries if e.lastmod} if sm_res else {}
    if store_content_checks and not crawl.seed_policy_blocked:
        sc = run_store_content_checks(
            crawl, http_client=client, sitemap_lastmod=sitemap_lastmod, image_size_checks=image_size_checks
        )
        raw_findings.extend(sc.pop("findings"))
        store_content_summary = sc

    # v1.3 Structure & links: internal links, schema, topical authority, crawl budget, E-E-A-T, quality
    structure_summary: dict[str, Any] = {}
    if structure_checks and not crawl.seed_policy_blocked:
        st = run_structure_checks(crawl)
        raw_findings.extend(st.pop("findings"))
        structure_summary = st

    # OPT-04: Emit one sitewide Informational finding if no sitemap found after attempting conventional paths
    # A site that never answered gives no evidence about its sitemap.
    got_any_response = any(p.http_status for p in crawl.pages.values()) or robots_res.parser.fetch_status != "fail_closed_network"
    if sitemap_discovery_source == "none" and sitemap_attempted and not crawl.seed_policy_blocked and got_any_response:
        raw_findings.append(
            {
                "schema_version": SCHEMA_VERSION,
                "finding_id": "OPT-SM-0001",
                "category": "crawlability",
                "affected_url": "sitewide",
                "affected_url_count": 1,
                "finding_title": "No XML sitemap found at declared or conventional locations",
                "description": (
                    "No XML sitemap was declared in robots.txt and none was found at /sitemap.xml or "
                    "/sitemap_index.xml. Providing an XML sitemap helps search engines discover canonical URLs."
                ),
                "evidence": {
                    "summary": f"Attempted {len(sitemap_attempted)} conventional sitemap path(s) with no valid sitemap found.",
                    "measured_values": {
                        "discovery_source": "none",
                        "attempted": sitemap_attempted,
                    },
                    "limitations": ["Only robots.txt declarations and /sitemap.xml, /sitemap_index.xml were checked."],
                },
                "evidence_source": "direct_http",
                "rule_provenance": "industry_practice",
                "source_reference_url": "https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap",
                "observed_at": now_iso,
                "severity": "Informational",
                "confidence": "Confirmed",
                "impact": "Low",
                "effort": "Low",
                "risk": "Low",
                "recommendation": "Publish a valid XML sitemap and reference it via a Sitemap: directive in robots.txt.",
                "verification_method": "Verify /sitemap.xml returns HTTP 200 with valid XML and is referenced in robots.txt.",
                "status": "open",
                "suppression_reason": None,
            }
        )

    # F3 — Surface date-context and structured-data availability from answer readiness
    pages_200 = [crawl.pages[u] for u in sorted(crawl.pages)
                 if crawl.pages[u].http_status == 200 and not is_redirect_alias(crawl, u)]
    readiness_obs = [evaluate_answer_readiness(p) for p in pages_200]
    pages_with_date = [r.url for r in readiness_obs if r.has_explicit_date_context]
    pages_missing_date = [r.url for r in readiness_obs if not r.has_explicit_date_context]
    pages_with_sd = [r.url for r in readiness_obs if r.has_structured_data]
    valid_jsonld_count = sum(1 for e in sd_result.entities if e.format in {"json-ld", "json_ld"} and e.json_syntax_valid)
    invalid_jsonld_count = sum(1 for e in sd_result.entities if e.format in {"json-ld", "json_ld"} and not e.json_syntax_valid)
    content_signals_summary: dict[str, Any] = {
        "date_context": {
            "pages_evaluated": len(readiness_obs),
            "pages_with_explicit_date_context": len(pages_with_date),
            "pages_without_explicit_date_context": len(pages_missing_date),
            "sample_urls_missing_date": [redact_url(u) for u in pages_missing_date[:10]],
            "note": (
                "Observed explicit date patterns in visible text only; publication dates are never fabricated "
                "and missing date context is not automatically an SEO defect."
            ),
        },
        "structured_data": {
            "pages_evaluated": len(readiness_obs),
            "pages_with_structured_data": len(pages_with_sd),
            "pages_without_structured_data": len(readiness_obs) - len(pages_with_sd),
            "valid_jsonld_entities": valid_jsonld_count,
            "invalid_jsonld_entities": invalid_jsonld_count,
            "note": "Distinguishes structured-data presence from JSON-LD syntax and schema validation.",
        },
    }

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

    # 7. Build WebsiteProfile contract with OPT-03 seed-first primary language selection
    valid_langs_counter: Counter[str] = Counter()
    for p in crawl.pages.values():
        if p.http_status == 200 and p.extracted is not None and p.extracted.html_lang:
            raw_lang = p.extracted.html_lang.strip()
            if is_valid_hreflang_code(raw_lang) and raw_lang.lower() != "x-default":
                valid_langs_counter[raw_lang] += 1

    seed_page = crawl.pages.get(crawl.seed_url)
    primary_language: str | None = None
    if seed_page is not None and seed_page.http_status == 200 and seed_page.extracted is not None:
        seed_lang = (seed_page.extracted.html_lang or "").strip()
        if seed_lang and is_valid_hreflang_code(seed_lang) and seed_lang.lower() != "x-default":
            primary_language = seed_lang

    if primary_language is None and valid_langs_counter:
        # Most frequent valid declared html_lang (deterministic tie-break by code)
        primary_language = sorted(valid_langs_counter.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    if primary_language is None and seed_page is not None and seed_page.http_status == 200 and seed_page.extracted is not None:
        detected = detect_query_language(seed_page.extracted.visible_text_sample or seed_page.extracted.title or "")
        if detected in {"en", "ar"}:
            primary_language = detected

    additional_languages = sorted(lang for lang in valid_langs_counter if lang != primary_language)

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
    if primary_language:
        website_profile["primary_language"] = primary_language
    else:
        website_profile["primary_language"] = "unknown"
    if additional_languages:
        website_profile["additional_languages"] = additional_languages

    return TechnicalAuditReport(
        crawl=crawl,
        sitemap_lastmod=sitemap_lastmod,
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
            "discovery_source": sitemap_discovery_source,
            "attempted": sitemap_attempted,
            "seed_sitemaps": seed_sitemaps,
            "fetched_sitemaps": list(sm_res.fetched_sitemaps) if sm_res else [],
            "discovered_url_count": len(discovered_sm_urls),
            "failed_sitemaps": list(sm_res.failed_sitemaps) if sm_res else [],
            "warnings": sitemap_warnings,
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
        content_signals_summary=content_signals_summary,
        store_content_summary=store_content_summary,
        structure_summary=structure_summary,
        performance_evidence=perf_bundle.to_dict(),
        crawl_metadata={
            "seed_url": redact_url(crawl.seed_url),
            "pages_processed": len(crawl.pages),
            "inventory_urls": len(crawl.inventory_records),
            "stopped_reason": crawl.stopped_reason,
            "seed_policy_blocked": crawl.seed_policy_blocked,
            "seed_block_reason": crawl.seed_block_reason,
            "unread_reason": unread_site_reason(crawl),
            "warnings": list(crawl.warnings),
            "budget_snapshot": client.budget.snapshot() if client.budget is not None else None,
        },
        execution_mode=ExecutionMode.DISCOVERY.value,
    )


def ensure_site_read(audit: TechnicalAuditReport) -> None:
    """Raise when not a single page could be read, so no command reports on a site it never saw."""
    reason = audit.crawl_metadata.get("unread_reason")
    if reason:
        raise SiteNotReadError(str(audit.crawl_metadata.get("seed_url")), str(reason))


def render_markdown_report(report: TechnicalAuditReport) -> str:
    """Render a clean, human-readable Markdown summary of a ``TechnicalAuditReport``."""
    data = report.to_dict()
    profile = data["website_profile"]
    meta = data["crawl_metadata"]
    robots = data["robots_summary"]
    sitemaps = data["sitemap_summary"]
    links = data["link_graph_summary"]
    perf = data["performance_evidence"]
    cs = data.get("content_signals_summary") or {}
    dc = cs.get("date_context") or {}
    sd_sig = cs.get("structured_data") or {}
    findings = data["findings"]

    lines = [
        f"# Optivance Technical SEO Audit Report",
        "",
        f"- **Target URL:** `{profile['website_url']}`",
        f"- **Primary Language:** `{profile.get('primary_language', 'unknown')}`",
        f"- **Execution Mode:** `{data['execution_mode']}` (Read-Only)",
        f"- **Observed At:** `{profile['observed_at']}`",
        f"- **Pages Processed:** `{meta['pages_processed']}` (Inventory URLs: `{meta['inventory_urls']}`, Stopped: `{meta['stopped_reason']}`)",
        f"- **Robots.txt Status:** `{robots['fetch_status']}` (HTTP `{robots['http_status']}`)",
        f"- **Sitemaps Fetched:** `{len(sitemaps['fetched_sitemaps'])}` (Source: `{sitemaps.get('discovery_source', 'unknown')}`, `{sitemaps['discovered_url_count']}` URLs discovered)",
        f"- **Internal Links:** `{links['internal_edges']}` (Broken: `{links['broken_internal_links_count']}`, Orphan Candidates: `{len(links['orphan_candidates'])}`)",
        f"- **Date Context Signals:** `{dc.get('pages_with_explicit_date_context', 0)}` / `{dc.get('pages_evaluated', 0)}` pages with explicit dates",
        f"- **Structured Data Signals:** `{sd_sig.get('pages_with_structured_data', 0)}` / `{sd_sig.get('pages_evaluated', 0)}` pages (Valid JSON-LD: `{sd_sig.get('valid_jsonld_entities', 0)}`, Invalid: `{sd_sig.get('invalid_jsonld_entities', 0)}`)",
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
