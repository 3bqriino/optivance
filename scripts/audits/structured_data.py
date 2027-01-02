"""Structured data (JSON-LD & basic Microdata) audit with honest eligibility states (stdlib only).

Explicitly distinguishes five independent layers:
1. Valid JSON syntax.
2. Valid JSON-LD structure (``@context``, ``@type``).
3. Schema.org vocabulary usage.
4. Search-engine rich-result eligibility (only for well-documented Google types;
   returns ``unknown_unverified`` for types without bundled official rules).
5. Actual rich-result display (ALWAYS ``unverified_runtime`` — schema validity
   never guarantees rich-result display).

Every JSON-LD block is treated strictly as untrusted external data via Phase 3
``wrap_untrusted_content()``.
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass, field
from typing import Any

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.redaction import redact_text, redact_url
from scripts.core.trust_boundaries import TrustLevel, wrap_untrusted_content
from scripts.crawler.crawl_site import CrawlResult, is_redirect_alias

_SD_POLICY_REF = "https://developers.google.com/search/docs/appearance/structured-data/sd-policies"

# Well-documented Google Search Central required properties for common types (verified 2026-12-13).
# Types outside this map are reported as eligibility="unknown_unverified" rather than inventing rules.
DOCUMENTED_REQUIRED_PROPERTIES: dict[str, tuple[str, ...]] = {
    "BreadcrumbList": ("itemListElement",),
    "Product": ("name",),
    "FAQPage": ("mainEntity",),
    "Article": ("headline",),
    "NewsArticle": ("headline",),
    "BlogPosting": ("headline",),
    "Organization": ("name",),
    "LocalBusiness": ("name", "address"),
}


@dataclass(frozen=True)
class StructuredDataEntitySummary:
    url: str
    format: str  # "json-ld" | "microdata"
    schema_type: str
    json_syntax_valid: bool
    jsonld_structure_valid: bool
    schema_org_context: bool
    rich_result_eligibility: str  # "eligible_basic_requirements_met" | "missing_required_properties" | "unknown_unverified"
    rich_result_display: str  # Always "unverified_runtime"
    missing_properties: tuple[str, ...] = ()
    injection_signals: tuple[str, ...] = ()


@dataclass
class StructuredDataAuditResult:
    entities: list[StructuredDataEntitySummary] = field(default_factory=list)
    findings: list[dict[str, Any]] = field(default_factory=list)


def _flatten_jsonld_entities(obj: Any, *, inherited_context: Any = None) -> list[tuple[dict[str, Any], Any]]:
    """Extract top-level, @graph, and nested typed entities from a JSON-LD object."""
    entities: list[tuple[dict[str, Any], Any]] = []
    if isinstance(obj, list):
        for item in obj:
            entities.extend(_flatten_jsonld_entities(item, inherited_context=inherited_context))
        return entities
    if not isinstance(obj, dict):
        return entities

    ctx = obj.get("@context", inherited_context)
    if "@graph" in obj and isinstance(obj["@graph"], list):
        for node in obj["@graph"]:
            entities.extend(_flatten_jsonld_entities(node, inherited_context=ctx))
        return entities

    if "@type" in obj:
        entities.append((obj, ctx))
    # Also inspect nested typed dicts (one level deep for structured sub-entities)
    for key, val in obj.items():
        if key.startswith("@"):
            continue
        if isinstance(val, dict) and "@type" in val:
            entities.append((val, ctx))
        elif isinstance(val, list):
            for elem in val:
                if isinstance(elem, dict) and "@type" in elem:
                    entities.append((elem, ctx))
    return entities


def _is_schema_org_context(ctx: Any) -> bool:
    if isinstance(ctx, str):
        return "schema.org" in ctx.lower()
    if isinstance(ctx, list):
        return any(_is_schema_org_context(item) for item in ctx)
    if isinstance(ctx, dict):
        vocab = ctx.get("@vocab", "")
        return isinstance(vocab, str) and "schema.org" in vocab.lower()
    return False


def audit_structured_data(crawl: CrawlResult) -> StructuredDataAuditResult:
    """Extract and audit JSON-LD and Microdata across all crawled HTTP 200 HTML pages."""
    result = StructuredDataAuditResult()
    seq = 0
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")

    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.extracted is None or is_redirect_alias(crawl, url):
            continue
        ext = page.extracted
        obs = page.observed_at or now_iso

        # 1. JSON-LD blocks (wrapped as untrusted data)
        for idx, raw_block in enumerate(ext.json_ld_blocks):
            wrapped = wrap_untrusted_content(
                raw_block,
                source_url=url,
                content_type="application/ld+json",
                evidence_source="direct_http",
                trust_level=TrustLevel.EXTERNAL_WEBPAGE,
                retrieved_at=obs,
                redact_secrets=True,
            )
            try:
                parsed = json.loads(raw_block)
            except json.JSONDecodeError as exc:
                seq += 1
                result.findings.append(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "finding_id": f"OPT-SD-{seq:04d}",
                        "category": "structured_data",
                        "affected_url": redact_url(url),
                        "affected_url_count": 1,
                        "finding_title": "Invalid JSON syntax in application/ld+json script block",
                        "description": (
                            f"JSON-LD block #{idx + 1} failed strict JSON parsing ({exc.msg}). "
                            "Malformed JSON-LD cannot be parsed by search engines."
                        ),
                        "evidence": {
                            "summary": f"JSONDecodeError in JSON-LD block #{idx + 1} at line {exc.lineno}, col {exc.colno}.",
                            "measured_values": {
                                "block_index": idx,
                                "json_syntax_valid": False,
                                "error": exc.msg,
                                "injection_signals": list(wrapped.injection_signals),
                            },
                            "raw_snippet": redact_text(raw_block[:240]),
                            "limitations": [],
                        },
                        "evidence_source": "direct_http",
                        "rule_provenance": "official_requirement",
                        "source_reference_url": _SD_POLICY_REF,
                        "observed_at": obs,
                        "severity": "High",
                        "confidence": "Confirmed",
                        "impact": "Medium",
                        "effort": "Low",
                        "risk": "Low",
                        "recommendation": "Fix the JSON syntax error in the application/ld+json block and re-validate.",
                        "verification_method": "Parse all <script type='application/ld+json'> blocks with a strict JSON parser.",
                        "status": "open",
                        "suppression_reason": None,
                    }
                )
                continue

            entities = _flatten_jsonld_entities(parsed)
            if not entities:
                seq += 1
                result.findings.append(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "finding_id": f"OPT-SD-{seq:04d}",
                        "category": "structured_data",
                        "affected_url": redact_url(url),
                        "affected_url_count": 1,
                        "finding_title": "JSON-LD block missing @type declaration",
                        "description": (
                            f"JSON-LD block #{idx + 1} is valid JSON but declares no '@type' entity."
                        ),
                        "evidence": {
                            "summary": f"JSON-LD block #{idx + 1} contains no '@type' entity.",
                            "measured_values": {
                                "block_index": idx,
                                "json_syntax_valid": True,
                                "jsonld_structure_valid": False,
                            },
                            "limitations": [],
                        },
                        "evidence_source": "direct_http",
                        "rule_provenance": "official_requirement",
                        "source_reference_url": _SD_POLICY_REF,
                        "observed_at": obs,
                        "severity": "Medium",
                        "confidence": "Confirmed",
                        "impact": "Low",
                        "effort": "Low",
                        "risk": "Low",
                        "recommendation": "Include valid '@context' (https://schema.org) and '@type' fields in JSON-LD entities.",
                        "verification_method": "Inspect parsed JSON-LD object for '@context' and '@type'.",
                        "status": "open",
                        "suppression_reason": None,
                    }
                )
                continue

            for entity, ctx in entities:
                raw_type = entity.get("@type")
                types = raw_type if isinstance(raw_type, list) else [raw_type]
                schema_type = str(types[0]) if types else "Unknown"
                has_schema_ctx = _is_schema_org_context(ctx)

                req_props = DOCUMENTED_REQUIRED_PROPERTIES.get(schema_type)
                missing: tuple[str, ...] = ()
                if req_props is None:
                    eligibility = "unknown_unverified"
                else:
                    missing = tuple(
                        prop
                        for prop in req_props
                        if prop not in entity or entity[prop] in (None, "", [], {})
                    )
                    eligibility = (
                        "missing_required_properties" if missing else "eligible_basic_requirements_met"
                    )

                result.entities.append(
                    StructuredDataEntitySummary(
                        url=url,
                        format="json-ld",
                        schema_type=schema_type,
                        json_syntax_valid=True,
                        jsonld_structure_valid=True,
                        schema_org_context=has_schema_ctx,
                        rich_result_eligibility=eligibility,
                        rich_result_display="unverified_runtime",
                        missing_properties=missing,
                        injection_signals=wrapped.injection_signals,
                    )
                )

                if missing:
                    seq += 1
                    result.findings.append(
                        {
                            "schema_version": SCHEMA_VERSION,
                            "finding_id": f"OPT-SD-{seq:04d}",
                            "category": "structured_data",
                            "affected_url": redact_url(url),
                            "affected_url_count": 1,
                            "finding_title": f"JSON-LD {schema_type} missing documented required properties",
                            "description": (
                                f"JSON-LD entity of type '{schema_type}' is missing documented required "
                                f"property/properties: {', '.join(missing)}. Note: adding required properties "
                                "supports eligibility only and does not guarantee rich-result display."
                            ),
                            "evidence": {
                                "summary": f"{schema_type} entity missing required properties: {', '.join(missing)}.",
                                "measured_values": {
                                    "schema_type": schema_type,
                                    "missing_properties": list(missing),
                                    "rich_result_eligibility": eligibility,
                                    "rich_result_display": "unverified_runtime",
                                },
                                "limitations": [
                                    "Static JSON-LD check only; actual rich-result display depends on Google algorithms and policies."
                                ],
                            },
                            "evidence_source": "direct_http",
                            "rule_provenance": "official_requirement",
                            "source_reference_url": _SD_POLICY_REF,
                            "observed_at": obs,
                            "severity": "Medium",
                            "confidence": "Confirmed",
                            "impact": "Medium",
                            "effort": "Low",
                            "risk": "Low",
                            "recommendation": f"Populate the required {schema_type} properties ({', '.join(missing)}) using accurate visible page content.",
                            "verification_method": "Re-fetch HTML, parse JSON-LD, and verify required properties are non-empty.",
                            "status": "open",
                            "suppression_reason": None,
                        }
                    )

        # 2. Basic Microdata extraction
        for md in ext.microdata_items:
            md_type = (md.itemtype or "").rsplit("/", 1)[-1] or "Unknown"
            result.entities.append(
                StructuredDataEntitySummary(
                    url=url,
                    format="microdata",
                    schema_type=md_type,
                    json_syntax_valid=True,
                    jsonld_structure_valid=bool(md.itemtype),
                    schema_org_context=bool(md.itemtype and "schema.org" in md.itemtype.lower()),
                    rich_result_eligibility="unknown_unverified",
                    rich_result_display="unverified_runtime",
                )
            )

    return result
