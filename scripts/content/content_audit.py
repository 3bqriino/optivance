"""Content inventory, evidence-based content auditing, and refresh recommendations (stdlib only).

Epistemic invariants:
- Never treats short word count alone as low quality or a universal ranking factor.
- Uses ``cannibalization_candidate`` unless verified search telemetry confirms cannibalization.
- Never fabricates publication dates or page age.
- Emits ``schemas/finding.schema.json``-compliant findings validated by Phase 3 ``AuditGate``.
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Any

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult, is_redirect_alias
from scripts.search.keyword_research import _meaningful_tokens, classify_search_intent, detect_query_language

_HELPFUL_CONTENT_REF = "https://developers.google.com/search/docs/fundamentals/creating-helpful-content"


@dataclass(frozen=True)
class ContentInventoryItem:
    """Normalized content inventory record built from Phase 4 crawl data."""

    url: str
    title: str
    main_topic: str
    inferred_intent: str
    language: str
    inbound_internal_links: int
    indexability: str
    crawlability: str
    word_count_estimate: int
    h2_count: int
    has_structured_data: bool
    lastmod_observed: str | None  # None when not observed; never fabricated
    evidence_source: str = "direct_http"

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": redact_url(self.url),
            "title": self.title,
            "main_topic": self.main_topic,
            "inferred_intent": self.inferred_intent,
            "language": self.language,
            "inbound_internal_links": self.inbound_internal_links,
            "indexability": self.indexability,
            "crawlability": self.crawlability,
            "word_count_estimate": self.word_count_estimate,
            "visible_text_word_count": self.word_count_estimate,
            "h2_count": self.h2_count,
            "has_structured_data": self.has_structured_data,
            "lastmod_observed": self.lastmod_observed,
            "evidence_source": self.evidence_source,
        }


def build_content_inventory(
    crawl: CrawlResult,
    *,
    sitemap_lastmod: dict[str, str] | None = None,
) -> list[ContentInventoryItem]:
    """Build a content inventory strictly from observed Phase 4 crawl data."""
    lastmod_map = sitemap_lastmod or {}
    items: list[ContentInventoryItem] = []

    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.extracted is None or is_redirect_alias(crawl, url):
            continue
        ext = page.extracted
        title = (ext.title or "").strip()
        h1_text = next((h.text.strip() for h in ext.headings if h.level == 1 and h.text.strip()), "")
        main_topic = h1_text or title or url
        intent_res = classify_search_intent(main_topic)
        lang = ext.html_lang or detect_query_language(ext.visible_text_sample or title)
        words = ext.visible_text_word_count
        h2_count = sum(1 for h in ext.headings if h.level == 2 and h.text.strip())
        has_sd = bool(ext.json_ld_blocks or ext.microdata_items)

        items.append(
            ContentInventoryItem(
                url=url,
                title=title,
                main_topic=main_topic,
                inferred_intent=intent_res.intent,
                language=lang,
                inbound_internal_links=crawl.link_graph.inbound_count(url),
                indexability=page.indexability,
                crawlability=page.crawlability,
                word_count_estimate=words,
                h2_count=h2_count,
                has_structured_data=has_sd,
                lastmod_observed=lastmod_map.get(url),
            )
        )
    return items


def audit_content(
    crawl: CrawlResult,
    *,
    sitemap_lastmod: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Audit crawled content for alignment, overlap/cannibalization candidates, and refresh signals."""
    inventory = build_content_inventory(crawl, sitemap_lastmod=sitemap_lastmod)
    findings: list[dict[str, Any]] = []
    refresh_recommendations: list[dict[str, Any]] = []
    seq = 0
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")

    # 1. Title vs H1 topical alignment & structural completeness (never using raw word count alone)
    url_tokens: dict[str, set[str]] = {}
    for item in inventory:
        page = crawl.pages[item.url]
        ext = page.extracted
        assert ext is not None
        t_toks = _meaningful_tokens(item.title.lower())
        h1_text = next((h.text.strip() for h in ext.headings if h.level == 1 and h.text.strip()), "")
        h1_toks = _meaningful_tokens(h1_text.lower())
        url_tokens[item.url] = t_toks | h1_toks

        # Title/H1 mismatch candidate when both exist with zero meaningful token overlap
        if len(t_toks) >= 2 and len(h1_toks) >= 2 and not (t_toks & h1_toks):
            seq += 1
            findings.append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "finding_id": f"OPT-CNT-{seq:04d}",
                    "category": "content_quality",
                    "affected_url": redact_url(item.url),
                    "affected_url_count": 1,
                    "finding_title": "Title and primary H1 heading appear misaligned",
                    "description": (
                        "The HTML <title> and primary <h1> share no meaningful topical terms, "
                        "which may signal unclear search-intent alignment."
                    ),
                    "evidence": {
                        "summary": "0 shared meaningful tokens between <title> and <h1>.",
                        "measured_values": {
                            "title": item.title[:120],
                            "h1": h1_text[:120],
                        },
                        "limitations": ["Lexical overlap check only; synonyms require human review."],
                    },
                    "evidence_source": "direct_http",
                    "rule_provenance": "industry_practice",
                    "source_reference_url": _HELPFUL_CONTENT_REF,
                    "observed_at": page.observed_at or now_iso,
                    "severity": "Low",
                    "confidence": "Medium",
                    "impact": "Low",
                    "effort": "Low",
                    "risk": "Low",
                    "recommendation": "Align <title> and <h1> so both clearly communicate the primary topic and user intent.",
                    "verification_method": "Inspect updated <title> and <h1> tags for consistent primary topic phrasing.",
                    "status": "open",
                    "suppression_reason": None,
                }
            )

        # Refresh recommendation based on multi-signal evidence (NOT word count alone, NOT fabricated age)
        refresh_reasons: list[str] = []
        if item.indexability == "indexable":
            if item.h2_count == 0 and item.word_count_estimate >= 150:
                refresh_reasons.append("Long text lacks <h2> subheadings for scanability and answer structure.")
            if not item.has_structured_data and item.inferred_intent in {"informational", "commercial_investigation"}:
                refresh_reasons.append("No structured data observed; evaluate applicable Schema.org markup.")
            if item.inbound_internal_links == 0:
                refresh_reasons.append("Zero observed inbound internal links within crawl scope.")
        if refresh_reasons:
            refresh_recommendations.append(
                {
                    "url": redact_url(item.url),
                    "reasons": refresh_reasons,
                    "lastmod_observed": item.lastmod_observed,
                    "confidence": "Medium",
                }
            )

    # 2. Overlapping topic / cannibalization_candidate detection (only on indexable pages with high token overlap + same intent)
    indexable_items = [i for i in inventory if i.indexability == "indexable"]
    reported_pairs: set[tuple[str, str]] = set()
    for i_idx, a in enumerate(indexable_items):
        toks_a = url_tokens.get(a.url, set())
        if len(toks_a) < 2:
            continue
        for b in indexable_items[i_idx + 1 :]:
            toks_b = url_tokens.get(b.url, set())
            if len(toks_b) < 2:
                continue
            if a.inferred_intent != b.inferred_intent and "unknown" not in {a.inferred_intent, b.inferred_intent}:
                continue
            overlap = toks_a & toks_b
            union = toks_a | toks_b
            jaccard = len(overlap) / len(union) if union else 0.0
            if jaccard >= 0.7 and len(overlap) >= 2:
                pair = (a.url, b.url)
                if pair in reported_pairs:
                    continue
                reported_pairs.add(pair)
                seq += 1
                findings.append(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "finding_id": f"OPT-CNT-{seq:04d}",
                        "category": "content_quality",
                        "affected_url": redact_url(a.url),
                        "affected_url_count": 2,
                        "finding_title": "Overlapping topic coverage (cannibalization_candidate)",
                        "description": (
                            f"Two indexable pages share high title/heading topical overlap (Jaccard {jaccard:.2f}) "
                            "and compatible inferred intent. Labeled 'cannibalization_candidate' pending GSC query-level confirmation."
                        ),
                        "evidence": {
                            "summary": f"High topical overlap ({jaccard:.2f}) between {redact_url(a.url)} and {redact_url(b.url)}.",
                            "measured_values": {
                                "label": "cannibalization_candidate",
                                "urls": [redact_url(a.url), redact_url(b.url)],
                                "shared_tokens": sorted(overlap),
                                "jaccard_similarity": round(jaccard, 3),
                            },
                            "limitations": [
                                "GSC query-level click/impression data is not configured; confirm actual query overlap before consolidating."
                            ],
                        },
                        "evidence_source": "direct_http",
                        "rule_provenance": "industry_practice",
                        "source_reference_url": _HELPFUL_CONTENT_REF,
                        "observed_at": now_iso,
                        "severity": "Medium",
                        "confidence": "Medium",
                        "impact": "Medium",
                        "effort": "Medium",
                        "risk": "Medium",
                        "recommendation": "Review both pages for intent overlap; differentiate angles clearly or consolidate with a 301 redirect if redundant.",
                        "verification_method": "Verify distinct primary topics/intents or confirm single canonical URL after consolidation.",
                        "status": "open",
                        "suppression_reason": None,
                    }
                )

    return {
        "inventory": [item.to_dict() for item in inventory],
        "findings": findings,
        "refresh_recommendations": refresh_recommendations,
    }
