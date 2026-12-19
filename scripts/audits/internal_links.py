"""Internal link suggestions: related pages with no link between them, suggested anchor text,
pages that need more links, and vague anchor text (stdlib only).

Relevance is measured, not guessed: a target is suggested for a source page only when most of the
target's topic words (title/H1, brand words removed) already appear in the source page's text.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from scripts.audits.finding_builder import make_finding, ok_pages, utc_now_iso
from scripts.content.page_signals import (
    UTILITY_ROLES, brand_terms, content_pages, distinctive_words, h1_text, is_home, is_listing, page_lang, page_role, topic_terms,
)
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult

_LINKS_REF = "https://developers.google.com/search/docs/crawling-indexing/links-crawlable"
_GENERIC_ANCHORS = frozenset({
    "click here", "here", "read more", "more", "learn more", "link", "this", "this page", "continue", "details",
    "اضغط هنا", "هنا", "اقرأ المزيد", "اقرا المزيد", "المزيد", "من هنا", "التفاصيل", "اعرف اكتر", "اعرف أكثر", "اضغط",
})
_WS = re.compile(r"\s+")


def _key(url: str) -> str:
    p = urlsplit(url)
    return f"{p.netloc.lower()}{p.path.rstrip('/') or '/'}"


def _anchor_for(target_title: str, source_text: str) -> tuple[str, bool]:
    """Suggest the target's H1/title as anchor; report whether that phrase already appears in the source."""
    anchor = _WS.sub(" ", target_title).strip()
    for sep in (" | ", " - ", " – ", " — ", ": "):
        if sep in anchor:
            anchor = max(anchor.split(sep), key=len).strip()
    anchor = anchor[:70]
    return anchor, anchor.casefold() in source_text.casefold()


def suggest_internal_links(
    crawl: CrawlResult,
    *,
    min_coverage: float = 0.75,
    max_per_source: int = 3,
    max_per_target: int = 5,
    max_suggestions: int = 60,
) -> dict[str, Any]:
    """Return ``{"summary", "suggestions", "findings"}``."""
    now_iso = utc_now_iso()
    pages = content_pages(crawl)
    brand = brand_terms(crawl)
    roles = {u: page_role(u, p) for u, p in pages.items()}
    targets = {u: topic_terms(p, brand) for u, p in pages.items()
               if not is_home(u) and roles[u] not in UTILITY_ROLES and not is_listing(u, p)}
    linked: dict[str, set[str]] = {
        u: {_key(e.target_url) for e in crawl.link_graph.outbound_internal.get(u, [])} for u in pages
    }
    inbound = {u: crawl.link_graph.inbound_count(u) for u in pages}

    distinct = distinctive_words(pages)
    template_terms = {t for ts in targets.values() for t in ts} - set().union(*distinct.values()) if distinct else set()
    targets = {u: ts - template_terms for u, ts in targets.items()}
    per_target: dict[str, int] = {}
    suggestions: list[dict[str, Any]] = []
    for src, page in pages.items():
        if roles[src] in UTILITY_ROLES - {"home"} or is_listing(src, page):
            continue  # menus and archives link automatically; suggestions belong in body text
        words = distinct[src]
        text = page.extracted.visible_text_sample if page.extracted else ""
        cands = []
        for tgt, terms in targets.items():
            if tgt == src or len(terms) < 3 or _key(tgt) in linked[src] or page_lang(pages[tgt]) != page_lang(page):
                continue
            coverage = len(terms & words) / len(terms)
            if coverage >= min_coverage:
                cands.append((coverage, -inbound[tgt], tgt))
        cands.sort(key=lambda c: (-c[0], -c[1], c[2]))
        picked = 0
        for coverage, _, tgt in cands:
            if picked >= max_per_source or per_target.get(tgt, 0) >= max_per_target:
                continue
            picked += 1
            per_target[tgt] = per_target.get(tgt, 0) + 1
            anchor, in_text = _anchor_for(h1_text(pages[tgt]) or (pages[tgt].extracted.title or ""), text)
            suggestions.append({
                "from": redact_url(src), "to": redact_url(tgt), "anchor": anchor, "anchor_found_in_text": in_text,
                "relevance": round(coverage, 3), "target_inbound_links": inbound[tgt],
            })
    # Weakest targets first, then most relevant.
    suggestions.sort(key=lambda s: (s["target_inbound_links"], -s["relevance"], s["to"], s["from"]))
    suggestions = suggestions[:max_suggestions]

    weak = sorted(u for u in targets if inbound[u] <= 1)
    helped = {s["to"] for s in suggestions}
    weak_with_help = [u for u in weak if redact_url(u) in helped]

    generic: list[dict[str, Any]] = []
    for url, page in ok_pages(crawl):
        host = urlsplit(url).netloc.lower()
        for link in page.extracted.links:  # type: ignore[union-attr]
            target = link.resolved_url or ""
            if urlsplit(target).netloc.lower() != host:
                continue
            if _WS.sub(" ", link.anchor_text).strip().casefold().rstrip(".…!») ") in _GENERIC_ANCHORS:
                generic.append({"page": redact_url(url), "anchor": link.anchor_text[:40], "to": redact_url(target)})

    summary = {
        "pages_considered": len(pages),
        "suggestions": len(suggestions),
        "weak_pages": len(weak),
        "vague_anchors": len(generic),
        "relevance_rule": f"share of the target's title/H1 topic words found in the source page text >= {min_coverage}",
    }
    findings: list[dict[str, Any]] = []
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="ILK", seq=seq, observed_at=now_iso, **kw))

    if weak_with_help:
        sample = [s for s in suggestions if s["to"] in {redact_url(u) for u in weak_with_help}][:12]
        add(
            category="internal_linking",
            affected_url="sitewide",
            affected_url_count=len(weak_with_help),
            title=f"{len(weak_with_help)} page(s) get 0-1 internal links but related pages could link to them",
            description=(
                "These pages receive at most one internal link, while other pages already talk about the same "
                "topic. A link from those pages helps visitors and search engines find them."
            ),
            evidence_summary=f"{len(weak_with_help)} weak page(s) with ready link suggestions.",
            measured_values={"suggestions": sample},
            recommendation="Add the suggested links inside the body text, using the suggested anchor (or a close variant).",
            verification_method="Re-crawl and confirm the target pages gained inbound internal links.",
            source_reference_url=_LINKS_REF,
            severity="Low",
            confidence="Medium",
            impact="Medium",
            effort="Low",
        )
    if generic:
        add(
            category="internal_linking",
            affected_url="sitewide",
            affected_url_count=len({g["page"] for g in generic}),
            title=f"{len(generic)} internal link(s) use vague anchor text (\"click here\", \"read more\")",
            description="Anchor text should say what the linked page is about; vague words give no context.",
            evidence_summary=f"{len(generic)} internal link(s) with generic anchors.",
            measured_values={"sample": generic[:12]},
            recommendation="Rewrite the anchor to name the destination, e.g. \"technical SEO checklist\" instead of \"read more\".",
            verification_method="Re-crawl and confirm internal anchors describe their targets.",
            source_reference_url=_LINKS_REF,
            rule_provenance="official_requirement",
            severity="Low",
            confidence="High",
            impact="Low",
            effort="Low",
        )
    return {"summary": summary, "suggestions": suggestions, "findings": findings}
