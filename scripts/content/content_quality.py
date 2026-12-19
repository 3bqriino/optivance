"""Content quality: near-duplicate pages, unanswered question headings, heading structure and thin
articles (stdlib only).

Structure and clarity only. It never claims a page is factually right or wrong, and never treats
word count alone as quality: "thin" needs short text AND no lists, tables or images, on article pages.
"""

from __future__ import annotations

from typing import Any

from scripts.audits.finding_builder import make_finding, utc_now_iso
from scripts.content.page_signals import (
    UTILITY_ROLES, brand_terms, content_pages, distinctive_words, is_article, is_home, is_listing, page_role, topic_terms,
)
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult
from scripts.search.competitor_deep import _QUESTION_RE

_REF = "https://developers.google.com/search/docs/fundamentals/creating-helpful-content"
_DUP_REF = "https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls"


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


def analyze_content_quality(crawl: CrawlResult, *, thin_words: int = 250) -> dict[str, Any]:
    """Return ``{"summary", "findings"}``."""
    now_iso = utc_now_iso()
    pages = content_pages(crawl)
    brand = brand_terms(crawl)
    words = distinctive_words(pages)
    topics = {u: topic_terms(p, brand) for u, p in pages.items()}
    findings: list[dict[str, Any]] = []
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="CQL", seq=seq, observed_at=now_iso, **kw))

    # 1. Near-duplicate pages with different topics (same-topic pairs are reported by cannibalization).
    urls = sorted(u for u in pages if (pages[u].extracted and pages[u].extracted.visible_text_word_count >= 80))
    dups: list[dict[str, Any]] = []
    for i, a in enumerate(urls):
        for b in urls[i + 1:]:
            sim = _jaccard(words[a], words[b])
            if len(words[a]) >= 40 and sim >= 0.9 and _jaccard(topics[a], topics[b]) < 0.6:
                dups.append({"pages": [redact_url(a), redact_url(b)], "text_similarity": round(sim, 3)})
    if dups:
        add(
            category="content_quality", affected_url="sitewide", affected_url_count=len({p for d in dups for p in d["pages"]}),
            title=f"{len(dups)} pair(s) of pages with nearly the same text under different titles",
            description="Leaving out menu and sidebar words, these pages share at least 90% of their words. Search engines usually index only one of them.",
            evidence_summary=f"{len(dups)} pair(s) with word-set similarity >= 0.9.",
            measured_values={"pairs": dups[:12]},
            recommendation="Give each page its own content, or keep one and redirect (or canonicalize) the other.",
            verification_method="Re-crawl and confirm the pair's similarity drops below 0.9.",
            source_reference_url=_DUP_REF, severity="Medium", confidence="High", impact="Medium", effort="Medium",
            limitations=["Compares the first 4,000 characters of visible text."],
        )

    unanswered: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    thin: list[dict[str, Any]] = []
    for url, page in pages.items():
        ext = page.extracted
        assert ext is not None
        if is_home(url) or is_listing(url, page):
            continue  # cards and teasers on home/listing pages are not answers
        for level, heading, lead in ext.heading_sections:
            h = heading.strip()
            is_question = h.endswith(("?", "؟")) or (_QUESTION_RE.search(h) and len(h.split()) >= 4)
            if is_question and len(lead.split()) < 8:
                unanswered.append({"url": redact_url(url), "heading": heading[:120], "answer_words": len(lead.split())})
        prev = None
        for h in ext.headings:
            if prev is not None and h.level > prev + 1:
                skipped.append({"url": redact_url(url), "jump": f"H{prev} -> H{h.level}", "heading": h.text[:80]})
                break
            prev = h.level
        if (is_article(url, page) and not is_home(url) and page_role(url, page) not in UTILITY_ROLES
                and ext.visible_text_word_count < thin_words and not ext.list_count and not ext.table_count
                and len(ext.images) <= 1):
            thin.append({"url": redact_url(url), "words": ext.visible_text_word_count})

    if unanswered:
        add(
            category="content_quality", affected_url="sitewide", affected_url_count=len({u["url"] for u in unanswered}),
            title=f"{len(unanswered)} question heading(s) are not followed by a direct answer",
            description=(
                "A heading asks a question but the text right after it is very short or missing. Readers and AI "
                "answer engines look for the answer in the first sentence under the question."
            ),
            evidence_summary=f"{len(unanswered)} question heading(s) with < 8 words of answer text.",
            measured_values={"sample": unanswered[:12]},
            recommendation="Start each question section with a one- or two-sentence direct answer, then give details.",
            verification_method="Re-crawl and confirm each question heading is followed by a direct answer.",
            source_reference_url=_REF, severity="Low", confidence="High", impact="Medium", effort="Low",
        )
    if skipped:
        add(
            category="on_page", affected_url="sitewide", affected_url_count=len(skipped),
            title=f"{len(skipped)} page(s) skip heading levels (e.g. H2 -> H4)",
            description="Skipped levels make the outline harder to follow for screen readers and for summaries.",
            evidence_summary=f"{len(skipped)} page(s) with a heading level jump.",
            measured_values={"sample": skipped[:12]},
            recommendation="Use headings in order: H2 for sections, H3 inside them; style size with CSS, not heading level.",
            verification_method="Re-crawl and confirm no heading level is skipped.",
            source_reference_url="https://www.w3.org/WAI/tutorials/page-structure/headings/",
            rule_provenance="industry_practice", severity="Low", confidence="Confirmed", impact="Low", effort="Low",
        )
    if thin:
        add(
            category="content_quality", affected_url="sitewide", affected_url_count=len(thin),
            title=f"{len(thin)} article(s) are short and have no lists, tables or images",
            description=(
                f"Under {thin_words} words with nothing else on the page. Short can be fine for a short question; "
                "check whether these pages fully answer what a searcher wants."
            ),
            evidence_summary=f"{len(thin)} article page(s) under {thin_words} words with no supporting elements.",
            measured_values={"sample": sorted(thin, key=lambda t: t["words"])[:12], "threshold_words": thin_words},
            recommendation="Add what is missing for the reader (steps, examples, a comparison table, images), or merge into a stronger page.",
            verification_method="Review each page against the questions it targets.",
            source_reference_url=_REF, rule_provenance="configurable_default",
            severity="Low", confidence="Low", impact="Medium", effort="Medium",
            limitations=["Word count is never a ranking factor by itself; this is a review prompt."],
        )
    summary = {
        "pages_checked": len(pages),
        "near_duplicate_pairs": len(dups),
        "unanswered_question_headings": len(unanswered),
        "pages_skipping_heading_levels": len(skipped),
        "thin_articles": len(thin),
        "note": "Checks structure and clarity only. Optivance does not verify facts.",
    }
    return {"summary": summary, "findings": findings}
