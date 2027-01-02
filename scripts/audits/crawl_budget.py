"""Crawl budget: URLs not worth crawling, duplicates, links that waste crawls, and optional
server-log import (stdlib only).

Log lines are parsed from the common/combined access-log format. Bots are identified by their
user-agent string only; user agents can be faked, so log figures are labeled "claimed" (verifying
Googlebot needs a reverse-DNS lookup, which this module does not do).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit

from scripts.audits.faceted_navigation import param_role
from scripts.audits.finding_builder import make_finding, utc_now_iso
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult, is_redirect_alias

_BUDGET_REF = "https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget"
_LOG_RE = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>[A-Z]+) (?P<path>\S+)[^"]*" (?P<status>\d{3}) \S+'
    r'(?: "(?P<ref>[^"]*)" "(?P<ua>[^"]*)")?'
)
BOTS = (("googlebot", "Googlebot"), ("bingbot", "Bingbot"), ("gptbot", "GPTBot"), ("oai-searchbot", "OAI-SearchBot"),
        ("claudebot", "ClaudeBot"), ("perplexitybot", "PerplexityBot"), ("applebot", "Applebot"), ("yandex", "YandexBot"))
_STATIC = re.compile(r"\.(css|js|mjs|png|jpe?g|gif|webp|avif|svg|ico|woff2?|ttf|map|mp4|webm|pdf|xml|txt)$", re.I)


def _bot(ua: str) -> str | None:
    low = ua.lower()
    for needle, name in BOTS:
        if needle in low:
            return name
    return None


def parse_access_log(lines: Iterable[str], *, max_lines: int = 2_000_000) -> dict[str, Any]:
    """Aggregate bot hits from access-log lines (bounded)."""
    per_bot: dict[str, Counter[str]] = {}
    paths: dict[str, Counter[str]] = {}
    total = parsed = 0
    for line in lines:
        total += 1
        if total > max_lines:
            break
        m = _LOG_RE.match(line.strip())
        if not m:
            continue
        parsed += 1
        bot = _bot(m.group("ua") or "")
        if bot is None:
            continue
        status = int(m.group("status"))
        path = m.group("path")
        cls = ("redirect" if 300 <= status < 400 else "error" if status >= 400 else
               "static" if _STATIC.search(urlsplit(path).path) else
               "parameter" if urlsplit(path).query else "page")
        per_bot.setdefault(bot, Counter())[cls] += 1
        per_bot[bot]["total"] += 1
        paths.setdefault(bot, Counter())[path] += 1
    bots = {}
    for bot, c in sorted(per_bot.items()):
        hits = c["total"]
        wasted = c["redirect"] + c["error"] + c["parameter"]
        bots[bot] = {"hits": hits, "by_kind": {k: v for k, v in c.items() if k != "total"},
                     "wasted_share": round(wasted / hits, 3) if hits else 0.0,
                     "top_paths": [{"path": p[:200], "hits": n} for p, n in paths[bot].most_common(10)]}
    return {"lines_read": min(total, max_lines), "lines_parsed": parsed, "bots": bots,
            "identification": "claimed by user-agent (not verified by reverse DNS)"}


def read_access_log(path: str | Path, *, max_bytes: int = 500_000_000) -> dict[str, Any]:
    p = Path(path)
    if p.stat().st_size > max_bytes:
        raise ValueError(f"Log file larger than {max_bytes} bytes; split it first.")
    with p.open("r", encoding="utf-8", errors="replace") as fh:
        return parse_access_log(fh)


def audit_crawl_budget(crawl: CrawlResult, *, log_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return ``{"summary", "findings"}``."""
    now_iso = utc_now_iso()
    kinds: Counter[str] = Counter()
    hashes: dict[str, list[str]] = {}
    for url, page in crawl.pages.items():
        st = page.http_status
        if st is None:
            kinds["not_fetched"] += 1
        elif 300 <= st < 400 or is_redirect_alias(crawl, url) or (page.redirect_chain and len(page.redirect_chain) > 1):
            kinds["redirect"] += 1
        elif st >= 400:
            kinds["error"] += 1
        elif page.indexability == "noindex":
            kinds["noindex"] += 1
        elif page.indexability == "canonicalized_elsewhere":
            kinds["canonicalized_elsewhere"] += 1
        elif urlsplit(url).query and any(param_role(k.split("=")[0]) != "pagination"
                                         for k in urlsplit(url).query.split("&") if k):
            kinds["parameter"] += 1
        else:
            kinds["indexable_page"] += 1
            if page.content_hash:
                hashes.setdefault(page.content_hash, []).append(url)
    dup_groups = [sorted(v) for v in hashes.values() if len(v) > 1]
    kinds["exact_duplicate"] = sum(len(g) - 1 for g in dup_groups)
    fetched = sum(v for k, v in kinds.items() if k not in {"not_fetched", "exact_duplicate"})
    wasted = sum(kinds[k] for k in ("redirect", "error", "noindex", "canonicalized_elsewhere", "parameter")) + kinds["exact_duplicate"]
    redirect_links = list(crawl.link_analysis.redirecting_internal_links)

    summary: dict[str, Any] = {
        "urls_fetched": fetched,
        "by_kind": dict(sorted(kinds.items())),
        "wasted_share": round(wasted / fetched, 3) if fetched else 0.0,
        "internal_links_to_redirects": len(redirect_links),
        "exact_duplicate_groups": len(dup_groups),
        "server_log": log_summary,
        "note": "Waste = fetched URLs that are redirects, errors, noindex, canonicalized elsewhere, filter/sort parameters or exact duplicates.",
    }
    findings: list[dict[str, Any]] = []
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="CRB", seq=seq, observed_at=now_iso, **kw))

    if fetched >= 10 and wasted / fetched >= 0.3:
        add(
            category="crawlability",
            affected_url="sitewide",
            affected_url_count=wasted,
            title=f"{round(100 * wasted / fetched)}% of crawled URLs are not pages worth indexing",
            description=(
                "A large share of the URLs reachable through your links are redirects, errors, noindex or duplicate "
                "pages. Crawlers spend time on them instead of your real pages."
            ),
            evidence_summary=f"{wasted} of {fetched} fetched URLs wasted.",
            measured_values={"by_kind": dict(kinds)},
            recommendation="Link directly to final, indexable URLs and remove links to error, noindex and parameter URLs.",
            verification_method="Re-crawl and compare the wasted share.",
            source_reference_url=_BUDGET_REF,
            rule_provenance="configurable_default",
            severity="Medium",
            confidence="High",
            impact="Medium",
            effort="Medium",
        )
    if redirect_links:
        add(
            category="internal_linking",
            affected_url="sitewide",
            affected_url_count=len({str(r.get("source_url")) for r in redirect_links}),
            title=f"{len(redirect_links)} internal link(s) point to a redirect",
            description="Each link to a redirect costs crawlers an extra request and slows visitors down.",
            evidence_summary=f"{len(redirect_links)} internal link(s) whose target redirects.",
            measured_values={"sample": [{"from": redact_url(str(r.get("source_url"))), "to": redact_url(str(r.get("target_url")))}
                                        for r in redirect_links[:12]]},
            recommendation="Update these links to point straight at the final URL.",
            verification_method="Re-crawl and confirm internal links resolve with HTTP 200 directly.",
            source_reference_url=_BUDGET_REF,
            severity="Low",
            confidence="Confirmed",
            impact="Low",
            effort="Low",
        )
    if dup_groups:
        add(
            category="crawlability",
            affected_url="sitewide",
            affected_url_count=sum(len(g) for g in dup_groups),
            title=f"{len(dup_groups)} group(s) of byte-identical pages on different URLs",
            description="The same page is served on several URLs (for example with and without a slash or a case variant).",
            evidence_summary=f"{len(dup_groups)} identical-content group(s).",
            measured_values={"groups": [[redact_url(u) for u in g[:5]] for g in dup_groups[:10]]},
            recommendation="Pick one URL per page: 301-redirect the copies or point their canonical at the main URL.",
            verification_method="Re-crawl and confirm each page is served on one URL.",
            source_reference_url=_BUDGET_REF,
            severity="Medium",
            confidence="Confirmed",
            impact="Medium",
            effort="Low",
        )
    gb = (log_summary or {}).get("bots", {}).get("Googlebot")
    if gb and gb["hits"] >= 50 and gb["wasted_share"] >= 0.2:
        add(
            category="crawlability",
            affected_url="sitewide",
            affected_url_count=1,
            title=f"{round(100 * gb['wasted_share'])}% of Googlebot hits in your server log went to redirects, errors or parameters",
            description="From your own server log: a share of Google's crawls is spent on URLs that are not real pages.",
            evidence_summary=f"{gb['hits']} claimed Googlebot hits; by kind {gb['by_kind']}.",
            measured_values={"googlebot": gb},
            recommendation="Fix or remove the most-hit wasted paths first (see top_paths).",
            verification_method="Compare the next month's log.",
            source_reference_url=_BUDGET_REF,
            evidence_source="user_export",
            rule_provenance="configurable_default",
            severity="Medium",
            confidence="Medium",
            impact="Medium",
            effort="Medium",
            limitations=["Bots identified by user-agent only; not verified by reverse DNS."],
        )
    return {"summary": summary, "findings": findings}
