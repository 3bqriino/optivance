"""International SEO and hreflang audit across HTML, HTTP Link headers, and XML sitemaps (stdlib only)."""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any

from urllib.parse import urlsplit

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.errors import URLValidationError
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult, is_redirect_alias
from scripts.discovery.url_discovery import normalize_url

_HREFLANG_REF = "https://developers.google.com/search/docs/specialty/international/localized-versions"

# Common ISO 639-1 / BCP 47 primary language + optional script + optional ISO 3166-1 alpha-2 region.
# Explicitly rejects common mistake 'UK' (valid ISO 3166-1 code is 'GB').
_BCP47_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-(?:[A-Z]{2}|[0-9]{3}))?$")
_INVALID_REGION_ALIASES: frozenset[str] = frozenset({"UK"})


def is_valid_hreflang_code(code: str) -> bool:
    """Validate BCP 47 hreflang code or 'x-default'."""
    if not isinstance(code, str) or not code.strip():
        return False
    raw = code.strip()
    if raw.lower() == "x-default":
        return True
    parts = raw.split("-")
    # Normalize casing: lang lower, script Title, region UPPER
    if len(parts) == 1:
        normalized = parts[0].lower()
    elif len(parts) == 2:
        if len(parts[1]) == 4:
            normalized = f"{parts[0].lower()}-{parts[1].title()}"
        else:
            region = parts[1].upper()
            if region in _INVALID_REGION_ALIASES:
                return False
            normalized = f"{parts[0].lower()}-{region}"
    elif len(parts) == 3:
        region = parts[2].upper()
        if region in _INVALID_REGION_ALIASES:
            return False
        normalized = f"{parts[0].lower()}-{parts[1].title()}-{region}"
    else:
        return False
    return bool(_BCP47_RE.match(normalized))


def _canonical_code(code: str) -> str:
    return code.strip().lower()


def _safe_norm(url: str) -> str:
    try:
        return normalize_url(url)
    except URLValidationError:
        return url


def audit_hreflang(crawl: CrawlResult) -> list[dict[str, Any]]:
    """Audit HTML, HTTP Link header, and sitemap hreflang annotations for consistency and reciprocity."""
    findings: list[dict[str, Any]] = []
    seq = 0
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")

    # Collect per-URL hreflang annotations across all 3 sources: url -> list[(source, code, target_url)]
    annotations: dict[str, list[tuple[str, str, str]]] = {}

    for url, page in crawl.pages.items():
        if is_redirect_alias(crawl, url):
            continue
        items: list[tuple[str, str, str]] = []
        if page.extracted is not None:
            for code, target in page.extracted.hreflang_links:
                items.append(("html", code, _safe_norm(target)))
        for code, target in page.http_hreflangs:
            items.append(("http_link", code, _safe_norm(target)))
        if items:
            annotations[url] = items

    for url, sm_items in crawl.sitemap_hreflangs.items():
        norm_u = _safe_norm(url)
        for code, target in sm_items:
            annotations.setdefault(norm_u, []).append(("sitemap", code, _safe_norm(target)))

    # Build lookup of url -> set of target URLs referenced via hreflang (for reciprocity check)
    targets_by_url: dict[str, set[str]] = {
        u: {t for _, _, t in items} for u, items in annotations.items()
    }

    for url in sorted(annotations):
        items = annotations[url]
        page = crawl.pages.get(url)
        obs = page.observed_at if page and page.observed_at else now_iso

        # 1. Invalid language/region tags
        invalid_codes = [code for _, code, _ in items if not is_valid_hreflang_code(code)]
        if invalid_codes:
            seq += 1
            findings.append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "finding_id": f"OPT-HREF-{seq:04d}",
                    "category": "international",
                    "affected_url": redact_url(url),
                    "affected_url_count": 1,
                    "finding_title": "Invalid hreflang language or region code detected",
                    "description": (
                        f"Found invalid hreflang code(s): {', '.join(invalid_codes)}. "
                        "Hreflang values must use valid ISO 639-1 language codes, optional ISO 3166-1 "
                        "alpha-2 region codes (e.g., en-GB, not en-UK), or 'x-default'."
                    ),
                    "evidence": {
                        "summary": f"Invalid hreflang code(s): {', '.join(invalid_codes)}.",
                        "measured_values": {"invalid_hreflang_codes": invalid_codes},
                        "limitations": [],
                    },
                    "evidence_source": "direct_http",
                    "rule_provenance": "official_requirement",
                    "source_reference_url": _HREFLANG_REF,
                    "observed_at": obs,
                    "severity": "High",
                    "confidence": "Confirmed",
                    "impact": "Medium",
                    "effort": "Low",
                    "risk": "Low",
                    "recommendation": "Replace invalid hreflang codes with valid BCP 47 language/region tags or 'x-default'.",
                    "verification_method": "Inspect HTML, HTTP Link headers, and XML sitemaps for valid hreflang codes.",
                    "status": "open",
                    "suppression_reason": None,
                }
            )

        # 2. Duplicate / conflicting hreflang codes on the same URL
        code_to_targets: dict[str, set[str]] = {}
        for _, code, target in items:
            code_to_targets.setdefault(_canonical_code(code), set()).add(target)
        conflicts = {c: sorted(t) for c, t in code_to_targets.items() if len(t) > 1}
        if conflicts:
            seq += 1
            findings.append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "finding_id": f"OPT-HREF-{seq:04d}",
                    "category": "international",
                    "affected_url": redact_url(url),
                    "affected_url_count": 1,
                    "finding_title": "Conflicting hreflang targets declared for the same locale",
                    "description": (
                        "The same hreflang language/region code maps to multiple different URLs on this page "
                        "(or across HTML, HTTP Link, and sitemap declarations)."
                    ),
                    "evidence": {
                        "summary": f"Conflicting hreflang locale(s): {', '.join(sorted(conflicts))}.",
                        "measured_values": {
                            "conflicts": {k: [redact_url(v) for v in vs] for k, vs in conflicts.items()}
                        },
                        "limitations": [],
                    },
                    "evidence_source": "direct_http",
                    "rule_provenance": "official_requirement",
                    "source_reference_url": _HREFLANG_REF,
                    "observed_at": obs,
                    "severity": "High",
                    "confidence": "Confirmed",
                    "impact": "Medium",
                    "effort": "Low",
                    "risk": "Low",
                    "recommendation": "Ensure each hreflang locale points to exactly one canonical URL across all declaration methods.",
                    "verification_method": "Compare HTML, HTTP Link, and sitemap hreflang sets for consistency.",
                    "status": "open",
                    "suppression_reason": None,
                }
            )

        # 3. Missing self-referencing hreflang
        if url not in targets_by_url.get(url, set()):
            seq += 1
            findings.append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "finding_id": f"OPT-HREF-{seq:04d}",
                    "category": "international",
                    "affected_url": redact_url(url),
                    "affected_url_count": 1,
                    "finding_title": "Missing self-referencing hreflang annotation",
                    "description": (
                        "Pages using hreflang should include a self-referencing hreflang entry pointing to themselves."
                    ),
                    "evidence": {
                        "summary": "Page declares hreflang alternates but omits a self-referencing entry.",
                        "measured_values": {
                            "declared_targets": [redact_url(t) for t in sorted(targets_by_url[url])]
                        },
                        "limitations": [],
                    },
                    "evidence_source": "direct_http",
                    "rule_provenance": "official_requirement",
                    "source_reference_url": _HREFLANG_REF,
                    "observed_at": obs,
                    "severity": "Medium",
                    "confidence": "Confirmed",
                    "impact": "Medium",
                    "effort": "Low",
                    "risk": "Low",
                    "recommendation": "Add a self-referencing hreflang annotation for this page's own locale.",
                    "verification_method": "Verify the page's hreflang set includes its own canonical URL.",
                    "status": "open",
                    "suppression_reason": None,
                }
            )

        # 4. Missing reciprocal hreflang & non-200/redirecting targets (only for targets actually crawled)
        missing_recip: list[str] = []
        bad_targets: list[dict[str, Any]] = []
        for target in sorted(targets_by_url.get(url, set())):
            if target == url:
                continue
            target_page = crawl.pages.get(target)
            if target_page is None:
                continue  # Don't falsely accuse uncrawled targets of missing reciprocity
            if target_page.http_status is not None and target_page.http_status != 200:
                bad_targets.append({"target": redact_url(target), "http_status": target_page.http_status})
            elif target_page.crawlability == "redirected":
                bad_targets.append({"target": redact_url(target), "redirected_to": redact_url(target_page.final_url)})
            elif url not in targets_by_url.get(target, set()):
                missing_recip.append(redact_url(target))

        if missing_recip:
            seq += 1
            findings.append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "finding_id": f"OPT-HREF-{seq:04d}",
                    "category": "international",
                    "affected_url": redact_url(url),
                    "affected_url_count": 1,
                    "finding_title": "Missing reciprocal hreflang return link from alternate URL",
                    "description": (
                        "One or more crawled hreflang target pages do not include a return hreflang link "
                        "pointing back to this page. Search engines may ignore non-reciprocal hreflang pairs."
                    ),
                    "evidence": {
                        "summary": f"{len(missing_recip)} crawled alternate URL(s) lack a return hreflang link.",
                        "measured_values": {"missing_reciprocal_targets": missing_recip},
                        "limitations": ["Reciprocity checked only for alternate URLs included in the crawl scope."],
                    },
                    "evidence_source": "direct_http",
                    "rule_provenance": "official_requirement",
                    "source_reference_url": _HREFLANG_REF,
                    "observed_at": obs,
                    "severity": "Medium",
                    "confidence": "Confirmed",
                    "impact": "Medium",
                    "effort": "Low",
                    "risk": "Low",
                    "recommendation": "Add matching bidirectional hreflang return annotations on all alternate language pages.",
                    "verification_method": "Crawl both source and alternate URLs and confirm mutual hreflang references.",
                    "status": "open",
                    "suppression_reason": None,
                }
            )

        if bad_targets:
            seq += 1
            findings.append(
                {
                    "schema_version": SCHEMA_VERSION,
                    "finding_id": f"OPT-HREF-{seq:04d}",
                    "category": "international",
                    "affected_url": redact_url(url),
                    "affected_url_count": 1,
                    "finding_title": "Hreflang target returns non-200 status or redirects",
                    "description": "One or more hreflang annotations point to a redirecting or error URL instead of a direct HTTP 200 URL.",
                    "evidence": {
                        "summary": f"{len(bad_targets)} hreflang target(s) returned non-200 or redirected.",
                        "measured_values": {"problematic_targets": bad_targets},
                        "limitations": [],
                    },
                    "evidence_source": "direct_http",
                    "rule_provenance": "official_requirement",
                    "source_reference_url": _HREFLANG_REF,
                    "observed_at": obs,
                    "severity": "High",
                    "confidence": "Confirmed",
                    "impact": "Medium",
                    "effort": "Low",
                    "risk": "Low",
                    "recommendation": "Update hreflang annotations to point directly to final canonical HTTP 200 URLs.",
                    "verification_method": "Fetch each hreflang target URL and confirm direct HTTP 200 status.",
                    "status": "open",
                    "suppression_reason": None,
                }
            )

    # 5. F1 — Detect credible multilingual alternate page groups lacking reciprocal hreflang
    _LOCALE_SEG_RE = re.compile(r"^[a-z]{2}(?:-[a-z]{2})?$", re.I)
    path_groups: dict[str, list[tuple[str, str]]] = {}  # stripped_path -> [(primary_lang, url)]
    lang_pages: dict[str, list[str]] = {}
    for url, page in sorted(crawl.pages.items()):
        if page.http_status != 200 or page.extracted is None or is_redirect_alias(crawl, url):
            continue
        raw_lang = (page.extracted.html_lang or "").strip()
        if not raw_lang or not is_valid_hreflang_code(raw_lang):
            continue
        primary_lang = raw_lang.split("-", 1)[0].lower()
        lang_pages.setdefault(primary_lang, []).append(url)

        parsed_path = urlsplit(url).path or "/"
        segs = [s for s in parsed_path.split("/") if s]
        if segs and _LOCALE_SEG_RE.match(segs[0]) and segs[0].split("-", 1)[0].lower() == primary_lang:
            remainder = "/" + "/".join(segs[1:])
            path_groups.setdefault(remainder, []).append((primary_lang, url))

    if len(lang_pages) >= 2:
        for remainder, members in sorted(path_groups.items()):
            distinct_langs = sorted({lang for lang, _ in members})
            if len(distinct_langs) < 2:
                continue
            member_urls = [u for _, u in members]
            # Check if members already have mutual hreflang links between each other
            all_reciprocal = True
            for u in member_urls:
                u_targets = targets_by_url.get(u, set())
                for other in member_urls:
                    if other != u and other not in u_targets:
                        all_reciprocal = False
                        break
                if not all_reciprocal:
                    break
            if not all_reciprocal:
                seq += 1
                findings.append(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "finding_id": f"OPT-HREF-{seq:04d}",
                        "category": "international",
                        "affected_url": redact_url(member_urls[0]),
                        "affected_url_count": len(member_urls),
                        "finding_title": "Multilingual alternate pages detected without reciprocal hreflang annotations",
                        "description": (
                            f"Detected {len(member_urls)} alternate-language page(s) sharing locale-stripped "
                            f"path '{remainder}' across languages {distinct_langs}, without reciprocal hreflang "
                            "declarations linking the localized versions."
                        ),
                        "evidence": {
                            "summary": (
                                f"Locale-prefixed alternate pages for '{remainder}' ({', '.join(distinct_langs)}) "
                                "lack reciprocal hreflang annotations."
                            ),
                            "measured_values": {
                                "normalized_group_path": remainder,
                                "languages": distinct_langs,
                                "alternate_urls": [redact_url(u) for u in member_urls],
                            },
                            "limitations": [
                                "Detected from bounded crawl of locale-prefixed paths and declared html[lang]; "
                                "verify whether pages are true translations or region-specific content."
                            ],
                        },
                        "evidence_source": "direct_http",
                        "rule_provenance": "official_requirement",
                        "source_reference_url": _HREFLANG_REF,
                        "observed_at": now_iso,
                        "severity": "Medium",
                        "confidence": "Medium",
                        "impact": "Medium",
                        "effort": "Low",
                        "risk": "Low",
                        "recommendation": (
                            "Add reciprocal rel='alternate' hreflang annotations (including self-referencing "
                            "and optional x-default entries) across localized alternate pages."
                        ),
                        "verification_method": "Crawl localized alternates and confirm reciprocal hreflang links.",
                        "status": "open",
                        "suppression_reason": None,
                    }
                )

    return findings
