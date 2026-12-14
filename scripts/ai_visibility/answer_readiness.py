"""Evidence-driven Answer Readiness evaluation for GEO/AEO (stdlib only).

Does NOT force every page into FAQ format and never claims formatting guarantees
inclusion in AI answers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage

_DATE_RE = re.compile(r"\b(20[12][0-9]-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])|20[12][0-9])\b")
_DEFINITION_RE = re.compile(r"\b(is a|refers to|defined as|means that)\b|(هو |هي |يعرف ب|يشير إلى)", re.I)


@dataclass(frozen=True)
class AnswerReadinessResult:
    url: str
    has_clear_h1: bool
    has_structured_subheadings: bool
    has_direct_definition_or_summary: bool
    has_explicit_date_context: bool
    has_supporting_external_references: bool
    has_structured_data: bool
    crawlable_and_indexable: bool
    readiness_signals_met: int
    readiness_signals_total: int
    recommendations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": redact_url(self.url),
            "has_clear_h1": self.has_clear_h1,
            "has_structured_subheadings": self.has_structured_subheadings,
            "has_direct_definition_or_summary": self.has_direct_definition_or_summary,
            "has_explicit_date_context": self.has_explicit_date_context,
            "has_supporting_external_references": self.has_supporting_external_references,
            "has_structured_data": self.has_structured_data,
            "crawlable_and_indexable": self.crawlable_and_indexable,
            "readiness_signals_met": self.readiness_signals_met,
            "readiness_signals_total": self.readiness_signals_total,
            "recommendations": list(self.recommendations),
        }


def evaluate_answer_readiness(page: CrawledPage) -> AnswerReadinessResult:
    """Evaluate answer-readiness structure for a single crawled page."""
    ext = page.extracted
    if ext is None or page.http_status != 200:
        return AnswerReadinessResult(
            url=page.url,
            has_clear_h1=False,
            has_structured_subheadings=False,
            has_direct_definition_or_summary=False,
            has_explicit_date_context=False,
            has_supporting_external_references=False,
            has_structured_data=False,
            crawlable_and_indexable=False,
            readiness_signals_met=0,
            readiness_signals_total=7,
            recommendations=("Page is not an accessible HTTP 200 HTML document.",),
        )

    has_h1 = any(h.level == 1 and bool(h.text.strip()) for h in ext.headings)
    has_h2 = any(h.level == 2 and bool(h.text.strip()) for h in ext.headings)
    sample = ext.visible_text_sample
    has_def = bool(_DEFINITION_RE.search(sample[:800])) or bool(ext.meta_descriptions and ext.meta_descriptions[0].strip())
    has_date = bool(_DATE_RE.search(sample))
    has_ext_refs = any(
        link.resolved_url and not link.resolved_url.startswith(page.final_url.split("/", 3)[0] + "//" + page.final_url.split("/", 3)[2])
        for link in ext.links
    )
    has_sd = bool(ext.json_ld_blocks or ext.microdata_items)
    accessible = page.crawlability == "crawlable" and page.indexability == "indexable"

    checks = [has_h1, has_h2, has_def, has_date, has_ext_refs, has_sd, accessible]
    recs: list[str] = []
    if not accessible:
        recs.append("Resolve crawlability/indexability blockers before optimizing for AI answer extraction.")
    if not has_h1 or not has_h2:
        recs.append("Use a clear <h1> and descriptive <h2> sections so key passages are cleanly extractable.")
    if not has_def:
        recs.append("Add a concise, direct summary or definition near the opening of the document.")
    if not has_date:
        recs.append("Include explicit publication or last-verified dates for time-sensitive factual claims.")
    if not has_sd:
        recs.append("Add accurate Schema.org JSON-LD where applicable to clarify entity context.")

    return AnswerReadinessResult(
        url=page.url,
        has_clear_h1=has_h1,
        has_structured_subheadings=has_h2,
        has_direct_definition_or_summary=has_def,
        has_explicit_date_context=has_date,
        has_supporting_external_references=has_ext_refs,
        has_structured_data=has_sd,
        crawlable_and_indexable=accessible,
        readiness_signals_met=sum(1 for c in checks if c),
        readiness_signals_total=len(checks),
        recommendations=tuple(recs),
    )
