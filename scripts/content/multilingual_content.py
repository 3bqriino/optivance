"""Multilingual and Arabic/English localization safeguards (stdlib only).

Preserves Arabic dialects vs. Modern Standard Arabic (never silently rewriting),
detects declared-vs-observed language mismatches, integrates Phase 4 hreflang
signals, and reports language-detection uncertainty explicitly.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult

_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_RE = re.compile(r"[A-Za-z]")
# Lightweight, non-prescriptive dialectal lexical markers (for preserving requested register, never auto-converting)
_ARABIC_DIALECT_MARKERS = re.compile(r"\b(عايز|ازاي|إزاي|عشان|شلون|وش|ليش|هلق|كتير|شو)\b")


def detect_page_language_with_uncertainty(text: str) -> dict[str, Any]:
    """Detect script/language with explicit ratio and uncertainty reporting."""
    ar_count = len(_ARABIC_RE.findall(text or ""))
    en_count = len(_LATIN_RE.findall(text or ""))
    total = ar_count + en_count
    if total < 15:
        return {
            "detected_language": "unknown",
            "confidence": "Low",
            "arabic_ratio": 0.0,
            "latin_ratio": 0.0,
            "dialect_markers_present": False,
            "note": "Insufficient text sample (<15 script characters); language uncertain.",
        }
    ar_ratio = ar_count / total
    en_ratio = en_count / total
    has_dialect = bool(_ARABIC_DIALECT_MARKERS.search(text or ""))

    if ar_ratio >= 0.75:
        lang = "ar"
        conf = "High"
    elif en_ratio >= 0.75:
        lang = "en"
        conf = "High"
    elif ar_ratio >= 0.2 and en_ratio >= 0.2:
        lang = "mixed"
        conf = "Medium"
    else:
        lang = "ar" if ar_ratio > en_ratio else "en"
        conf = "Low"

    return {
        "detected_language": lang,
        "confidence": conf,
        "arabic_ratio": round(ar_ratio, 3),
        "latin_ratio": round(en_ratio, 3),
        "dialect_markers_present": has_dialect,
        "note": (
            "Colloquial Arabic register markers observed; preserve user's requested dialect/register without silent conversion."
            if has_dialect
            else "Script-ratio heuristic only."
        ),
    }


@dataclass(frozen=True)
class MultilingualPageStatus:
    url: str
    declared_html_lang: str | None
    detected_language: str
    detection_confidence: str
    hreflang_count: int
    dialect_markers_present: bool
    issues: tuple[str, ...]
    translation_status: str  # "verified_consistent" | "mismatch_detected" | "mixed_untranslated_sections" | "uncertain"

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": redact_url(self.url),
            "declared_html_lang": self.declared_html_lang,
            "detected_language": self.detected_language,
            "detection_confidence": self.detection_confidence,
            "hreflang_count": self.hreflang_count,
            "dialect_markers_present": self.dialect_markers_present,
            "issues": list(self.issues),
            "translation_status": self.translation_status,
        }


def audit_multilingual_content(crawl: CrawlResult) -> dict[str, Any]:
    """Audit multilingual consistency, declared-vs-observed language, and localization signals."""
    statuses: list[MultilingualPageStatus] = []

    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.extracted is None:
            continue
        ext = page.extracted
        sample = f"{ext.title or ''} {ext.visible_text_sample}"
        det = detect_page_language_with_uncertainty(sample)
        declared = (ext.html_lang or "").strip() or None
        declared_primary = declared.split("-", 1)[0].lower() if declared else None
        detected = det["detected_language"]

        issues: list[str] = []
        if declared_primary and detected in {"ar", "en"} and declared_primary != detected:
            issues.append(
                f"Declared <html lang='{declared}'> conflicts with observed page script '{detected}'."
            )
            t_status = "mismatch_detected"
        elif detected == "mixed":
            issues.append(
                "Mixed Arabic and Latin script detected; review for untranslated UI/body sections or intentional bilingual terms."
            )
            t_status = "mixed_untranslated_sections"
        elif detected == "unknown":
            t_status = "uncertain"
        else:
            t_status = "verified_consistent"

        hreflang_total = len(ext.hreflang_links) + len(page.http_hreflangs)
        statuses.append(
            MultilingualPageStatus(
                url=url,
                declared_html_lang=declared,
                detected_language=detected,
                detection_confidence=det["confidence"],
                hreflang_count=hreflang_total,
                dialect_markers_present=bool(det["dialect_markers_present"]),
                issues=tuple(issues),
                translation_status=t_status,
            )
        )

    return {
        "pages_analyzed": len(statuses),
        "languages_observed": sorted({s.detected_language for s in statuses if s.detected_language != "unknown"}),
        "page_statuses": [s.to_dict() for s in statuses],
        "localization_policy": (
            "Literal translation is not equivalent to localization; preserve requested Arabic dialect vs. "
            "Modern Standard Arabic register and review legal/commercial claims per locale."
        ),
    }
