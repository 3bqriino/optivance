"""AI answer-engine discoverability (readiness) audit: can ChatGPT, Gemini, Claude and
Perplexity find, read, and quote this site? (stdlib only)

This module measures *readiness* only. Whether a site is actually cited in AI answers is an
observation that must come from recorded tests (see ``ai_tracker``). The two are reported in
separate sections and are never blended into one number.

Engine mapping used here (documented crawler roles):
- ChatGPT search: OAI-SearchBot (index for citations) and ChatGPT-User (live fetch).
- Gemini and Google AI Overviews / AI Mode: Googlebot. Google-Extended controls training only.
- Claude: Claude-SearchBot (search) and Claude-User (live fetch).
- Perplexity: PerplexityBot (index) and Perplexity-User (live fetch).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from scripts.core.http_client import SafeHTTPClient
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult, is_redirect_alias
from scripts.discovery.robots_parser import RobotsTxtParser

DISCOVERABILITY_VERSION = "1.0.0"

ENGINE_CRAWLERS: dict[str, dict[str, tuple[str, ...]]] = {
    "chatgpt": {"index": ("OAI-SearchBot",), "live_fetch": ("ChatGPT-User",), "training_only": ("GPTBot",)},
    "gemini_and_ai_overviews": {"index": ("Googlebot",), "live_fetch": (), "training_only": ("Google-Extended",)},
    "claude": {"index": ("Claude-SearchBot",), "live_fetch": ("Claude-User",), "training_only": ("ClaudeBot",)},
    "perplexity": {"index": ("PerplexityBot",), "live_fetch": ("Perplexity-User",), "training_only": ()},
    "copilot_bing": {"index": ("Bingbot",), "live_fetch": (), "training_only": ()},
}

_QUESTION_RE = re.compile(
    r"(\?|؟)\s*$|^(how|what|why|when|where|who|which|can|is|are|does|do|should)\b|"
    r"^(كيف|ما|ماذا|لماذا|متى|اين|أين|هل|ازاي|إزاي|ايه|إيه|ليه|فين|امتى|كم|بكام|شلون|وين)\s",
    re.I,
)
_DATE_TEXT_RE = re.compile(r"\b20[1-3][0-9]-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])\b")
_FILLER_LEAD_RE = re.compile(r"^(in this (article|post|guide)|welcome|في هذا المقال|في هذه المقالة|اهلا|أهلا)", re.I)
_SNIPPET_BLOCKERS = ("nosnippet", "max-snippet:0", "noindex", "none")
_LISTING_TYPES = {"CollectionPage", "ItemList", "SearchResultsPage"}
_ARTICLE_TYPES = {"Article", "NewsArticle", "BlogPosting", "TechArticle", "HowTo", "FAQPage", "QAPage", "Product",
                  "Service", "Recipe", "Review"}
# Checks that only make sense on article-like pages; listing/category pages skip them.
_ARTICLE_ONLY_CHECKS = ("question_led_sections_with_direct_answers", "date_signal", "author_or_publisher_signal")


def _is_org_type(t: str) -> bool:
    return t.endswith("Organization") or t in {"Corporation", "LocalBusiness", "ProfessionalService", "Store",
                                              "OnlineStore", "WebSite"} or t.endswith("Business")


def _jsonld_nodes(page: CrawledPage) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    ext = page.extracted
    if ext is None:
        return nodes

    def walk(n: Any) -> None:
        if isinstance(n, dict):
            nodes.append(n)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    for block in ext.json_ld_blocks:
        try:
            walk(json.loads(block))
        except (ValueError, TypeError):
            continue
    return nodes


def _types(nodes: list[dict[str, Any]]) -> set[str]:
    out: set[str] = set()
    for n in nodes:
        t = n.get("@type")
        for v in (t if isinstance(t, list) else [t]):
            if isinstance(v, str):
                out.add(v)
    return out


@dataclass(frozen=True)
class PageDiscoverability:
    url: str
    checks: dict[str, bool]
    question_headings: int
    question_headings_with_direct_answer: int
    external_reference_links: int
    word_count_in_raw_html: int
    schema_types: tuple[str, ...]
    blocked_for: tuple[str, ...]
    fixes: tuple[str, ...]
    not_applicable: tuple[str, ...] = ()

    @property
    def score(self) -> float:
        return round(100.0 * sum(self.checks.values()) / len(self.checks), 1) if self.checks else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": redact_url(self.url),
            "readiness_score": self.score,
            "checks": dict(self.checks),
            "question_headings": self.question_headings,
            "question_headings_with_direct_answer": self.question_headings_with_direct_answer,
            "external_reference_links": self.external_reference_links,
            "word_count_in_raw_html": self.word_count_in_raw_html,
            "schema_types": list(self.schema_types),
            "blocked_for_engines": list(self.blocked_for),
            "not_applicable_checks": list(self.not_applicable),
            "fixes": list(self.fixes),
        }


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def evaluate_page(page: CrawledPage, robots: RobotsTxtParser | None) -> PageDiscoverability | None:
    ext = page.extracted
    if ext is None or page.http_status != 200 or "html" not in (page.content_type or "text/html").lower():
        return None
    nodes = _jsonld_nodes(page)
    types = _types(nodes)
    robots_tokens = {t.split(":", 1)[-1].strip() if t.startswith(("googlebot:", "bingbot:")) else t for t in ext.meta_robots}
    robots_tokens |= {t.strip().lower() for v in page.x_robots_tag for t in v.split(",")}

    blocked: list[str] = []
    if robots is not None:
        for engine, roles in ENGINE_CRAWLERS.items():
            bots = roles["index"] + roles["live_fetch"]
            if bots and not any(robots.can_fetch(page.final_url or page.url, user_agent=b).allowed for b in bots):
                blocked.append(engine)

    q_sections = [(h, lead) for lvl, h, lead in ext.heading_sections if _QUESTION_RE.search(h.strip())]
    q_headings = sum(1 for h in ext.headings if 2 <= h.level <= 4 and _QUESTION_RE.search(h.text.strip()))
    direct = sum(1 for _, lead in q_sections if 40 <= len(lead) and not _FILLER_LEAD_RE.search(lead))
    opening = ext.visible_text_sample[:400]
    host = _host(page.final_url or page.url)
    ext_links = sum(
        1 for l in ext.links if l.resolved_url and _host(l.resolved_url) and _host(l.resolved_url) != host
        and not l.is_nofollow
    )
    has_date = (
        any(isinstance(n.get("datePublished") or n.get("dateModified"), str) for n in nodes)
        or bool(ext.time_datetimes)
        or bool(_DATE_TEXT_RE.search(ext.visible_text_sample))
    )
    has_author = any(n.get("author") for n in nodes) or any(isinstance(n.get("publisher"), dict) for n in nodes)
    snippet_blocked = bool(robots_tokens & set(_SNIPPET_BLOCKERS))

    checks = {
        "indexable_and_crawlable": page.indexability == "indexable" and page.crawlability == "crawlable",
        "answer_engines_allowed_in_robots": not blocked,
        "snippets_allowed": not snippet_blocked,
        "content_in_raw_html": ext.visible_text_word_count >= 150,
        "clear_h1": any(h.level == 1 and h.text.strip() for h in ext.headings),
        "question_led_sections_with_direct_answers": direct >= 1,
        "opening_summary": len(opening) >= 120 or bool(ext.meta_descriptions and ext.meta_descriptions[0].strip()),
        "cites_external_sources": ext_links >= 1,
        "date_signal": has_date,
        "author_or_publisher_signal": has_author,
        "structured_data": bool(types or ext.microdata_items),
        "lists_or_tables": (ext.list_count + ext.table_count) >= 1,
    }
    is_listing = bool(types & _LISTING_TYPES) and not (types & _ARTICLE_TYPES)
    na = tuple(k for k in _ARTICLE_ONLY_CHECKS if is_listing)
    for k in na:
        checks.pop(k)
    fixes: list[str] = []
    if not checks["indexable_and_crawlable"]:
        fixes.append("Make the page indexable (remove noindex / robots block) before anything else.")
    if blocked:
        fixes.append("robots.txt blocks the crawlers these engines use for citations: " + ", ".join(blocked) + ".")
    if snippet_blocked:
        fixes.append("Remove nosnippet / max-snippet:0: Google uses snippet rules for AI Overviews and AI Mode.")
    if not checks["content_in_raw_html"]:
        fixes.append("Main content is thin in the raw HTML; most AI crawlers do not run JavaScript. Server-render it.")
    if not checks.get("question_led_sections_with_direct_answers", True):
        fixes.append("Add H2/H3 sections phrased as the user's question, each answered in its first 1-2 sentences.")
    if not checks["cites_external_sources"]:
        fixes.append("Link the primary sources behind your facts and numbers.")
    if not checks.get("date_signal", True):
        fixes.append("Show a published / last-updated date (and datePublished/dateModified in JSON-LD).")
    if not checks.get("author_or_publisher_signal", True):
        fixes.append("Name the author or publishing organization (Person/Organization in JSON-LD).")
    if not checks["structured_data"]:
        fixes.append("Add accurate Schema.org JSON-LD for the page type (Article, FAQPage, Product, Service...).")
    return PageDiscoverability(
        url=page.url,
        checks=checks,
        question_headings=q_headings,
        question_headings_with_direct_answer=direct,
        external_reference_links=ext_links,
        word_count_in_raw_html=ext.visible_text_word_count,
        schema_types=tuple(sorted(types)),
        blocked_for=tuple(blocked),
        fixes=tuple(fixes),
        not_applicable=na,
    )


def fetch_llms_txt(seed_url: str, http_client: SafeHTTPClient) -> dict[str, Any]:
    parts = urlsplit(seed_url)
    url = f"{parts.scheme}://{parts.netloc}/llms.txt"
    try:
        resp = http_client.get(url)
    except Exception as exc:  # noqa: BLE001 - any fetch failure is reported, not raised
        return {"url": url, "status": "fetch_failed", "reason": type(exc).__name__}
    status = getattr(resp, "status", None) or getattr(resp, "status_code", None)
    body = getattr(resp, "body", b"") or b""
    if status == 200 and body.strip():
        text = body.decode("utf-8", errors="replace")
        return {"url": url, "status": "present", "lines": text.count("\n") + 1,
                "links": len(re.findall(r"\]\((https?://[^)]+)\)", text))}
    return {"url": url, "status": "absent", "http_status": status}


def analyze_ai_discoverability(
    crawl: CrawlResult,
    *,
    robots_parser: RobotsTxtParser | None = None,
    llms_txt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    robots = robots_parser
    if robots is None and crawl.robots_results:
        robots = next(iter(crawl.robots_results.values())).parser

    page_results = [r for r in (evaluate_page(crawl.pages[u], robots) for u in sorted(crawl.pages)
                                if not is_redirect_alias(crawl, u)) if r]

    engines: dict[str, Any] = {}
    for engine, roles in ENGINE_CRAWLERS.items():
        def _allowed(bots: tuple[str, ...]) -> dict[str, bool] | None:
            if robots is None:
                return None
            return {b: robots.can_fetch("/", user_agent=b).allowed for b in bots}

        idx = _allowed(roles["index"])
        live = _allowed(roles["live_fetch"])
        train = _allowed(roles["training_only"])
        if idx is None:
            status = "not_evaluated"
        elif all(idx.values()) and (not live or all(live.values())):
            status = "open"
        elif any(idx.values()) or (live and any(live.values())):
            status = "partially_blocked"
        else:
            status = "blocked"
        engines[engine] = {
            "status": status,
            "index_crawlers": idx,
            "live_fetch_crawlers": live,
            "training_only_crawlers": train,
            "pages_blocked": sum(1 for r in page_results if engine in r.blocked_for),
        }

    faq_pages = [
        r for r in page_results
        if {"FAQPage", "QAPage"} & set(r.schema_types) or r.question_headings_with_direct_answer >= 3
    ]
    home_nodes = []
    seed = crawl.pages.get(crawl.seed_url) or next(iter(crawl.pages.values()), None)
    if seed is not None:
        home_nodes = _jsonld_nodes(seed)
    home_types = _types(home_nodes)
    same_as = sorted({s for n in home_nodes for s in (n.get("sameAs") or []) if isinstance(s, str)})

    n = len(page_results)
    check_rates: dict[str, float] = {}
    keys = sorted({k for r in page_results for k in r.checks})
    for key in keys:
        applicable = [r for r in page_results if key in r.checks]
        if applicable:
            check_rates[key] = round(sum(1 for r in applicable if r.checks[key]) / len(applicable), 3)
    site_score = round(sum(r.score for r in page_results) / n, 1) if n else 0.0

    site_checks = {
        "xml_sitemap_found": bool(crawl.sitemap_urls) or bool(getattr(robots, "sitemaps", ())),
        "organization_or_website_schema_on_home": any(_is_org_type(t) for t in home_types),
        "sameAs_profiles_on_home": bool(same_as),
        "faq_or_answer_pages": len(faq_pages) > 0,
        "llms_txt": (llms_txt or {}).get("status") == "present",
    }
    priorities: list[dict[str, Any]] = []
    for engine, info in engines.items():
        if info["status"] in {"blocked", "partially_blocked"}:
            priorities.append({"priority": 1, "fix": f"robots.txt limits {engine} citation crawlers.", "engine": engine})
    for key, label in (
        ("snippets_allowed", "Pages block snippets (nosnippet / max-snippet:0)."),
        ("content_in_raw_html", "Pages have little content in raw HTML (JS-rendered)."),
        ("question_led_sections_with_direct_answers", "Few pages answer questions directly under question headings."),
        ("cites_external_sources", "Pages rarely cite external sources."),
        ("date_signal", "Pages lack visible / structured dates."),
        ("structured_data", "Pages lack structured data."),
    ):
        rate = check_rates.get(key)
        if rate is not None and rate < 0.6:
            priorities.append({"priority": 2, "fix": label, "share_of_pages_passing": rate})
    if not site_checks["faq_or_answer_pages"]:
        priorities.append({"priority": 2, "fix": "No FAQ / answer pages found: build pages around real customer questions."})
    if not site_checks["organization_or_website_schema_on_home"]:
        priorities.append({"priority": 3, "fix": "Add Organization (or LocalBusiness) + WebSite JSON-LD to the home page."})
    if not site_checks["llms_txt"]:
        priorities.append({"priority": 4, "fix": "Optional: publish /llms.txt (emerging convention; no engine guarantees use)."})

    return {
        "report_version": DISCOVERABILITY_VERSION,
        "section": "ai_discoverability_readiness",
        "what_this_measures": (
            "Whether answer engines CAN find, read and quote the pages. It does not show whether they DO; "
            "that comes only from recorded AI Tracker tests."
        ),
        "readiness_score": site_score,
        "pages_evaluated": n,
        "engines": engines,
        "site_checks": site_checks,
        "llms_txt": llms_txt or {"status": "not_checked"},
        "check_pass_rates": check_rates,
        "faq_or_answer_pages": [redact_url(r.url) for r in faq_pages[:25]],
        "same_as_profiles": same_as[:20],
        "priorities": sorted(priorities, key=lambda p: p["priority"]),
        "pages": [r.to_dict() for r in sorted(page_results, key=lambda r: (r.score, r.url))],
        "disclaimer": (
            "Internal Optivance readiness heuristic. Meeting these checks does not guarantee inclusion or "
            "citation in any AI answer; engines do not publish their selection criteria."
        ),
    }
