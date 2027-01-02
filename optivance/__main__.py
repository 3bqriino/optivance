"""Tier 1 zero-dependency CLI entrypoint (`python -m optivance <command> ...`)."""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path
from typing import Any

from optivance import __version__, cli_workflow
from scripts.ai_visibility.geo_analysis import analyze_geo_readiness, import_ai_citations
from scripts.content.content_audit import audit_content
from scripts.content.content_briefs import generate_content_brief
from scripts.content.topic_clustering import build_topic_clusters
from scripts.core.budgets import BudgetConfig, ExecutionBudget
from scripts.core.errors import OptivanceError, SiteNotReadError, URLValidationError, emit_error
from scripts.core.http_client import DEFAULT_USER_AGENT, SafeHTTPClient
from scripts.core.serialization import dumps_deterministic
from scripts.core.url_safety import build_scoped_local_target
from scripts.crawler.crawl_site import CrawlConfig, crawl_site, unread_site_reason
from scripts.discovery.sitemap_index import discover_sitemaps_from_url, url_origin
from scripts.growth.distribution import REPURPOSE_FORMATS, repurpose_content
from scripts.growth.experiments import GrowthExperiment
from scripts.growth.link_pr import discover_link_opportunities, generate_pr_angles
from scripts.growth.sxo_cro import assess_sxo_and_cro
from scripts.reporting.opportunity_model import build_unified_opportunities
from scripts.reporting.technical_audit import ensure_site_read, render_markdown_report, run_technical_audit
from scripts.search.competitor_analysis import (
    analyze_competitor_gaps,
    crawl_competitor_public_content,
)
from scripts.search.keyword_research import (
    KeywordRecord,
    analyze_keywords,
    import_keywords_from_csv,
    import_keywords_from_json,
)


def _load_keywords_file(path_str: str) -> list[KeywordRecord]:
    p = Path(path_str)
    if p.suffix.lower() == ".json":
        return import_keywords_from_json(p)
    return import_keywords_from_csv(p)


def _write_output(rendered: str, output_path: str | None) -> None:
    if output_path:
        Path(output_path).write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
        sys.stdout.flush()


def _make_client(
    *,
    max_requests: int,
    max_seconds: float,
    allow_local_targets: bool,
    seed_url: str | None = None,
) -> SafeHTTPClient:
    budget = ExecutionBudget(
        BudgetConfig(
            max_requests=max_requests,
            max_requests_per_host=max_requests,
            max_execution_seconds=max_seconds,
        )
    )
    local_env: str | None = None
    if allow_local_targets and seed_url and not os.environ.get("OPTIVANCE_LOCAL_TARGETS", "").strip():
        local_env = build_scoped_local_target(seed_url)
    return SafeHTTPClient(
        user_agent=DEFAULT_USER_AGENT,
        budget=budget,
        allow_local_targets=allow_local_targets,
        local_targets_env=local_env,
    )


# Sitemap files fetched per content/GEO run; each costs one request from the shared budget.
ANALYSIS_MAX_SITEMAPS = 20


def _non_negative_int(value: str) -> int:
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return n


def _positive_finite_float(value: str) -> float:
    x = float(value)
    if not math.isfinite(x) or x <= 0:
        raise argparse.ArgumentTypeError("must be a finite number > 0")
    return x


def _add_crawl_reach_args(p: argparse.ArgumentParser) -> None:
    """Shared reach controls for the content and GEO crawls (defaults keep the old behaviour)."""
    p.add_argument(
        "--sitemap",
        action="append",
        default=[],
        help="Same-origin XML sitemap (or sitemap index) URL whose page URLs seed the crawl; repeatable.",
    )
    p.add_argument("--max-depth", type=_non_negative_int, default=2)
    p.add_argument("--max-seconds", type=_positive_finite_float, default=120.0)


def _crawl_for_analysis(args: argparse.Namespace) -> tuple[Any, dict[str, Any] | None]:
    """Bounded crawl for content/GEO analysis, optionally seeded from XML sitemaps.

    Without --sitemap a BFS from the seed URL at depth 2 misses pages that are only linked
    from deep pagination; sitemap seeding lets the crawl reach every listed page within
    --max-pages. Returns the crawl and a ``sitemap_seeding`` summary (None without --sitemap).
    """
    target_origin = url_origin(args.url)
    for sm_url in args.sitemap:
        if url_origin(sm_url) != target_origin:
            raise URLValidationError(
                f"--sitemap must be on the target origin ({target_origin}); got {sm_url}.",
                reason="sitemap_cross_origin",
            )
    sitemap_budget = ANALYSIS_MAX_SITEMAPS if args.sitemap else 0
    client = _make_client(
        max_requests=max(50, args.max_pages * 2) + sitemap_budget,
        max_seconds=args.max_seconds,
        allow_local_targets=args.allow_local_targets,
        seed_url=args.url,
    )
    max_depth = args.max_depth
    seeding: dict[str, Any] | None = None
    seed_urls: list[str] = []
    lastmod: dict[str, str] = {}
    if args.sitemap:
        sm = discover_sitemaps_from_url(
            list(args.sitemap),
            http_client=client,
            max_sitemaps=ANALYSIS_MAX_SITEMAPS,
            allowed_origins={target_origin},
        )
        seen: set[str] = set()
        for entry in sm.entries:
            if entry.loc in seen:
                continue
            seen.add(entry.loc)
            if len(seed_urls) < args.max_pages:
                seed_urls.append(entry.loc)
                if entry.lastmod:
                    lastmod[entry.loc] = entry.lastmod
        warnings = list(sm.warnings)
        if len(seen) > len(seed_urls):
            warnings.append(
                f"Sitemaps list {len(seen)} URLs; only the first {len(seed_urls)} (--max-pages) were used as seeds."
            )
        if max_depth < 1:
            # crawl_site queues sitemap pages at depth 1; depth 0 would discard all of them.
            max_depth = 1
            warnings.append("--max-depth raised from 0 to 1 so sitemap-listed pages can be fetched.")
        seeding = {
            "requested_sitemaps": list(args.sitemap),
            "fetched_sitemaps": list(sm.fetched_sitemaps),
            "failed_sitemaps": list(sm.failed_sitemaps),
            "sitemap_url_count": len(seen),
            "seed_url_count": len(seed_urls),
            "warnings": warnings,
        }
        for w in warnings:
            print(f"[optivance] sitemap: {w}", file=sys.stderr)
        for f in sm.failed_sitemaps:
            print(f"[optivance] sitemap failed: {f.get('url')} ({f.get('reason')})", file=sys.stderr)
    crawl = crawl_site(
        args.url,
        http_client=client,
        config=CrawlConfig(max_pages=args.max_pages, max_depth=max_depth),
        sitemap_urls=seed_urls or None,
    )
    if crawl.seed_policy_blocked:
        raise URLValidationError(
            f"Seed URL was blocked by safety policy ({crawl.seed_block_reason}); 0 pages fetched.",
            reason=str(crawl.seed_block_reason or "policy_blocked"),
        )
    if unread := unread_site_reason(crawl):
        raise SiteNotReadError(args.url, unread)
    if seeding is not None:
        seeding["sitemap_lastmod"] = lastmod
    return crawl, seeding


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="optivance",
        description="Optivance Tier 1 Technical SEO, Search, Content & AI Visibility CLI (zero mandatory dependencies).",
    )
    parser.add_argument("--version", action="version", version=f"optivance {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. Technical SEO Audit (Phase 4)
    audit_p = sub.add_parser("audit", help="Run a read-only, bounded Tier 1 technical SEO audit.")
    audit_p.add_argument("url", help="Target seed URL (http:// or https://).")
    audit_p.add_argument("--max-pages", type=int, default=50)
    audit_p.add_argument("--max-depth", type=int, default=3)
    audit_p.add_argument("--max-requests", type=int, default=100)
    audit_p.add_argument("--max-seconds", type=float, default=120.0)
    audit_p.add_argument("--scope", choices=("same_origin", "same_host"), default="same_origin")
    audit_p.add_argument("--format", choices=("json", "markdown"), default="markdown")
    audit_p.add_argument("--sitemap", action="append", default=[])
    audit_p.add_argument("--user-agent", default=DEFAULT_USER_AGENT)
    audit_p.add_argument(
        "--allow-local-targets",
        action="store_true",
        help="Narrowly authorize ONLY the exact initial local seed host:port (never private-network scanning, cloud metadata, or local redirects).",
    )
    audit_p.add_argument("--dry-run", action="store_true")
    audit_p.add_argument("--output", type=str, default=None)

    # 2. Keywords (Phase 5)
    kw_p = sub.add_parser("keywords", help="Keyword normalization, intent classification, and opportunity analysis.")
    kw_sub = kw_p.add_subparsers(dest="kw_action", required=True)
    kw_an = kw_sub.add_parser("analyze", help="Analyze a CSV or JSON keyword file.")
    kw_an.add_argument("input_file", help="Path to CSV or JSON keyword file.")
    kw_an.add_argument("--format", choices=("json", "markdown"), default="json")
    kw_an.add_argument("--output", type=str, default=None)

    # 3. Topics (Phase 5)
    top_p = sub.add_parser("topics", help="Deterministic topic clustering.")
    top_sub = top_p.add_subparsers(dest="topic_action", required=True)
    top_cl = top_sub.add_parser("cluster", help="Cluster keywords from a CSV or JSON file.")
    top_cl.add_argument("--input", required=True, help="Path to CSV or JSON keyword file.")
    top_cl.add_argument("--output", type=str, default=None)

    # 4. Competitors (Phase 5)
    comp_p = sub.add_parser("competitors", help="Bounded public competitor content gap analysis.")
    comp_sub = comp_p.add_subparsers(dest="comp_action", required=True)
    comp_an = comp_sub.add_parser("analyze", help="Compare public topics between target and competitor URLs.")
    comp_an.add_argument("--domain", required=True, help="Target website URL.")
    comp_an.add_argument("--competitor", action="append", required=True, help="Competitor URL (repeatable).")
    comp_an.add_argument("--max-pages", type=int, default=15)
    comp_an.add_argument("--allow-local-targets", action="store_true")
    comp_an.add_argument("--output", type=str, default=None)

    # 5. Content (Phase 5)
    cnt_p = sub.add_parser("content", help="Content auditing and structured brief generation.")
    cnt_sub = cnt_p.add_subparsers(dest="content_action", required=True)
    cnt_aud = cnt_sub.add_parser("audit", help="Run a content audit on a website URL.")
    cnt_aud.add_argument("url", help="Target website URL.")
    cnt_aud.add_argument("--max-pages", type=int, default=25)
    cnt_aud.add_argument("--allow-local-targets", action="store_true")
    _add_crawl_reach_args(cnt_aud)
    cnt_aud.add_argument("--output", type=str, default=None)

    cnt_br = cnt_sub.add_parser("brief", help="Generate a structured, original content brief.")
    cnt_br.add_argument("--topic", required=True, help="Target topic or primary keyword.")
    cnt_br.add_argument("--audience", default=None, help="Optional target audience description.")
    cnt_br.add_argument("--format", choices=("json", "markdown"), default="json")
    cnt_br.add_argument("--output", type=str, default=None)

    # 6. GEO / AI Visibility (Phase 5)
    geo_p = sub.add_parser("geo", help="GEO/AEO readiness and external AI citation observation tools.")
    geo_sub = geo_p.add_subparsers(dest="geo_action", required=True)
    geo_an = geo_sub.add_parser("analyze", help="Analyze GEO/AEO readiness on a website URL.")
    geo_an.add_argument("url", help="Target website URL.")
    geo_an.add_argument("--max-pages", type=int, default=25)
    geo_an.add_argument("--allow-local-targets", action="store_true")
    _add_crawl_reach_args(geo_an)
    geo_an.add_argument("--output", type=str, default=None)

    geo_imp = geo_sub.add_parser("import-citations", help="Import externally observed AI citation JSON records.")
    geo_imp.add_argument("input_file", help="Path to JSON citation observations file.")
    geo_imp.add_argument("--output", type=str, default=None)

    # 7. Unified Opportunities (Phase 5)
    opp_p = sub.add_parser("opportunities", help="Unified search, content, technical, and GEO opportunity report.")
    opp_sub = opp_p.add_subparsers(dest="opp_action", required=True)
    opp_rep = opp_sub.add_parser("report", help="Generate unified opportunity report for a website.")
    opp_rep.add_argument("url", help="Target website URL.")
    opp_rep.add_argument("--keywords", default=None, help="Optional CSV/JSON keyword file.")
    opp_rep.add_argument("--max-pages", type=int, default=25)
    opp_rep.add_argument("--allow-local-targets", action="store_true")
    opp_rep.add_argument("--output", type=str, default=None)

    # 8. Organic Growth Intelligence (Phase 6)
    gr_p = sub.add_parser("growth", help="Organic Growth Intelligence (Link/PR, Distribution, SXO/CRO, Experiments).")
    gr_sub = gr_p.add_subparsers(dest="growth_domain", required=True)

    gr_links = gr_sub.add_parser("links", help="Qualify candidate ethical link opportunities from JSON.")
    gr_links.add_argument("input_file", help="Path to JSON file containing candidate link opportunities.")
    gr_links.add_argument("--output", type=str, default=None)

    gr_pr = gr_sub.add_parser("pr", help="Generate evidence-backed Digital PR angles.")
    gr_pr.add_argument("--topic", required=True)
    gr_pr.add_argument("--brand", default=None)
    gr_pr.add_argument("--output", type=str, default=None)

    gr_rep = gr_sub.add_parser("repurpose", help="Generate a derivative content repurposing outline.")
    gr_rep.add_argument("--ref", required=True, help="Original content URL or ID.")
    gr_rep.add_argument("--title", required=True)
    gr_rep.add_argument("--body", required=True)
    gr_rep.add_argument("--format", choices=sorted(REPURPOSE_FORMATS), default="article_to_social")
    gr_rep.add_argument("--output", type=str, default=None)

    gr_sxo = gr_sub.add_parser("sxo", help="Run SXO & CRO assessment on a website URL.")
    gr_sxo.add_argument("url")
    gr_sxo.add_argument("--max-pages", type=int, default=20)
    gr_sxo.add_argument("--allow-local-targets", action="store_true")
    gr_sxo.add_argument("--output", type=str, default=None)

    gr_exp = gr_sub.add_parser("experiment", help="Create a structured GrowthExperiment contract.")
    gr_exp.add_argument("--objective", required=True)
    gr_exp.add_argument("--hypothesis", required=True)
    gr_exp.add_argument("--kpi", required=True)
    gr_exp.add_argument("--target", action="append", default=["/"])
    gr_exp.add_argument("--output", type=str, default=None)

    # 9. Providers (Phase 7)
    prov_p = sub.add_parser("providers", help="Inspect optional provider adapters and authentication status.")
    prov_sub = prov_p.add_subparsers(dest="prov_action", required=True)
    prov_sub.add_parser("list", help="List supported optional provider adapters.")
    prov_st = prov_sub.add_parser("status", help="Show provider configuration and auth readiness.")
    prov_st.add_argument("--output", type=str, default=None)
    prov_val = prov_sub.add_parser("validate", help="Validate provider adapter contracts without live calls.")
    prov_val.add_argument("--output", type=str, default=None)

    # 10. CSV Import (Phase 7)
    imp_p = sub.add_parser("import", help="Import user-provided datasets with schema and formula-injection validation.")
    imp_sub = imp_p.add_subparsers(dest="import_action", required=True)
    imp_csv = imp_sub.add_parser("csv", help="Import a CSV export into normalized Optivance records.")
    imp_csv.add_argument("input_file", help="Path to CSV file.")
    imp_csv.add_argument(
        "--dataset",
        required=True,
        choices=("search_performance", "analytics", "backlinks", "keyword_metrics", "crawl_exports", "performance_metrics"),
    )
    imp_csv.add_argument("--output", type=str, default=None)

    # 11. Monitoring & Drift Detection (Phase 7)
    mon_p = sub.add_parser("monitor", help="Create and compare portable monitoring snapshots.")
    mon_sub = mon_p.add_subparsers(dest="mon_action", required=True)
    mon_snap = mon_sub.add_parser("snapshot", help="Create an integrity-hashed monitoring snapshot from audit JSON.")
    mon_snap.add_argument("--site", required=True, help="Site/property identifier.")
    mon_snap.add_argument("--id", dest="snapshot_id", required=True, help="Unique snapshot identifier.")
    mon_snap.add_argument("--input", required=True, help="Path to audit JSON file.")
    mon_snap.add_argument("--provider", default="optivance_tier1")
    mon_snap.add_argument("--output", type=str, required=True)

    mon_cmp = mon_sub.add_parser("compare", help="Compare baseline and current snapshots for regressions.")
    mon_cmp.add_argument("baseline", help="Path to baseline snapshot JSON.")
    mon_cmp.add_argument("current", help="Path to current snapshot JSON.")
    mon_cmp.add_argument("--output", type=str, default=None)

    # 12. Multi-Format Reporting (Phase 7)
    rep_p = sub.add_parser("report", help="Render safe Markdown, standalone HTML, or JSON reports.")
    rep_sub = rep_p.add_subparsers(dest="rep_action", required=True)
    rep_ren = rep_sub.add_parser("render", help="Render a unified report from audit JSON.")
    rep_ren.add_argument("input_file", help="Path to input JSON report payload.")
    rep_ren.add_argument("--format", choices=("markdown", "html", "json"), default="markdown")
    rep_ren.add_argument("--output", type=str, default=None)

    # 13. Benchmark Suite (Phase 8)
    bench_p = sub.add_parser("benchmark", help="Run local F01..F16 ground-truth benchmarks.")
    bench_sub = bench_p.add_subparsers(dest="bench_action", required=True)
    bench_run = bench_sub.add_parser("run", help="Execute local synthetic benchmark fixtures.")
    bench_run.add_argument("--fixture", action="append", default=None, help="Specific fixture ID (e.g. F01).")
    bench_run.add_argument("--no-scale", action="store_true", help="Skip 50-page local crawl timing.")
    bench_run.add_argument("--output", type=str, default=None)
    bench_sum = bench_sub.add_parser("summary", help="Print summary metrics from a benchmark JSON output.")
    bench_sum.add_argument("input_file", help="Path to benchmark JSON output.")

    # 14. Routing Evaluation (Phase 8)
    eval_p = sub.add_parser("eval", help="Run Optivance evaluation harnesses.")
    eval_sub = eval_p.add_subparsers(dest="eval_action", required=True)
    eval_rt = eval_sub.add_parser("routing", help="Evaluate intent routing accuracy on held-out cases.")
    eval_rt.add_argument("--dataset", default=None, help="Optional path to held-out JSON dataset.")
    eval_rt.add_argument("--output", type=str, default=None)

    # 15. Cross-Agent Compatibility (Phase 8)
    compat_p = sub.add_parser("compat", help="Validate thin cross-agent adapters.")
    compat_sub = compat_p.add_subparsers(dest="compat_action", required=True)
    compat_val = compat_sub.add_parser("validate", help="Validate universal, claude, codex, and antigravity adapters.")
    compat_val.add_argument("--output", type=str, default=None)

    # 16. Arabic query intelligence (v1.1)
    kw_ar = kw_sub.add_parser("arabic", help="Arabic query intelligence: spelling variants, dialect, need, meaning groups.")
    kw_ar.add_argument("input_file", nargs="?", default=None, help="CSV/JSON keyword file (optional with --query).")
    kw_ar.add_argument("--query", action="append", default=[], help="Query to analyze (repeatable).")
    kw_ar.add_argument("--format", choices=("json", "markdown"), default="json")
    kw_ar.add_argument("--output", type=str, default=None)

    # 17. Deep competitor analysis (v1.1)
    comp_deep = comp_sub.add_parser("deep", help="Topic, page-type, structure and internal-link comparison with competitors.")
    comp_deep.add_argument("--domain", required=True, help="Your website URL.")
    comp_deep.add_argument("--competitor", action="append", required=True, help="Competitor URL (repeatable).")
    comp_deep.add_argument("--max-pages", type=int, default=40, help="Pages per site.")
    comp_deep.add_argument("--max-depth", type=_non_negative_int, default=3)
    comp_deep.add_argument("--max-seconds", type=_positive_finite_float, default=300.0)
    comp_deep.add_argument("--rankings", default=None, help="Optional rankings CSV/JSON export (needs a source column).")
    comp_deep.add_argument("--allow-local-targets", action="store_true")
    comp_deep.add_argument("--format", choices=("json", "markdown"), default="json")
    comp_deep.add_argument("--output", type=str, default=None)

    # 18. AI discoverability, AI Tracker and combined visibility (v1.1)
    geo_disc = geo_sub.add_parser("discoverability", help="Can ChatGPT, Gemini, Claude and Perplexity find and quote this site?")
    geo_disc.add_argument("url")
    geo_disc.add_argument("--max-pages", type=int, default=40)
    geo_disc.add_argument("--allow-local-targets", action="store_true")
    geo_disc.add_argument("--no-llms-txt", action="store_true", help="Skip the /llms.txt check.")
    _add_crawl_reach_args(geo_disc)
    geo_disc.add_argument("--output", type=str, default=None)

    geo_vis = geo_sub.add_parser("visibility", help="Two-part report: readiness (can AI read it) vs observed citations (does it).")
    geo_vis.add_argument("url")
    geo_vis.add_argument("--store", default=None, help="AI Tracker store (JSONL) with recorded tests.")
    geo_vis.add_argument("--brand", action="append", default=[])
    geo_vis.add_argument("--days", type=int, default=30)
    geo_vis.add_argument("--max-pages", type=int, default=40)
    geo_vis.add_argument("--allow-local-targets", action="store_true")
    _add_crawl_reach_args(geo_vis)
    geo_vis.add_argument("--output", type=str, default=None)

    trk = geo_sub.add_parser("tracker", help="AI Tracker: documented tests of whether AI answers cite your site.")
    trk_sub = trk.add_subparsers(dest="tracker_action", required=True)
    trk_init = trk_sub.add_parser("init", help="Create a tracking plan of prompts and platforms.")
    trk_init.add_argument("--site", required=True)
    trk_init.add_argument("--prompt", action="append", default=[])
    trk_init.add_argument("--prompts-file", default=None, help="Text file, one prompt per line.")
    trk_init.add_argument("--platform", action="append", default=[])
    trk_init.add_argument("--locale", default="ar-EG")
    trk_init.add_argument("--brand", action="append", default=[])
    trk_init.add_argument("--competitor", action="append", default=[])
    trk_init.add_argument("--output", required=True)
    trk_rec = trk_sub.add_parser("record", help="Add documented observations (JSON list) to a store.")
    trk_rec.add_argument("--store", required=True)
    trk_rec.add_argument("--input", required=True)
    trk_run = trk_sub.add_parser("run", help="Run plan prompts through an official API with web search (optional).")
    trk_run.add_argument("--plan", required=True)
    trk_run.add_argument("--store", required=True)
    trk_run.add_argument("--provider", choices=("openai", "gemini"), required=True)
    trk_run.add_argument("--model", required=True, help="Model id to call (e.g. a current GPT or Gemini model).")
    trk_run.add_argument("--evidence-dir", default=None, help="Where raw API responses are saved (default: <store>.evidence).")
    trk_run.add_argument("--limit", type=int, default=0, help="Run at most N prompts.")
    trk_rep = trk_sub.add_parser("report", help="Citation and mention rates per platform and prompt.")
    trk_rep.add_argument("--store", required=True)
    trk_rep.add_argument("--site", required=True)
    trk_rep.add_argument("--brand", action="append", default=[])
    trk_rep.add_argument("--competitor", action="append", default=[])
    trk_rep.add_argument("--days", type=int, default=30)
    trk_rep.add_argument("--format", choices=("json", "markdown"), default="json")
    trk_rep.add_argument("--output", type=str, default=None)

    # 19. Scheduled change monitoring (v1.1)
    mon_watch = mon_sub.add_parser("watch", help="Audit, snapshot and compare with the last run; alert on regressions.")
    mon_watch.add_argument("url")
    mon_watch.add_argument("--store", required=True, help="Directory that keeps the snapshot history.")
    mon_watch.add_argument("--important", action="append", default=[], help="Important URL to always check (repeatable).")
    mon_watch.add_argument("--max-pages", type=int, default=100)
    mon_watch.add_argument("--max-depth", type=int, default=3)
    mon_watch.add_argument("--max-seconds", type=float, default=300.0)
    mon_watch.add_argument("--sitemap", action="append", default=[])
    mon_watch.add_argument("--allow-local-targets", action="store_true")
    mon_watch.add_argument("--format", choices=("json", "markdown"), default="markdown")
    mon_watch.add_argument("--fail-on", choices=("never", "critical", "warning"), default="never",
                           help="Exit with code 3 when alerts at this level exist (for schedulers/CI).")
    mon_watch.add_argument("--output", type=str, default=None)

    # 20. Multi-site client portfolio (v1.1)
    cl_p = sub.add_parser("clients", help="Multi-site client audits with white-label HTML/PDF reports.")
    cl_sub = cl_p.add_subparsers(dest="clients_action", required=True)
    cl_init = cl_sub.add_parser("init", help="Write an example clients config.")
    cl_init.add_argument("--output", required=True)
    cl_run = cl_sub.add_parser("run", help="Audit every client and build reports + portfolio overview.")
    cl_run.add_argument("--config", required=True)
    cl_run.add_argument("--out", required=True, help="Output directory for reports and history.")
    cl_run.add_argument("--only", action="append", default=[], help="Run only these client ids.")
    cl_run.add_argument("--period", default=None, help="Report period YYYY-MM (default: current month).")
    cl_run.add_argument("--allow-local-targets", action="store_true")

    # 22. Stores & content (v1.2)
    st_p = sub.add_parser("store", help="E-commerce SEO, filters, pagination, images, freshness and cannibalization.")
    st_sub = st_p.add_subparsers(dest="store_action", required=True)
    st_aud = st_sub.add_parser("audit", help="Run the v1.2 Stores & content checks on a website.")
    st_aud.add_argument("url")
    st_aud.add_argument("--max-pages", type=int, default=60)
    st_aud.add_argument("--max-depth", type=_non_negative_int, default=3)
    st_aud.add_argument("--max-seconds", type=_positive_finite_float, default=180.0)
    st_aud.add_argument("--image-checks", type=_non_negative_int, default=15,
                        help="How many images to measure with HEAD requests (0 = skip file sizes).")
    st_aud.add_argument("--only", action="append", default=[],
                        choices=("ecommerce", "faceted_navigation", "pagination", "images", "freshness", "cannibalization"),
                        help="Run only these checks (repeatable).")
    st_aud.add_argument("--gsc-csv", default=None,
                        help="Your own Search Console export with landing_page, query, clicks, impressions "
                             "(confirms keyword cannibalization).")
    st_aud.add_argument("--allow-local-targets", action="store_true")
    st_aud.add_argument("--format", choices=("json", "markdown"), default="json")
    st_aud.add_argument("--output", type=str, default=None)

    # 23. Structure & links (v1.3)
    sl_p = sub.add_parser("structure", help="Internal links, schema generator, topics, crawl budget, E-E-A-T, content quality.")
    sl_sub = sl_p.add_subparsers(dest="structure_action", required=True)
    sl_aud = sl_sub.add_parser("audit", help="Run the v1.3 Structure & links checks on a website.")
    sl_aud.add_argument("url")
    sl_aud.add_argument("--max-pages", type=int, default=60)
    sl_aud.add_argument("--max-depth", type=_non_negative_int, default=3)
    sl_aud.add_argument("--max-seconds", type=_positive_finite_float, default=180.0)
    sl_aud.add_argument("--only", action="append", default=[],
                        choices=("internal_links", "schema", "topical_authority", "crawl_budget", "eeat", "content_quality"),
                        help="Run only these checks (repeatable).")
    sl_aud.add_argument("--log", default=None, help="Optional server access log (common/combined format) for crawl budget.")
    sl_aud.add_argument("--schema-dir", default=None, help="Also write each generated JSON-LD block to this folder.")
    sl_aud.add_argument("--allow-local-targets", action="store_true")
    sl_aud.add_argument("--format", choices=("json", "markdown"), default="json")
    sl_aud.add_argument("--output", type=str, default=None)

    # 24. Agency workflow (v1.4) and changes & migrations (v1.5)
    cli_workflow.register(sub, comp_sub)

    # 21. Local GUI (v1.1)
    gui_p = sub.add_parser("gui", help="Open the local Optivance web interface.")
    gui_p.add_argument("--port", type=int, default=0)
    gui_p.add_argument("--no-browser", action="store_true")

    return parser


def _render_keywords_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# Optivance Keyword Research Summary",
        "",
        f"- **Unique Keywords:** `{data['unique_keywords']}`",
        f"- **Provider Metrics Supplied:** `{data['provider_metrics_available_count']}`",
        f"- **Clusters:** `{len(data['clusters'])}` (Unclustered: `{len(data['unclustered_keywords'])}`)",
        "",
        "| Keyword | Intent | Metrics Status | Heuristic Score | Effort |",
        "|---|---|---|---:|---|",
    ]
    for opp in data["opportunities"][:30]:
        lines.append(
            f"| `{opp['normalized_query']}` | `{opp['intent']}` | `{opp['metrics_status']}` | "
            f"{opp['heuristic_score']} | {opp['estimated_effort']} |"
        )
    return "\n".join(lines) + "\n"


def _render_arabic_markdown(res: dict[str, Any]) -> str:
    lines = [
        "# Arabic Query Intelligence",
        "",
        f"- Queries: `{res['query_count']}`",
        f"- Need mix: {res['need_mix']}",
        f"- Dialect mix: {res['dialect_mix']}",
        "",
        "## Meaning groups (one page per group)",
        "",
    ]
    for g in res["meaning_groups"]["groups"]:
        lines.append(f"### {g['group_id']} — {g['label']}  ·  need: `{g['dominant_need']}`")
        for m in g["members"]:
            mods = ", ".join(m["modifiers"]) or "—"
            lines.append(f"- {m['query']}  _(dialect: {m['dialect']}, modifiers: {mods})_")
        lines.append("")
    if res["spelling_variants"]:
        lines += ["## Spelling variants (same word, different spelling)", ""]
        lines += [f"- {' / '.join(v['variants'])}" for v in res["spelling_variants"]]
        lines.append("")
    lines += ["| Query | Need | Intent | Dialect | Concepts |", "|---|---|---|---|---|"]
    for p in res["profiles"]:
        lines.append(f"| {p['original_query']} | {p['need']['need']} | {p['need']['mapped_intent']} | "
                     f"{p['dialect']['dialect']} | {', '.join(p['concepts'])} |")
    lines += ["", f"> {res['meaning_groups']['disclaimer']}", ""]
    return "\n".join(lines)


def _render_structure_markdown(res: dict[str, Any]) -> str:
    c = res["checks"]
    lines = ["# Optivance: Structure & links", "", f"- Target: `{res['target']}`",
             f"- Pages processed: `{res['pages_processed']}`", ""]
    if "internal_links" in c:
        il = c["internal_links"]
        lines.append(f"- Internal link suggestions: `{il['suggestions']}` (weak pages: {il['weak_pages']}, vague anchors: {il['vague_anchors']})")
    if "schema" in c:
        sc = c["schema"]["summary"]
        lines.append(f"- Schema suggestions: `{sc['suggestions']}` on {sc['pages_with_suggestions']} page(s) {sc['by_type']}")
    if "topical_authority" in c:
        lines.append(f"- Topics mapped: `{c['topical_authority']['topics']}`")
    if "crawl_budget" in c:
        cb = c["crawl_budget"]
        lines.append(f"- Crawl waste: `{round(100 * cb['wasted_share'])}%` of {cb['urls_fetched']} fetched URLs")
    if "eeat" in c:
        e = c["eeat"]
        lines.append(f"- Trust evidence: about={e['about_page']}, contact={e['contact_page']}, articles with author "
                     f"{e['articles_with_author']}/{e['articles_checked']}, with sources {e['articles_with_sources']}/{e['articles_checked']}")
    if "content_quality" in c:
        q = c["content_quality"]
        lines.append(f"- Content quality: near-duplicate pairs {q['near_duplicate_pairs']}, unanswered questions "
                     f"{q['unanswered_question_headings']}, thin articles {q['thin_articles']}")
    lines += ["", f"## Findings ({len(res['findings'])})", "", "| Severity | Category | URL | Title |", "|---|---|---|---|"]
    for f in res["findings"]:
        lines.append(f"| {f['severity']} | `{f['category']}` | `{f['affected_url']}` | {f['finding_title']} |")
    if c.get("internal_links", {}).get("links"):
        lines += ["", "## Link suggestions", "", "| From | To | Anchor |", "|---|---|---|"]
        for s in c["internal_links"]["links"][:20]:
            lines.append(f"| `{s['from']}` | `{s['to']}` | {s['anchor']} |")
    if c.get("topical_authority", {}).get("map"):
        lines += ["", "## Topics", "", "| Topic | Pages | Hub | Hub coverage | Gaps |", "|---|---:|---|---:|---|"]
        for t in c["topical_authority"]["map"][:15]:
            lines.append(f"| {t['topic']} | {t['pages']} | `{t['hub']}` | {t['hub_coverage']} | {', '.join(t['gap_candidates']) or '-'} |")
    return "\n".join(lines) + "\n"


def _render_store_markdown(res: dict[str, Any]) -> str:
    c = res["checks"]
    lines = ["# Optivance: Stores & content", "", f"- Target: `{res['target']}`",
             f"- Pages processed: `{res['pages_processed']}`", ""]
    if "ecommerce" in c:
        e = c["ecommerce"]
        lines.append(f"- Store detected: `{e['store_detected']}` (products: {e['product_pages']}, categories: "
                     f"{e['category_pages']}, with offers: {e['with_offers']}, out of stock: {e['out_of_stock']})")
    if "faceted_navigation" in c:
        lines.append(f"- Parameter URLs seen: `{c['faceted_navigation']['parameterized_urls_observed']}`")
    if "pagination" in c:
        lines.append(f"- Paginated series: `{c['pagination']['series_detected']}`")
    if "images" in c:
        im = c["images"]
        lines.append(f"- Images: `{im['images_observed']}` (alt problems: {im['alt_text_problems']}, "
                     f"large files: {im['size_checks']['large_files']} of {im['size_checks']['checked']} measured)")
    if "freshness" in c:
        fr = c["freshness"]
        lines.append(f"- Dated pages: `{fr['dated_pages']}` (stale: {fr['stale_pages']}, undated articles: "
                     f"{fr['undated_article_pages']})")
    if "cannibalization" in c:
        cn = c["cannibalization"]
        lines.append(f"- Cannibalization groups: `{cn['candidate_groups']}` (confirmed: {cn['confirmed_groups']})")
        if cn.get("account_message") and cn["candidate_groups"]:
            lines += ["", f"> 🔑 {cn['account_message']['en']}"]
    lines += ["", f"## Findings ({len(res['findings'])})", "", "| Severity | Category | URL | Title |", "|---|---|---|---|"]
    for f in res["findings"]:
        lines.append(f"| {f['severity']} | `{f['category']}` | `{f['affected_url']}` | {f['finding_title']} |")
    if "freshness" in c and c["freshness"]["update_queue"]:
        lines += ["", "## Update queue (highest priority first)", "", "| Priority | Age (days) | URL |", "|---|---:|---|"]
        for r in c["freshness"]["update_queue"][:15]:
            lines.append(f"| {r['priority']} ({r['priority_score']}) | {r['age_days']} | `{r['url']}` |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Arabic output on Windows consoles and pipes

    try:
        if cli_workflow.handles(args):
            return cli_workflow.dispatch(args)
        if args.command == "audit":
            if args.dry_run:
                from scripts.core.url_safety import validate_url_syntax

                parsed = validate_url_syntax(args.url)
                payload = {
                    "mode": "Discovery",
                    "dry_run": True,
                    "validated_target": parsed.normalized_url,
                    "scope": args.scope,
                    "max_pages": args.max_pages,
                    "max_depth": args.max_depth,
                    "max_requests": args.max_requests,
                    "max_seconds": args.max_seconds,
                }
                rendered = dumps_deterministic(payload, indent=2) + "\n"
            else:
                report = run_technical_audit(
                    args.url,
                    max_pages=args.max_pages,
                    max_depth=args.max_depth,
                    scope_policy=args.scope,
                    sitemap_urls=args.sitemap,
                    user_agent=args.user_agent,
                    allow_local_targets=args.allow_local_targets,
                    max_requests=args.max_requests,
                    max_execution_seconds=args.max_seconds,
                )
                rendered = (
                    dumps_deterministic(report.to_dict(), indent=2) + "\n"
                    if args.format == "json"
                    else render_markdown_report(report)
                )
                _write_output(rendered, args.output)
                if report.crawl_metadata.get("seed_policy_blocked"):
                    reason = report.crawl_metadata.get("seed_block_reason") or "policy_blocked"
                    raise URLValidationError(
                        f"Seed URL was blocked by safety policy ({reason}); 0 pages fetched. "
                        "Pass --allow-local-targets for controlled local testing.",
                        reason=str(reason),
                    )
                ensure_site_read(report)
                return 0
            _write_output(rendered, args.output)
            return 0

        if args.command == "keywords" and args.kw_action == "analyze":
            recs = _load_keywords_file(args.input_file)
            result = analyze_keywords(recs)
            rendered = (
                _render_keywords_markdown(result)
                if args.format == "markdown"
                else dumps_deterministic(result, indent=2) + "\n"
            )
            _write_output(rendered, args.output)
            return 0

        if args.command == "topics" and args.topic_action == "cluster":
            recs = _load_keywords_file(args.input)
            clusters, unclustered = build_topic_clusters(recs)
            payload = {
                "clusters": [c.to_dict() for c in clusters],
                "unclustered_keywords": unclustered,
            }
            _write_output(dumps_deterministic(payload, indent=2) + "\n", args.output)
            return 0

        if args.command == "competitors" and args.comp_action == "analyze":
            client = _make_client(
                max_requests=max(50, args.max_pages * (len(args.competitor) + 2)),
                max_seconds=120.0,
                allow_local_targets=args.allow_local_targets,
                seed_url=args.domain,
            )
            target_crawl = crawl_site(
                args.domain,
                http_client=client,
                config=CrawlConfig(max_pages=args.max_pages, max_depth=2),
            )
            profiles = []
            for comp_url in args.competitor:
                prof, _ = crawl_competitor_public_content(
                    comp_url,
                    http_client=client,
                    max_pages=args.max_pages,
                )
                profiles.append(prof)
            gap = analyze_competitor_gaps(target_crawl, profiles)
            _write_output(dumps_deterministic(gap.to_dict(), indent=2) + "\n", args.output)
            return 0

        if args.command == "content" and args.content_action == "audit":
            crawl, seeding = _crawl_for_analysis(args)
            res = audit_content(crawl, sitemap_lastmod=(seeding or {}).pop("sitemap_lastmod", None))
            if seeding is not None:
                res["sitemap_seeding"] = seeding
            _write_output(dumps_deterministic(res, indent=2) + "\n", args.output)
            return 0

        if args.command == "content" and args.content_action == "brief":
            brief = generate_content_brief(args.topic, target_audience=args.audience)
            if args.format == "markdown":
                b = brief.to_dict()
                md = (
                    f"# Content Brief: {b['proposed_title']}\n\n"
                    f"- **Primary Keyword:** `{b['primary_keyword']}`\n"
                    f"- **Primary Intent:** `{b['primary_intent']}`\n"
                    f"- **Language:** `{b['language']}`\n"
                    f"- **Audience ({b['audience_confidence']}):** {b['target_audience']}\n\n"
                    "## Suggested Headings\n"
                    + "\n".join(f"- {h}" for h in b["suggested_headings"])
                    + "\n\n## Verification Checklist\n"
                    + "\n".join(f"- [ ] {c}" for c in b["verification_checklist"])
                    + "\n"
                )
                _write_output(md, args.output)
            else:
                _write_output(dumps_deterministic(brief.to_dict(), indent=2) + "\n", args.output)
            return 0

        if args.command == "geo" and args.geo_action == "analyze":
            crawl, seeding = _crawl_for_analysis(args)
            geo = analyze_geo_readiness(crawl)
            geo_out = geo.to_dict()
            if seeding is not None:
                seeding.pop("sitemap_lastmod", None)
                geo_out["sitemap_seeding"] = seeding
            _write_output(dumps_deterministic(geo_out, indent=2) + "\n", args.output)
            return 0

        if args.command == "geo" and args.geo_action == "import-citations":
            res = import_ai_citations(Path(args.input_file))
            _write_output(dumps_deterministic(res, indent=2) + "\n", args.output)
            return 0

        if args.command == "opportunities" and args.opp_action == "report":
            tech = run_technical_audit(
                args.url,
                max_pages=args.max_pages,
                allow_local_targets=args.allow_local_targets,
            )
            ensure_site_read(tech)
            kw_res = analyze_keywords(_load_keywords_file(args.keywords)) if args.keywords else None
            unified = build_unified_opportunities(
                technical_findings=tech.findings,
                keyword_analysis=kw_res,
            )
            _write_output(dumps_deterministic(unified, indent=2) + "\n", args.output)
            return 0

        if args.command == "growth":
            import json as _json

            if args.growth_domain == "links":
                raw = _json.loads(Path(args.input_file).read_text(encoding="utf-8-sig"))
                items = raw.get("candidates", raw) if isinstance(raw, dict) else raw
                res = discover_link_opportunities(items if isinstance(items, list) else [])
                _write_output(dumps_deterministic(res, indent=2) + "\n", args.output)
                return 0
            if args.growth_domain == "pr":
                angles = generate_pr_angles(topic=args.topic, brand_name=args.brand)
                _write_output(
                    dumps_deterministic({"angles": [a.to_dict() for a in angles]}, indent=2) + "\n",
                    args.output,
                )
                return 0
            if args.growth_domain == "repurpose":
                asset = repurpose_content(
                    original_content_ref=args.ref,
                    title=args.title,
                    body_text=args.body,
                    target_format=args.format,
                )
                _write_output(dumps_deterministic(asset.to_dict(), indent=2) + "\n", args.output)
                return 0
            if args.growth_domain == "sxo":
                client = _make_client(
                    max_requests=max(40, args.max_pages * 2),
                    max_seconds=120.0,
                    allow_local_targets=args.allow_local_targets,
                    seed_url=args.url,
                )
                crawl = crawl_site(
                    args.url,
                    http_client=client,
                    config=CrawlConfig(max_pages=args.max_pages, max_depth=2),
                )
                res = assess_sxo_and_cro(crawl)
                _write_output(dumps_deterministic(res, indent=2) + "\n", args.output)
                return 0
            if args.growth_domain == "experiment":
                exp = GrowthExperiment(
                    experiment_id="EXP-0001",
                    objective=args.objective,
                    hypothesis=args.hypothesis,
                    target_pages=tuple(args.target),
                    baseline_evidence="Baseline analytics not yet attached.",
                    proposed_intervention="Define control and variant before approval.",
                    primary_kpi=args.kpi,
                    secondary_kpis=(),
                    guardrail_metrics=("Bounce rate",),
                    expected_direction="increase",
                    required_instrumentation=("First-party analytics event tracking",),
                    sample_requirements="Compute from verified baseline traffic before launch.",
                    status="evidence_required",
                )
                _write_output(dumps_deterministic(exp.to_dict(), indent=2) + "\n", args.output)
                return 0

        if args.command == "providers":
            from integrations.bing.webmaster import BingWebmasterAdapter, IndexNowAdapter
            from integrations.google.ga4 import GA4Adapter
            from integrations.google.gsc import GSCAdapter
            from integrations.google.psi_crux import PSICrUXAdapter

            adapters = [
                GSCAdapter(),
                PSICrUXAdapter(),
                GA4Adapter(),
                BingWebmasterAdapter(),
                IndexNowAdapter(),
            ]
            if args.prov_action == "list":
                payload = {"providers": [a.provider_id for a in adapters]}
                _write_output(dumps_deterministic(payload, indent=2) + "\n", None)
                return 0
            if args.prov_action in {"status", "validate"}:
                items = [
                    {
                        "provider_id": a.provider_id,
                        "capabilities": list(a.capabilities),
                        "requires_auth": a.requires_auth,
                        "health": a.health_check().to_dict(),
                    }
                    for a in adapters
                ]
                payload = {"status": "ok", "live_network_calls_made": False, "providers": items}
                _write_output(dumps_deterministic(payload, indent=2) + "\n", args.output)
                return 0

        if args.command == "import" and args.import_action == "csv":
            from integrations.optional.csv_import import import_csv_dataset

            res = import_csv_dataset(Path(args.input_file), dataset_type=args.dataset)
            _write_output(dumps_deterministic(res.to_dict(), indent=2) + "\n", args.output)
            return 0

        if args.command == "monitor":
            import json as _json
            from scripts.monitoring.drift_compare import compare_snapshots
            from scripts.monitoring.drift_snapshot import (
                create_monitoring_snapshot,
                load_snapshot,
                save_snapshot,
            )

            if args.mon_action == "snapshot":
                raw = _json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
                snap = create_monitoring_snapshot(
                    snapshot_id=args.snapshot_id,
                    site_id=args.site,
                    source_provider=args.provider,
                    pages=raw.get("url_inventory") or raw.get("pages") or [],
                    technical_findings=raw.get("findings") or raw.get("technical_findings") or [],
                    search_performance=raw.get("search_performance"),
                    cwv_observations=raw.get("cwv_observations") or [],
                )
                save_snapshot(snap, Path(args.output))
                _write_output(
                    dumps_deterministic({"status": "saved", "path": args.output, "snapshot_sha256": snap.snapshot_sha256}, indent=2) + "\n",
                    None,
                )
                return 0
            if args.mon_action == "compare":
                base = load_snapshot(Path(args.baseline))
                curr = load_snapshot(Path(args.current))
                diff = compare_snapshots(base, curr)
                _write_output(dumps_deterministic(diff.to_dict(), indent=2) + "\n", args.output)
                return 0

        if args.command == "report" and args.rep_action == "render":
            import json as _json
            from scripts.reporting.render_report import (
                render_json_report,
                render_markdown_unified_report,
                render_standalone_html_report,
            )

            raw = _json.loads(Path(args.input_file).read_text(encoding="utf-8-sig"))
            if args.format == "html":
                rendered = render_standalone_html_report(raw)
            elif args.format == "json":
                rendered = render_json_report(raw)
            else:
                rendered = render_markdown_unified_report(raw)
            _write_output(rendered, args.output)
            return 0

        if args.command == "benchmark":
            import json as _json
            from evals.benchmark_runner import run_benchmark_suite

            if args.bench_action == "run":
                res = run_benchmark_suite(
                    fixture_ids=args.fixture,
                    run_scale_bench=not args.no_scale,
                )
                _write_output(dumps_deterministic(res, indent=2) + "\n", args.output)
                return 0
            if args.bench_action == "summary":
                raw = _json.loads(Path(args.input_file).read_text(encoding="utf-8-sig"))
                summary = {"metrics": raw.get("metrics", {}), "targets_met": raw.get("targets_met", {})}
                _write_output(dumps_deterministic(summary, indent=2) + "\n", None)
                return 0

        if args.command == "eval" and args.eval_action == "routing":
            from evals.routing_eval import evaluate_routing_heldout

            rep = evaluate_routing_heldout(args.dataset)
            _write_output(dumps_deterministic(rep.to_dict(), indent=2) + "\n", args.output)
            return 0

        if args.command == "compat" and args.compat_action == "validate":
            from adapters import validate_all_adapters

            rep = validate_all_adapters()
            _write_output(dumps_deterministic(rep, indent=2) + "\n", args.output)
            return 0

        if args.command == "keywords" and args.kw_action == "arabic":
            from scripts.search.arabic_seo import analyze_arabic_queries

            queries = list(args.query)
            if args.input_file:
                queries += [r.original_query for r in _load_keywords_file(args.input_file)]
            if not queries:
                raise OptivanceError("Provide a keyword file or at least one --query.")
            res = analyze_arabic_queries(queries)
            rendered = (
                _render_arabic_markdown(res) if args.format == "markdown" else dumps_deterministic(res, indent=2) + "\n"
            )
            _write_output(rendered, args.output)
            return 0

        if args.command == "competitors" and args.comp_action == "deep":
            from scripts.search.competitor_deep import (
                analyze_competitors_deep,
                load_rankings_dataset,
                render_competitors_markdown,
            )

            rankings, rejected = (load_rankings_dataset(args.rankings) if args.rankings else ([], []))
            sites = [args.domain, *args.competitor]
            per_site_seconds = args.max_seconds / len(sites)
            crawls = []
            for site_url in sites:
                client = _make_client(
                    max_requests=args.max_pages * 2 + 20,
                    max_seconds=per_site_seconds,
                    allow_local_targets=args.allow_local_targets,
                    seed_url=site_url,
                )
                print(f"[optivance] crawling {site_url}", file=sys.stderr)
                crawls.append(crawl_site(site_url, http_client=client,
                                         config=CrawlConfig(max_pages=args.max_pages, max_depth=args.max_depth)))
            if crawls[0].seed_policy_blocked:
                raise URLValidationError(f"Seed URL was blocked by safety policy ({crawls[0].seed_block_reason}).",
                                         reason=str(crawls[0].seed_block_reason or "policy_blocked"))
            if unread := unread_site_reason(crawls[0]):
                raise SiteNotReadError(sites[0], unread)
            for site_url, c in zip(sites[1:], crawls[1:]):
                if unread := unread_site_reason(c):
                    print(f"[optivance] {site_url} could not be read ({unread}); it is missing from the comparison.", file=sys.stderr)
            rep = analyze_competitors_deep(crawls[0], crawls[1:], rankings=rankings, rankings_rejected=rejected)
            rendered = (
                render_competitors_markdown(rep) if args.format == "markdown" else dumps_deterministic(rep, indent=2) + "\n"
            )
            _write_output(rendered, args.output)
            return 0

        if args.command == "structure" and args.structure_action == "audit":
            from scripts.audits.crawl_budget import read_access_log
            from scripts.core.audit_gate import AuditGate, ExecutionMode
            from scripts.reporting.structure_links import CHECKS as ST_CHECKS
            from scripts.reporting.structure_links import run_structure_checks
            from scripts.reporting.technical_audit import deduplicate_and_prioritize_findings

            log_summary = read_access_log(args.log) if args.log else None
            client = _make_client(max_requests=args.max_pages * 2 + 40, max_seconds=args.max_seconds,
                                  allow_local_targets=args.allow_local_targets, seed_url=args.url)
            audit = run_technical_audit(args.url, http_client=client, max_pages=args.max_pages, max_depth=args.max_depth,
                                        store_content_checks=False, structure_checks=False)
            if audit.crawl_metadata.get("seed_policy_blocked"):
                raise URLValidationError(
                    f"Seed URL was blocked by safety policy ({audit.crawl_metadata.get('seed_block_reason')}). "
                    "Pass --allow-local-targets for controlled local testing.",
                    reason=str(audit.crawl_metadata.get("seed_block_reason") or "policy_blocked"),
                )
            ensure_site_read(audit)
            checks = run_structure_checks(audit.crawl, log_summary=log_summary, only=args.only or ST_CHECKS)
            gate = AuditGate(default_mode=ExecutionMode.DISCOVERY)
            accepted = [f for f in deduplicate_and_prioritize_findings(checks.pop("findings"))
                        if gate.evaluate_finding(f, execution_mode=ExecutionMode.DISCOVERY).allowed]
            if args.schema_dir and "schema" in checks:
                out_dir = Path(args.schema_dir)
                out_dir.mkdir(parents=True, exist_ok=True)
                for i, sug in enumerate(checks["schema"]["suggestions"], start=1):
                    (out_dir / f"{i:03d}-{sug['type']}.json").write_text(sug["jsonld_text"] + "\n", encoding="utf-8")
            result = {"target": args.url, "pages_processed": audit.crawl_metadata.get("pages_processed"),
                      "server_log": "provided" if log_summary else "not_provided", "checks": checks, "findings": accepted}
            rendered = (_render_structure_markdown(result) if args.format == "markdown"
                        else dumps_deterministic(result, indent=2) + "\n")
            _write_output(rendered, args.output)
            return 0

        if args.command == "store" and args.store_action == "audit":
            from scripts.core.audit_gate import AuditGate, ExecutionMode
            from scripts.reporting.store_content import CHECKS, run_store_content_checks
            from scripts.reporting.technical_audit import deduplicate_and_prioritize_findings

            gsc_rows = None
            if args.gsc_csv:
                from integrations.optional.csv_import import import_csv_dataset

                imported = import_csv_dataset(args.gsc_csv, dataset_type="search_performance",
                                              reject_unknown_columns=False)
                if imported.status == "rejected":
                    raise URLValidationError(
                        f"--gsc-csv rejected: {imported.rejected_rows[0]['reason'] if imported.rejected_rows else 'invalid'}",
                        reason="gsc_csv_rejected",
                    )
                gsc_rows = list(imported.rows)
            client = _make_client(max_requests=args.max_pages * 2 + 40 + args.image_checks,
                                  max_seconds=args.max_seconds, allow_local_targets=args.allow_local_targets,
                                  seed_url=args.url)
            audit = run_technical_audit(args.url, http_client=client, max_pages=args.max_pages,
                                        max_depth=args.max_depth, store_content_checks=False)
            if audit.crawl_metadata.get("seed_policy_blocked"):
                raise URLValidationError(
                    f"Seed URL was blocked by safety policy ({audit.crawl_metadata.get('seed_block_reason')}). "
                    "Pass --allow-local-targets for controlled local testing.",
                    reason=str(audit.crawl_metadata.get("seed_block_reason") or "policy_blocked"),
                )
            ensure_site_read(audit)
            checks = run_store_content_checks(
                audit.crawl, http_client=client, sitemap_lastmod=audit.sitemap_lastmod,
                image_size_checks=args.image_checks, gsc_rows=gsc_rows, only=args.only or CHECKS,
            )
            gate = AuditGate(default_mode=ExecutionMode.DISCOVERY)
            accepted = [f for f in deduplicate_and_prioritize_findings(checks.pop("findings"))
                        if gate.evaluate_finding(f, execution_mode=ExecutionMode.DISCOVERY).allowed]
            result = {
                "target": args.url,
                "pages_processed": audit.crawl_metadata.get("pages_processed"),
                "search_console": "provided" if gsc_rows is not None else "not_provided",
                "checks": checks,
                "findings": accepted,
            }
            rendered = (_render_store_markdown(result) if args.format == "markdown"
                        else dumps_deterministic(result, indent=2) + "\n")
            _write_output(rendered, args.output)
            return 0

        if args.command == "geo" and args.geo_action in {"discoverability", "visibility"}:
            from scripts.ai_visibility.ai_discoverability import analyze_ai_discoverability, fetch_llms_txt

            crawl, seeding = _crawl_for_analysis(args)
            llms = None
            if not getattr(args, "no_llms_txt", False):
                llms = fetch_llms_txt(args.url, _make_client(max_requests=2, max_seconds=30.0,
                                                             allow_local_targets=args.allow_local_targets,
                                                             seed_url=args.url))
            disc = analyze_ai_discoverability(crawl, llms_txt=llms)
            if seeding is not None:
                seeding.pop("sitemap_lastmod", None)
                disc["sitemap_seeding"] = seeding
            if args.geo_action == "discoverability":
                _write_output(dumps_deterministic(disc, indent=2) + "\n", args.output)
                return 0
            from scripts.ai_visibility.ai_tracker import build_tracker_report, load_store

            observed = (
                build_tracker_report(load_store(args.store), site=args.url, brand_names=args.brand, period_days=args.days)
                if args.store else {
                    "section": "observed_ai_presence",
                    "visibility_status": "not_observed",
                    "reason": "No AI Tracker store supplied; readiness alone says nothing about actual citations.",
                }
            )
            res = {
                "report": "ai_visibility",
                "readiness": disc,
                "observed_presence": observed,
                "how_to_read": (
                    "readiness = can answer engines reach, read and quote the site (crawl-based heuristic). "
                    "observed_presence = was the site actually cited in recorded tests. They are independent."
                ),
            }
            _write_output(dumps_deterministic(res, indent=2) + "\n", args.output)
            return 0

        if args.command == "geo" and args.geo_action == "tracker":
            import json as _json
            from scripts.ai_visibility import ai_tracker as trk

            if args.tracker_action == "init":
                prompts = list(args.prompt)
                if args.prompts_file:
                    prompts += [ln.strip() for ln in Path(args.prompts_file).read_text(encoding="utf-8-sig").splitlines()]
                plan = trk.create_plan(site=args.site, prompts=prompts, platforms=args.platform or ["chatgpt", "gemini"],
                                       locale=args.locale, brand_names=args.brand, competitors=args.competitor)
                Path(args.output).write_text(_json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
                _write_output(dumps_deterministic({"status": "saved", "path": args.output,
                                                   "prompts": len(plan["prompts"])}, indent=2) + "\n", None)
                return 0
            if args.tracker_action == "record":
                raw = _json.loads(Path(args.input).read_text(encoding="utf-8-sig"))
                items = raw.get("observations", raw) if isinstance(raw, dict) else raw
                res = trk.record_observations(args.store, items if isinstance(items, list) else [items])
                _write_output(dumps_deterministic(res, indent=2) + "\n", None)
                return 0 if not res["rejected"] else 2
            if args.tracker_action == "run":
                plan = _json.loads(Path(args.plan).read_text(encoding="utf-8-sig"))
                platform = "chatgpt" if args.provider == "openai" else "gemini"
                todo = [p for p in plan.get("prompts", []) if platform in (p.get("platforms") or [platform])]
                if args.limit:
                    todo = todo[: args.limit]
                ev_dir = args.evidence_dir or (args.store + ".evidence")
                records, errors = [], []
                for p in todo:
                    try:
                        records.append(trk.run_api_test(provider=args.provider, prompt=p["prompt"], model=args.model,
                                                        locale=p.get("locale", ""), prompt_id=p.get("id", ""),
                                                        evidence_dir=ev_dir))
                        print(f"[optivance] tracker: {p.get('id')} done", file=sys.stderr)
                    except Exception as exc:  # noqa: BLE001 - keep going, report at the end
                        errors.append({"prompt_id": p.get("id"), "error": str(exc)[:300]})
                res = trk.record_observations(args.store, records)
                res["api_errors"] = errors
                _write_output(dumps_deterministic(res, indent=2) + "\n", None)
                return 0 if not errors else 2
            if args.tracker_action == "report":
                rep = trk.build_tracker_report(trk.load_store(args.store), site=args.site, brand_names=args.brand,
                                               competitors=args.competitor, period_days=args.days)
                rendered = (trk.render_tracker_markdown(rep) if args.format == "markdown"
                            else dumps_deterministic(rep, indent=2) + "\n")
                _write_output(rendered, args.output)
                return 0

        if args.command == "monitor" and args.mon_action == "watch":
            from scripts.monitoring.site_watch import render_watch_markdown, run_watch

            audit = run_technical_audit(
                args.url,
                max_pages=args.max_pages,
                max_depth=args.max_depth,
                sitemap_urls=args.sitemap,
                allow_local_targets=args.allow_local_targets,
                max_requests=args.max_pages * 2 + 30,
                max_execution_seconds=args.max_seconds,
                extra_seed_urls=args.important,
            )
            if audit.crawl_metadata.get("seed_policy_blocked"):
                raise URLValidationError(
                    f"Seed URL was blocked by safety policy ({audit.crawl_metadata.get('seed_block_reason')}).",
                    reason=str(audit.crawl_metadata.get("seed_block_reason") or "policy_blocked"),
                )
            res = run_watch(audit, args.store, important_urls=args.important)
            rendered = render_watch_markdown(res) if args.format == "markdown" else dumps_deterministic(res, indent=2) + "\n"
            _write_output(rendered, args.output)
            summary = res.get("summary", {})
            if args.fail_on == "critical" and summary.get("CRITICAL"):
                return 3
            if args.fail_on == "warning" and (summary.get("CRITICAL") or summary.get("WARNING")):
                return 3
            return 0

        if args.command == "clients":
            import json as _json
            from scripts.clients.portfolio import EXAMPLE_CONFIG, load_config, run_portfolio

            if args.clients_action == "init":
                Path(args.output).write_text(_json.dumps(EXAMPLE_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
                _write_output(dumps_deterministic({"status": "saved", "path": args.output}, indent=2) + "\n", None)
                return 0
            if args.clients_action == "run":
                cfg = load_config(args.config)
                ov = run_portfolio(cfg, args.out, only=args.only or None, period=args.period,
                                   allow_local_targets=args.allow_local_targets,
                                   progress=lambda m: print(f"[optivance] {m}", file=sys.stderr))
                brief = {k: ov.get(k) for k in ("period", "clients_total", "clients_ok", "clients_with_critical",
                                                "overview_html", "overview_pdf")}
                _write_output(dumps_deterministic(brief, indent=2) + "\n", None)
                return 0 if ov["clients_ok"] == ov["clients_total"] else 2

        if args.command == "gui":
            from scripts.gui.server import serve

            serve(port=args.port, open_browser=not args.no_browser)
            return 0

    except OptivanceError as exc:
        emit_error(exc)
        return exc.exit_code
    return 1


if __name__ == "__main__":
    sys.exit(main())
