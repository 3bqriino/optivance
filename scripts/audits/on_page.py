"""On-page and media technical SEO audit (stdlib only).

Distinguishes standards-based HTML/accessibility defects from configurable
heuristics (never treats character counts as direct Google ranking factors, and
never emits blanket lazy-loading recommendations that could hurt above-the-fold LCP).
"""

from __future__ import annotations

import datetime as _dt
from typing import Any

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.redaction import redact_text, redact_url
from scripts.crawler.crawl_site import CrawlResult, is_redirect_alias

_TITLE_REF = "https://developers.google.com/search/docs/appearance/title-link"
_SNIPPET_REF = "https://developers.google.com/search/docs/appearance/snippet"
_IMAGE_REF = "https://developers.google.com/search/docs/appearance/google-images"
_HTML_REF = "https://html.spec.whatwg.org/multipage/"


def _make_finding(
    *,
    seq: int,
    affected_url: str,
    affected_url_count: int,
    title: str,
    description: str,
    evidence_summary: str,
    measured_values: dict[str, Any],
    rule_provenance: str,
    source_reference_url: str,
    severity: str,
    confidence: str,
    impact: str,
    effort: str,
    risk: str,
    recommendation: str,
    verification_method: str,
    observed_at: str,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "finding_id": f"OPT-ONP-{seq:04d}",
        "category": "on_page",
        "affected_url": redact_url(affected_url) if affected_url != "sitewide" else "sitewide",
        "affected_url_count": affected_url_count,
        "finding_title": title[:160],
        "description": description,
        "evidence": {
            "summary": evidence_summary,
            "measured_values": measured_values,
            "limitations": list(limitations or []),
        },
        "evidence_source": "direct_http",
        "rule_provenance": rule_provenance,
        "source_reference_url": source_reference_url,
        "observed_at": observed_at,
        "severity": severity,
        "confidence": confidence,
        "impact": impact,
        "effort": effort,
        "risk": risk,
        "recommendation": recommendation,
        "verification_method": verification_method,
        "status": "open",
        "suppression_reason": None,
    }


def audit_on_page(
    crawl: CrawlResult,
    *,
    title_length_advisory_max: int = 65,
) -> list[dict[str, Any]]:
    """Audit on-page metadata, headings, images, language, viewport, and social tags."""
    findings: list[dict[str, Any]] = []
    seq = 0
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")

    titles_to_urls: dict[str, list[str]] = {}
    descs_to_urls: dict[str, list[str]] = {}

    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.extracted is None or is_redirect_alias(crawl, url):
            continue
        ext = page.extracted
        obs = page.observed_at or now_iso

        # 1. Title presence / empty title
        if ext.title is None or not ext.title.strip():
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Missing or empty HTML <title> element",
                    description=(
                        "The HTML document is missing a <title> element or contains an empty title. "
                        "A descriptive <title> is a core HTML standard requirement and primary title-link signal."
                    ),
                    evidence_summary="Observed missing or empty <title> element in raw HTML.",
                    measured_values={"title_count": ext.title_count, "title": ext.title},
                    rule_provenance="official_requirement",
                    source_reference_url=_TITLE_REF,
                    severity="High",
                    confidence="Confirmed",
                    impact="High",
                    effort="Low",
                    risk="Low",
                    recommendation="Add a unique, descriptive <title> element inside <head> accurately summarizing page content.",
                    verification_method="Fetch HTML and verify a single non-empty <title> element is present.",
                    observed_at=obs,
                )
            )
        else:
            norm_title = ext.title.strip()
            titles_to_urls.setdefault(norm_title, []).append(url)
            if len(norm_title) > title_length_advisory_max:
                seq += 1
                findings.append(
                    _make_finding(
                        seq=seq,
                        affected_url=url,
                        affected_url_count=1,
                        title="Title length exceeds advisory display heuristic",
                        description=(
                            f"Title length is {len(norm_title)} characters (advisory heuristic threshold: "
                            f"{title_length_advisory_max}). Title length is NOT a direct Google ranking factor, "
                            "but overly long titles are more likely to be truncated in search snippets."
                        ),
                        evidence_summary=f"Title length is {len(norm_title)} chars (heuristic threshold {title_length_advisory_max}).",
                        measured_values={
                            "title_length": len(norm_title),
                            "advisory_threshold": title_length_advisory_max,
                            "title_preview": redact_text(norm_title[:120]),
                        },
                        rule_provenance="configurable_default",
                        source_reference_url=_TITLE_REF,
                        severity="Informational",
                        confidence="Confirmed",
                        impact="Low",
                        effort="Low",
                        risk="Low",
                        recommendation="Review title conciseness so key terms remain visible without snippet truncation.",
                        verification_method="Inspect <title> length and SERP display preview after updating.",
                        observed_at=obs,
                    )
                )

        # 2. Meta description presence
        non_empty_descs = [d.strip() for d in ext.meta_descriptions if d.strip()]
        if not non_empty_descs:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Missing or empty meta description",
                    description=(
                        "The page does not define a non-empty <meta name='description'> tag. "
                        "While not a direct ranking factor, meta descriptions help control search snippet quality."
                    ),
                    evidence_summary="No non-empty <meta name='description'> found in HTML <head>.",
                    measured_values={"meta_description_count": len(ext.meta_descriptions)},
                    rule_provenance="industry_practice",
                    source_reference_url=_SNIPPET_REF,
                    severity="Low",
                    confidence="Confirmed",
                    impact="Low",
                    effort="Low",
                    risk="Low",
                    recommendation="Add a unique, accurate <meta name='description'> summarizing the page for search users.",
                    verification_method="Fetch HTML and verify a non-empty <meta name='description'> tag exists.",
                    observed_at=obs,
                )
            )
        else:
            descs_to_urls.setdefault(non_empty_descs[0], []).append(url)

        # 3. Heading hierarchy (missing H1, multiple H1s, empty headings)
        h1s = [h for h in ext.headings if h.level == 1]
        empty_headings = [h for h in ext.headings if not h.text.strip()]
        if not h1s:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Missing primary <h1> heading",
                    description="No <h1> heading element was observed in raw HTML.",
                    evidence_summary="Observed 0 <h1> elements in raw HTML.",
                    measured_values={"h1_count": 0, "total_headings": len(ext.headings)},
                    rule_provenance="industry_practice",
                    source_reference_url=_HTML_REF,
                    severity="Low",
                    confidence="Confirmed",
                    impact="Low",
                    effort="Low",
                    risk="Low",
                    recommendation="Include a clear <h1> heading reflecting the primary topic of the page.",
                    verification_method="Fetch HTML and verify a descriptive <h1> element is present.",
                    observed_at=obs,
                    limitations=["Raw HTML check only; client-side JS-injected headings are not evaluated in Tier 1."],
                )
            )
        elif len(h1s) > 1:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Multiple <h1> headings observed on page",
                    description=(
                        f"Observed {len(h1s)} <h1> elements. While HTML permits multiple <h1> elements in "
                        "sectioning roots, a single primary <h1> usually provides clearer document structure."
                    ),
                    evidence_summary=f"Observed {len(h1s)} <h1> headings.",
                    measured_values={"h1_count": len(h1s)},
                    rule_provenance="industry_practice",
                    source_reference_url=_HTML_REF,
                    severity="Informational",
                    confidence="Confirmed",
                    impact="Low",
                    effort="Low",
                    risk="Low",
                    recommendation="Use a single primary <h1> for the main page title and <h2>–<h6> for subsections.",
                    verification_method="Inspect heading outline in HTML and verify clean hierarchy.",
                    observed_at=obs,
                )
            )

        if empty_headings:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Empty heading element(s) detected",
                    description=f"Found {len(empty_headings)} heading element(s) with no visible text.",
                    evidence_summary=f"Found {len(empty_headings)} empty heading element(s).",
                    measured_values={"empty_heading_levels": [h.level for h in empty_headings]},
                    rule_provenance="industry_practice",
                    source_reference_url=_HTML_REF,
                    severity="Low",
                    confidence="Confirmed",
                    impact="Low",
                    effort="Low",
                    risk="Low",
                    recommendation="Remove empty heading tags or populate them with meaningful text.",
                    verification_method="Inspect heading elements in HTML and confirm none are empty.",
                    observed_at=obs,
                )
            )

        # 4. Images: missing alt attribute & missing width/height (CLS risk)
        missing_alt = [img for img in ext.images if img.alt is None]
        if missing_alt:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Images missing alt attribute",
                    description=(
                        f"{len(missing_alt)} of {len(ext.images)} <img> element(s) omit the 'alt' attribute, "
                        "reducing accessibility and image search context."
                    ),
                    evidence_summary=f"{len(missing_alt)} image(s) missing the alt attribute.",
                    measured_values={
                        "total_images": len(ext.images),
                        "missing_alt_count": len(missing_alt),
                        "sample_srcs": [img.src for img in missing_alt[:5]],
                    },
                    rule_provenance="official_requirement",
                    source_reference_url=_IMAGE_REF,
                    severity="Medium",
                    confidence="Confirmed",
                    impact="Medium",
                    effort="Low",
                    risk="Low",
                    recommendation="Add descriptive alt text for informative images and explicit alt='' for purely decorative images.",
                    verification_method="Fetch HTML and verify every <img> element includes an alt attribute.",
                    observed_at=obs,
                )
            )

        missing_dims = [img for img in ext.images if not img.width or not img.height]
        if missing_dims:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Images missing explicit width and/or height attributes",
                    description=(
                        f"{len(missing_dims)} of {len(ext.images)} <img> element(s) omit explicit width/height "
                        "attributes, which can contribute to Cumulative Layout Shift (CLS). Note: do NOT blanket "
                        "lazy-load above-the-fold hero/LCP images."
                    ),
                    evidence_summary=f"{len(missing_dims)} image(s) lack explicit width or height attributes.",
                    measured_values={
                        "total_images": len(ext.images),
                        "missing_dimensions_count": len(missing_dims),
                    },
                    rule_provenance="industry_practice",
                    source_reference_url="https://web.dev/articles/optimize-cls",
                    severity="Low",
                    confidence="Confirmed",
                    impact="Medium",
                    effort="Low",
                    risk="Low",
                    recommendation=(
                        "Declare explicit width and height attributes (or CSS aspect-ratio) on images to reserve layout space; "
                        "keep above-the-fold LCP images eager-loaded rather than lazy-loaded."
                    ),
                    verification_method="Inspect <img> tags for width/height attributes and verify CLS in lab/field tools.",
                    observed_at=obs,
                )
            )

        # 5. Missing <html lang> and <meta name="viewport">
        if not ext.html_lang:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Missing lang attribute on <html> element",
                    description="The root <html> element does not declare a 'lang' attribute for document language.",
                    evidence_summary="Observed missing <html lang='...'> attribute.",
                    measured_values={"html_lang": None},
                    rule_provenance="industry_practice",
                    source_reference_url=_HTML_REF,
                    severity="Low",
                    confidence="Confirmed",
                    impact="Low",
                    effort="Low",
                    risk="Low",
                    recommendation="Set a valid BCP 47 language code on the root <html> element (e.g., <html lang='en'>).",
                    verification_method="Fetch HTML and verify <html lang='...'> is present.",
                    observed_at=obs,
                )
            )

        if not ext.viewport:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=url,
                    affected_url_count=1,
                    title="Missing <meta name='viewport'> tag",
                    description="The page omits a responsive viewport meta tag, which can degrade mobile rendering.",
                    evidence_summary="No <meta name='viewport'> tag found in HTML.",
                    measured_values={"viewport": None},
                    rule_provenance="industry_practice",
                    source_reference_url="https://developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing",
                    severity="Medium",
                    confidence="Confirmed",
                    impact="Medium",
                    effort="Low",
                    risk="Low",
                    recommendation="Add <meta name='viewport' content='width=device-width, initial-scale=1'> inside <head>.",
                    verification_method="Fetch HTML and verify the viewport meta tag is present.",
                    observed_at=obs,
                )
            )

    # 6. Duplicate titles and duplicate meta descriptions across audited set (1 finding per duplicate group)
    for title_val, dup_urls in sorted(titles_to_urls.items()):
        if len(dup_urls) > 1:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=dup_urls[0],
                    affected_url_count=len(dup_urls),
                    title="Duplicate <title> across multiple audited pages",
                    description=(
                        f"{len(dup_urls)} audited HTTP 200 pages share the identical <title> value, "
                        "reducing differentiation in search results."
                    ),
                    evidence_summary=f"{len(dup_urls)} pages share title {redact_text(title_val[:80])!r}.",
                    measured_values={
                        "duplicate_title": redact_text(title_val[:120]),
                        "affected_urls": [redact_url(u) for u in dup_urls[:20]],
                        "count": len(dup_urls),
                    },
                    rule_provenance="industry_practice",
                    source_reference_url=_TITLE_REF,
                    severity="Medium",
                    confidence="Confirmed",
                    impact="Medium",
                    effort="Low",
                    risk="Low",
                    recommendation="Author distinct, page-specific <title> tags for each indexable URL.",
                    verification_method="Re-crawl affected URLs and verify each has a unique <title>.",
                    observed_at=now_iso,
                )
            )

    for desc_val, dup_urls in sorted(descs_to_urls.items()):
        if len(dup_urls) > 1:
            seq += 1
            findings.append(
                _make_finding(
                    seq=seq,
                    affected_url=dup_urls[0],
                    affected_url_count=len(dup_urls),
                    title="Duplicate meta description across multiple audited pages",
                    description=f"{len(dup_urls)} audited HTTP 200 pages share the exact same meta description.",
                    evidence_summary=f"{len(dup_urls)} pages share an identical meta description.",
                    measured_values={
                        "duplicate_description_preview": redact_text(desc_val[:120]),
                        "affected_urls": [redact_url(u) for u in dup_urls[:20]],
                        "count": len(dup_urls),
                    },
                    rule_provenance="industry_practice",
                    source_reference_url=_SNIPPET_REF,
                    severity="Low",
                    confidence="Confirmed",
                    impact="Low",
                    effort="Low",
                    risk="Low",
                    recommendation="Provide unique, concise meta descriptions tailored to each page.",
                    verification_method="Re-crawl affected URLs and confirm meta descriptions are unique.",
                    observed_at=now_iso,
                )
            )

    return findings
