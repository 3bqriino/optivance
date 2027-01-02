"""Controlled, bounded, robots-aware BFS crawler built on Phase 3 SafeHTTPClient (stdlib only).

Security & architecture invariants:
- Every outbound HTTP request uses Phase 3 ``SafeHTTPClient`` (DNS-pinned, proxy-isolated).
- Explicit crawl scope policy: ``same_origin`` (default) or ``same_host``; subdomains are
  NEVER treated as internal automatically unless explicitly listed in ``allowed_hosts``.
- Enforces clean-room RFC 9309 ``robots.txt`` rules (fail-closed on 5xx/unreachable).
- Preserves strict ADR-004 crawlability vs. indexability separation (robots-blocked URLs
  always emit ``indexability="unknown"`` unless an out-of-band GSC verdict is supplied).
- Wraps all fetched HTML in Phase 3 ``UntrustedContent`` envelopes.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from scripts.core.errors import BudgetExceededError, HttpClientError, URLValidationError
from scripts.core.http_client import SafeHTTPClient
from scripts.core.trust_boundaries import TrustLevel, UntrustedContent, wrap_untrusted_content
from scripts.core.url_safety import validate_url_syntax
from scripts.crawler.html_extract import ExtractedHTML, extract_html_signals, parse_link_header
from scripts.crawler.link_graph import LinkEdge, LinkGraph, LinkGraphAnalysis, build_link_graph
from scripts.discovery.robots_parser import (
    DEFAULT_ROBOTS_USER_AGENT,
    RobotsFetchResult,
    RobotsTxtParser,
    fetch_and_parse_robots,
)
from scripts.discovery.url_discovery import URLInventoryBuilder, normalize_url


@dataclass(frozen=True)
class CrawlConfig:
    """Bounded crawler configuration with conservative defaults."""

    max_pages: int = 50
    max_depth: int = 3
    scope_policy: str = "same_origin"  # "same_origin" | "same_host"
    allowed_hosts: tuple[str, ...] = ()
    respect_robots_txt: bool = True
    user_agent: str = DEFAULT_ROBOTS_USER_AGENT
    strip_tracking_params: bool = True
    trailing_slash_policy: str = "preserve"
    deep_page_threshold: int = 4

    def __post_init__(self) -> None:
        if self.max_pages < 1:
            raise ValueError("max_pages must be >= 1")
        if self.max_depth < 0:
            raise ValueError("max_depth must be >= 0")
        if self.scope_policy not in {"same_origin", "same_host"}:
            raise ValueError("scope_policy must be 'same_origin' or 'same_host'")


def is_url_in_scope(
    candidate_url: str,
    *,
    seed_origin: str,
    seed_hostname: str,
    scope_policy: str = "same_origin",
    allowed_hosts: tuple[str, ...] = (),
) -> bool:
    """Return True iff ``candidate_url`` falls within the explicit crawl scope."""
    try:
        parsed = validate_url_syntax(candidate_url)
    except URLValidationError:
        return False

    explicit = {h.lower() for h in allowed_hosts}
    if parsed.hostname in explicit:
        return True
    if scope_policy == "same_origin":
        return parsed.origin == seed_origin
    if scope_policy == "same_host":
        return parsed.hostname == seed_hostname
    return False


@dataclass
class CrawledPage:
    """Observed technical SEO data for a single URL."""

    url: str
    final_url: str
    discovery_sources: list[str]
    crawl_depth: int | None
    http_status: int | None
    crawlability: str
    indexability: str
    redirect_chain: list[str] = field(default_factory=list)
    redirect_status_codes: list[int] = field(default_factory=list)
    robots_txt_allowed: bool | None = None
    robots_reason: str = ""
    meta_robots: list[str] = field(default_factory=list)
    x_robots_tag: list[str] = field(default_factory=list)
    html_canonicals: list[str] = field(default_factory=list)
    http_canonicals: list[str] = field(default_factory=list)
    http_hreflangs: list[tuple[str, str]] = field(default_factory=list)
    content_type: str = ""
    content_encoding: str | None = None
    cache_control: str | None = None
    response_bytes: int = 0
    elapsed_ms: float = 0.0
    content_hash: str | None = None
    extracted: ExtractedHTML | None = None
    untrusted_envelope: UntrustedContent | None = None
    error_reason: str | None = None
    observed_at: str = ""


@dataclass
class CrawlResult:
    """Complete result of a bounded site crawl."""

    seed_url: str
    pages: dict[str, CrawledPage]
    inventory_records: list[dict[str, Any]]
    robots_results: dict[str, RobotsFetchResult]
    link_graph: LinkGraph
    link_analysis: LinkGraphAnalysis
    sitemap_urls: set[str]
    sitemap_hreflangs: dict[str, list[tuple[str, str]]]
    stopped_reason: str
    warnings: list[str] = field(default_factory=list)
    seed_policy_blocked: bool = False
    seed_block_reason: str | None = None


def _has_noindex(directives: list[str]) -> bool:
    for item in directives:
        for tok in item.lower().replace(";", ",").split(","):
            clean = tok.strip()
            if clean == "noindex" or clean.endswith(":noindex"):
                return True
    return False


def _classify_indexability(
    *,
    crawlability: str,
    http_status: int | None,
    meta_robots: list[str],
    x_robots_tag: list[str],
    final_url: str,
    declared_canonical: str | None,
) -> str:
    """Determine indexability strictly independent from crawlability (ADR-004)."""
    if crawlability in {"blocked_by_robots", "unreachable", "error", "unknown"}:
        return "unknown"
    if http_status is None:
        return "unknown"
    if http_status != 200:
        return "non_200"
    if _has_noindex(meta_robots) or _has_noindex(x_robots_tag):
        return "noindex"
    if declared_canonical:
        try:
            norm_canon = normalize_url(declared_canonical)
            norm_final = normalize_url(final_url)
            if norm_canon != norm_final:
                return "canonicalized_elsewhere"
        except URLValidationError:
            pass
    return "indexable"


def is_redirect_alias(crawl: CrawlResult, url: str) -> bool:
    """True when ``url`` redirects to another page of the same crawl.

    Its content belongs to the destination, so content checks must not count it as a second page.
    """
    page = crawl.pages[url]
    target = crawl.pages.get(page.final_url or url)
    return bool(page.redirect_chain) and page.final_url != url and target is not None and target.http_status == 200


def unread_site_reason(crawl: CrawlResult) -> str | None:
    """Why no page could be read, or ``None`` when at least one page returned HTTP 200.

    Without a single readable page there is no evidence, so callers must not show a score.
    """
    if any(p.http_status == 200 for p in crawl.pages.values()):
        return None
    if crawl.seed_policy_blocked:
        return str(crawl.seed_block_reason or "policy_blocked")
    for p in sorted(crawl.pages.values(), key=lambda p: p.crawl_depth or 0):
        if p.http_status:
            return f"http_{p.http_status}"
        if p.crawlability == "blocked_by_robots":
            return "blocked_by_robots"
        if p.error_reason:
            return p.error_reason
    return "no_response"


def crawl_site(
    seed_url: str,
    *,
    http_client: SafeHTTPClient,
    config: CrawlConfig | None = None,
    extra_seed_urls: list[str] | None = None,
    sitemap_urls: list[str] | None = None,
    sitemap_hreflangs: dict[str, list[tuple[str, str]]] | None = None,
    robots_override: RobotsTxtParser | None = None,
) -> CrawlResult:
    """Run a deterministic, bounded BFS crawl starting from ``seed_url``."""
    cfg = config or CrawlConfig()
    norm_seed = normalize_url(
        seed_url,
        strip_tracking_params=cfg.strip_tracking_params,
        trailing_slash_policy=cfg.trailing_slash_policy,
    )
    seed_parsed = validate_url_syntax(norm_seed)

    inventory = URLInventoryBuilder(
        strip_tracking_params=cfg.strip_tracking_params,
        trailing_slash_policy=cfg.trailing_slash_policy,
    )
    inventory.add(norm_seed, source="seed")

    seed_set: set[str] = {norm_seed}
    queue: deque[tuple[str, int]] = deque([(norm_seed, 0)])
    queued: set[str] = {norm_seed}

    for extra in extra_seed_urls or []:
        try:
            n_extra = normalize_url(
                extra,
                strip_tracking_params=cfg.strip_tracking_params,
                trailing_slash_policy=cfg.trailing_slash_policy,
            )
        except URLValidationError:
            continue
        if is_url_in_scope(
            n_extra,
            seed_origin=seed_parsed.origin,
            seed_hostname=seed_parsed.hostname,
            scope_policy=cfg.scope_policy,
            allowed_hosts=cfg.allowed_hosts,
        ):
            inventory.add(n_extra, source="user_supplied")
            seed_set.add(n_extra)
            if n_extra not in queued:
                queued.add(n_extra)
                queue.append((n_extra, 0))

    known_sitemap_urls: set[str] = set()
    for sm_url in sitemap_urls or []:
        try:
            n_sm = normalize_url(
                sm_url,
                strip_tracking_params=cfg.strip_tracking_params,
                trailing_slash_policy=cfg.trailing_slash_policy,
            )
        except URLValidationError:
            continue
        if is_url_in_scope(
            n_sm,
            seed_origin=seed_parsed.origin,
            seed_hostname=seed_parsed.hostname,
            scope_policy=cfg.scope_policy,
            allowed_hosts=cfg.allowed_hosts,
        ):
            inventory.add(n_sm, source="sitemap")
            known_sitemap_urls.add(n_sm)
            if n_sm not in queued:
                queued.add(n_sm)
                queue.append((n_sm, 1))

    robots_cache: dict[str, RobotsFetchResult] = {}
    if robots_override is not None:
        robots_cache[seed_parsed.origin] = RobotsFetchResult(
            robots_url=f"{seed_parsed.origin}/robots.txt",
            parser=robots_override,
        )

    def _get_robots(url_origin: str, sample_url: str) -> RobotsTxtParser:
        if url_origin not in robots_cache:
            robots_cache[url_origin] = fetch_and_parse_robots(
                sample_url,
                http_client=http_client,
            )
        return robots_cache[url_origin].parser

    pages: dict[str, CrawledPage] = {}
    edges: list[LinkEdge] = []
    warnings: list[str] = []
    fetched_count = 0
    stopped_reason = "queue_exhausted"
    seed_policy_blocked = False
    seed_block_reason: str | None = None

    while queue:
        if fetched_count >= cfg.max_pages:
            stopped_reason = "max_pages_reached"
            warnings.append(f"Crawl stopped after reaching max_pages={cfg.max_pages}.")
            break

        current_url, depth = queue.popleft()
        if current_url in pages:
            continue
        if depth > cfg.max_depth:
            continue

        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        entry = inventory.get(current_url)
        sources = list(entry.discovery_sources) if entry else ["user_supplied"]
        cur_parsed = validate_url_syntax(current_url)

        # 1. Enforce RFC 9309 robots.txt before fetching
        robots_allowed: bool | None = None
        robots_reason = ""
        if cfg.respect_robots_txt:
            r_parser = _get_robots(cur_parsed.origin, current_url)
            ev = r_parser.can_fetch(current_url, user_agent=cfg.user_agent)
            robots_allowed = ev.allowed
            robots_reason = ev.reason
            if not ev.allowed:
                # Surface policy-blocked robots retrieval clearly (OPT-05)
                r_meta = r_parser.to_metadata()
                r_status = str(r_meta.get("fetch_status", ""))
                is_policy_block = any(
                    tok in r_status.lower() or tok in robots_reason.lower()
                    for tok in ("ssrf", "non_public_ip", "metadata", "policy", "validation")
                )
                if current_url == norm_seed and is_policy_block:
                    seed_policy_blocked = True
                    seed_block_reason = r_status or robots_reason or "policy_blocked"
                    warnings.append(
                        f"Seed URL blocked by SSRF/safety policy during robots.txt check ({seed_block_reason}). "
                        "Use --allow-local-targets (or OPTIVANCE_LOCAL_TARGETS) for controlled local testing."
                    )
                # ADR-004: blocked_by_robots or unreachable -> indexability MUST be "unknown"
                pages[current_url] = CrawledPage(
                    url=current_url,
                    final_url=current_url,
                    discovery_sources=sources,
                    crawl_depth=depth,
                    http_status=None,
                    crawlability=ev.crawlability,
                    indexability="unknown",
                    robots_txt_allowed=False if ev.crawlability == "blocked_by_robots" else None,
                    robots_reason=robots_reason,
                    error_reason=seed_block_reason if is_policy_block else None,
                    observed_at=now_iso,
                )
                continue

        # 2. Fetch page exclusively via Phase 3 SafeHTTPClient
        fetched_count += 1
        try:
            resp = http_client.get(current_url, follow_redirects=True)
        except BudgetExceededError as exc:
            stopped_reason = f"budget_exceeded:{exc.budget_type}"
            warnings.append(f"Crawl stopped due to budget exhaustion ({exc.budget_type}).")
            pages[current_url] = CrawledPage(
                url=current_url,
                final_url=current_url,
                discovery_sources=sources,
                crawl_depth=depth,
                http_status=None,
                crawlability="unreachable",
                indexability="unknown",
                robots_txt_allowed=robots_allowed,
                robots_reason=robots_reason,
                error_reason=f"budget_exceeded:{exc.budget_type}",
                observed_at=now_iso,
            )
            break
        except (URLValidationError, HttpClientError) as exc:
            reason = getattr(exc, "reason", exc.error_code)
            is_policy = isinstance(exc, URLValidationError)
            crawl_state = "error" if is_policy else "unreachable"
            if current_url == norm_seed:
                if is_policy:
                    seed_policy_blocked = True
                    seed_block_reason = str(reason)
                    warnings.append(
                        f"Seed URL blocked by safety policy ({reason}). "
                        "Use --allow-local-targets for controlled local testing."
                    )
                else:
                    warnings.append(f"Seed URL fetch failed ({reason}).")
            pages[current_url] = CrawledPage(
                url=current_url,
                final_url=current_url,
                discovery_sources=sources,
                crawl_depth=depth,
                http_status=None,
                crawlability=crawl_state,
                indexability="unknown",
                robots_txt_allowed=robots_allowed,
                robots_reason=robots_reason,
                error_reason=str(reason),
                observed_at=now_iso,
            )
            continue

        redirect_urls = [h.to_url for h in resp.redirect_history]
        redirect_codes = [h.status_code for h in resp.redirect_history]
        was_redirected = len(resp.redirect_history) > 0
        crawlability = "redirected" if was_redirected else "crawlable"

        content_type = (resp.get_header("Content-Type") or "").lower()
        x_robots_raw = resp.get_headers("X-Robots-Tag")
        link_headers = resp.get_headers("Link")
        http_canonicals, http_hreflangs = parse_link_header(link_headers, base_url=resp.final_url)

        extracted: ExtractedHTML | None = None
        untrusted: UntrustedContent | None = None
        content_hash = hashlib.sha256(resp.body).hexdigest() if resp.body else None

        if "html" in content_type or (not content_type and b"<html" in resp.body[:512].lower()):
            untrusted = wrap_untrusted_content(
                resp.body,
                source_url=resp.final_url,
                content_type=content_type or "text/html",
                evidence_source="direct_http",
                trust_level=TrustLevel.EXTERNAL_WEBPAGE,
                retrieved_at=now_iso,
                redact_secrets=False,  # Keep raw HTML intact for parsing; redact before any report output
            )
            extracted = extract_html_signals(resp.body, base_url=resp.final_url)

        html_canonicals = list(extracted.canonical_urls) if extracted else []
        meta_robots = list(extracted.meta_robots) if extracted else []
        primary_canonical = html_canonicals[0] if html_canonicals else (
            http_canonicals[0] if http_canonicals else None
        )

        indexability = _classify_indexability(
            crawlability=crawlability,
            http_status=resp.status_code,
            meta_robots=meta_robots,
            x_robots_tag=x_robots_raw,
            final_url=resp.final_url,
            declared_canonical=primary_canonical,
        )

        page = CrawledPage(
            url=current_url,
            final_url=resp.final_url,
            discovery_sources=sources,
            crawl_depth=depth,
            http_status=resp.status_code,
            crawlability=crawlability,
            indexability=indexability,
            redirect_chain=redirect_urls,
            redirect_status_codes=redirect_codes,
            robots_txt_allowed=robots_allowed,
            robots_reason=robots_reason,
            meta_robots=meta_robots,
            x_robots_tag=x_robots_raw,
            html_canonicals=html_canonicals,
            http_canonicals=http_canonicals,
            http_hreflangs=http_hreflangs,
            content_type=content_type,
            content_encoding=resp.get_header("Content-Encoding"),
            cache_control=resp.get_header("Cache-Control"),
            response_bytes=resp.bytes_read,
            elapsed_ms=resp.elapsed_ms,
            content_hash=content_hash,
            extracted=extracted,
            untrusted_envelope=untrusted,
            observed_at=now_iso,
        )
        pages[current_url] = page

        if entry is not None and primary_canonical:
            entry.canonical_url = primary_canonical

        # Record redirect target in inventory if different
        if was_redirected:
            try:
                norm_final = normalize_url(
                    resp.final_url,
                    strip_tracking_params=cfg.strip_tracking_params,
                    trailing_slash_policy=cfg.trailing_slash_policy,
                )
                if is_url_in_scope(
                    norm_final,
                    seed_origin=seed_parsed.origin,
                    seed_hostname=seed_parsed.hostname,
                    scope_policy=cfg.scope_policy,
                    allowed_hosts=cfg.allowed_hosts,
                ):
                    inventory.add(norm_final, source="redirect_target", discovered_from=current_url)
            except URLValidationError:
                pass

        # 3. Extract links, populate link graph, and enqueue in-scope internal URLs
        if extracted is not None:
            for link in extracted.links:
                if not link.resolved_url:
                    continue
                try:
                    norm_target = normalize_url(
                        link.resolved_url,
                        strip_tracking_params=cfg.strip_tracking_params,
                        trailing_slash_policy=cfg.trailing_slash_policy,
                    )
                except URLValidationError:
                    continue

                internal = is_url_in_scope(
                    norm_target,
                    seed_origin=seed_parsed.origin,
                    seed_hostname=seed_parsed.hostname,
                    scope_policy=cfg.scope_policy,
                    allowed_hosts=cfg.allowed_hosts,
                )
                edges.append(
                    LinkEdge(
                        source_url=current_url,
                        target_url=norm_target,
                        anchor_text=link.anchor_text,
                        rel=link.rel,
                        is_nofollow=link.is_nofollow,
                        is_internal=internal,
                    )
                )
                if internal:
                    inventory.add(norm_target, source="internal_link", discovered_from=current_url)
                    if norm_target not in queued and depth + 1 <= cfg.max_depth:
                        queued.add(norm_target)
                        queue.append((norm_target, depth + 1))

    # Build link graph & analysis
    page_statuses = {u: p.http_status for u, p in pages.items()}
    page_redirected = {u: len(p.redirect_chain) > 0 for u, p in pages.items()}
    page_depths = {u: p.crawl_depth for u, p in pages.items()}
    all_internal = {e.normalized_url for e in inventory.all_urls()}

    graph, analysis = build_link_graph(
        edges,
        page_statuses=page_statuses,
        page_redirected=page_redirected,
        page_depths=page_depths,
        all_known_internal_urls=all_internal,
        seed_urls=seed_set,
        deep_page_threshold=cfg.deep_page_threshold,
    )

    # Produce schema-valid UrlInventoryRecord list
    inventory_records: list[dict[str, Any]] = []
    for item in inventory.all_urls():
        page = pages.get(item.normalized_url)
        if page is not None:
            rec = item.to_inventory_record(
                observed_at=page.observed_at,
                http_status=page.http_status,
                final_url=page.final_url,
                redirect_chain=page.redirect_chain,
                robots_txt_allowed=page.robots_txt_allowed,
                meta_robots=page.meta_robots,
                x_robots_tag=page.x_robots_tag,
                crawlability=page.crawlability,
                indexability=page.indexability,
                crawl_depth=page.crawl_depth,
                inbound_internal_links=graph.inbound_count(item.normalized_url),
                content_hash=page.content_hash,
                rendered_dom_checked=False,
                gsc_index_verdict=None,
            )
        else:
            rec = item.to_inventory_record(
                inbound_internal_links=graph.inbound_count(item.normalized_url),
            )
        inventory_records.append(rec)

    return CrawlResult(
        seed_url=norm_seed,
        pages=pages,
        inventory_records=inventory_records,
        robots_results=robots_cache,
        link_graph=graph,
        link_analysis=analysis,
        sitemap_urls=known_sitemap_urls,
        sitemap_hreflangs=dict(sitemap_hreflangs or {}),
        stopped_reason=stopped_reason,
        warnings=warnings,
        seed_policy_blocked=seed_policy_blocked,
        seed_block_reason=seed_block_reason,
    )
