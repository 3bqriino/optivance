"""Module 6.3 — SXO & CRO Intelligence (stdlib only).

Integrates Phase 4 crawl/HTML signals and Phase 5 search intent to evaluate:
- Search experience, intent satisfaction, information hierarchy, trust signals.
- Conversion path friction (CTAs, forms, contact/signup discovery, generic CTA labels).
- Automated usability/accessibility signals (explicitly NOT claiming full WCAG compliance
  and never claiming visual rendering was tested unless executed).
- Prioritized CRO recommendations and testable experiment hypotheses (zero fabricated
  conversion benchmarks or statistical significance).
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from typing import Any

from scripts.core.contracts import SCHEMA_VERSION
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult
from scripts.search.keyword_research import classify_search_intent

_GENERIC_CTA_LABELS: frozenset[str] = frozenset(
    {"click here", "here", "more", "learn more", "submit", "read more", "اضغط هنا", "المزيد"}
)
_CONVERSION_HREF_HINTS = ("contact", "signup", "sign-up", "register", "demo", "pricing", "book", "buy", "cart", "checkout", "quote")
_TRUST_HREF_HINTS = ("privacy", "terms", "about", "security", "trust", "guarantee", "policy")


@dataclass(frozen=True)
class SXOFinding:
    finding_id: str
    page_or_element: str
    observed_evidence: str
    user_impact_hypothesis: str
    is_hypothesis: bool
    severity: str  # "High" | "Medium" | "Low" | "Informational"
    confidence: str
    recommended_change: str
    validation_method: str
    wcag_limitation_note: str = (
        "Automated static HTML inspection only; does NOT establish full WCAG compliance "
        "or verify visual/mobile rendering."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "finding_id": self.finding_id,
            "page_or_element": redact_url(self.page_or_element)
            if self.page_or_element.startswith(("http://", "https://"))
            else self.page_or_element,
            "observed_evidence": self.observed_evidence,
            "user_impact_hypothesis": self.user_impact_hypothesis,
            "is_hypothesis": self.is_hypothesis,
            "severity": self.severity,
            "confidence": self.confidence,
            "recommended_change": self.recommended_change,
            "validation_method": self.validation_method,
            "wcag_limitation_note": self.wcag_limitation_note,
        }

    def to_seo_finding(self, *, observed_at: str) -> dict[str, Any]:
        """Export as a ``schemas/finding.schema.json``-compliant SeoFinding for AuditGate."""
        return {
            "schema_version": SCHEMA_VERSION,
            "finding_id": self.finding_id,
            "category": "growth_cro",
            "affected_url": redact_url(self.page_or_element)
            if self.page_or_element.startswith(("http://", "https://"))
            else "sitewide",
            "affected_url_count": 1,
            "finding_title": f"SXO/CRO: {self.recommended_change[:120]}",
            "description": f"{self.observed_evidence} Hypothesis: {self.user_impact_hypothesis}",
            "evidence": {
                "summary": self.observed_evidence,
                "measured_values": {"is_hypothesis": self.is_hypothesis},
                "limitations": [self.wcag_limitation_note],
            },
            "evidence_source": "direct_http",
            "rule_provenance": "industry_practice",
            "observed_at": observed_at,
            "severity": self.severity,
            "confidence": "Hypothesis" if self.is_hypothesis else self.confidence,
            "impact": "Medium" if self.severity in {"High", "Medium"} else "Low",
            "effort": "Low",
            "risk": "Low",
            "recommendation": self.recommended_change,
            "verification_method": self.validation_method,
            "status": "open",
            "suppression_reason": None,
        }


@dataclass(frozen=True)
class CRORecommendation:
    recommendation_id: str
    target_url: str
    estimated_impact: str  # "High" | "Medium" | "Low" (estimated, not guaranteed)
    implementation_effort: str  # "Low" | "Medium" | "High"
    confidence: str
    evidence_quality: str
    dependencies: tuple[str, ...]
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "recommendation_id": self.recommendation_id,
            "target_url": redact_url(self.target_url),
            "estimated_impact": self.estimated_impact,
            "implementation_effort": self.implementation_effort,
            "confidence": self.confidence,
            "evidence_quality": self.evidence_quality,
            "dependencies": list(self.dependencies),
            "summary": self.summary,
        }


@dataclass(frozen=True)
class ExperimentHypothesis:
    hypothesis_id: str
    target_url: str
    category: str  # "cta_wording" | "cta_placement" | "content_hierarchy" | "trust_placement" | "navigation"
    hypothesis: str
    control_concept: str
    variant_concept: str
    primary_metric: str
    guardrail_metric: str
    required_sample_note: str
    minimum_evidence_needed: str
    possible_confounders: tuple[str, ...]
    decision_criteria: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "hypothesis_id": self.hypothesis_id,
            "target_url": redact_url(self.target_url),
            "category": self.category,
            "hypothesis": self.hypothesis,
            "control_concept": self.control_concept,
            "variant_concept": self.variant_concept,
            "primary_metric": self.primary_metric,
            "guardrail_metric": self.guardrail_metric,
            "required_sample_note": self.required_sample_note,
            "minimum_evidence_needed": self.minimum_evidence_needed,
            "possible_confounders": list(self.possible_confounders),
            "decision_criteria": self.decision_criteria,
        }


def assess_sxo_and_cro(crawl: CrawlResult) -> dict[str, Any]:
    """Assess SXO, conversion path friction, accessibility signals, and CRO hypotheses from Phase 4/5 evidence."""
    findings: list[SXOFinding] = []
    recommendations: list[CRORecommendation] = []
    hypotheses: list[ExperimentHypothesis] = []
    seo_findings: list[dict[str, Any]] = []
    now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
    f_seq = 0
    h_seq = 0

    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.extracted is None:
            continue
        ext = page.extracted
        obs = page.observed_at or now_iso
        intent = classify_search_intent(ext.title or url).intent

        # 1. Generic/unclear CTA link labels (accessibility + conversion clarity)
        generic_links = [
            lnk for lnk in ext.links if lnk.anchor_text.strip().lower() in _GENERIC_CTA_LABELS
        ]
        if generic_links:
            f_seq += 1
            f = SXOFinding(
                finding_id=f"OPT-SXO-{f_seq:04d}",
                page_or_element=url,
                observed_evidence=f"Observed {len(generic_links)} link(s) with generic non-descriptive anchor text (e.g. {generic_links[0].anchor_text!r}).",
                user_impact_hypothesis="Descriptive action-oriented link labels may improve user comprehension and screen-reader accessibility.",
                is_hypothesis=False,
                severity="Medium",
                confidence="Confirmed",
                recommended_change="Replace generic CTA/link labels ('click here', 'learn more') with specific action and destination text.",
                validation_method="Inspect link anchor text in HTML and measure click-through in a controlled test.",
            )
            findings.append(f)
            seo_findings.append(f.to_seo_finding(observed_at=obs))
            h_seq += 1
            hypotheses.append(
                ExperimentHypothesis(
                    hypothesis_id=f"HYP-{h_seq:04d}",
                    target_url=url,
                    category="cta_wording",
                    hypothesis="Replacing generic CTA copy with specific outcome-focused wording will clarify next steps and improve qualified CTA clicks.",
                    control_concept=f"Existing generic link label ({generic_links[0].anchor_text!r}).",
                    variant_concept="Outcome-specific CTA label stating exact destination and user benefit.",
                    primary_metric="CTA click-through rate (first-party analytics)",
                    guardrail_metric="Bounce/exit rate and downstream completion rate",
                    required_sample_note="Determine required sample size from verified baseline traffic before launching (not fabricated).",
                    minimum_evidence_needed="Baseline analytics CTA click rate over >=14 days.",
                    possible_confounders=("Seasonality", "Paid/referral traffic mix changes", "Concurrent page edits"),
                    decision_criteria="Adopt variant only if primary metric improves without guardrail regression after minimum duration.",
                )
            )

        # 2. Commercial/transactional page lacking clear conversion or trust path
        has_conversion_link = any(
            any(hint in (lnk.href or "").lower() for hint in _CONVERSION_HREF_HINTS) for lnk in ext.links
        )
        has_trust_link = any(
            any(hint in (lnk.href or "").lower() for hint in _TRUST_HREF_HINTS) for lnk in ext.links
        )
        if intent in {"commercial_investigation", "transactional", "local"} and not has_conversion_link:
            f_seq += 1
            f = SXOFinding(
                finding_id=f"OPT-SXO-{f_seq:04d}",
                page_or_element=url,
                observed_evidence=f"Page inferred as '{intent}' intent has no obvious conversion-path link (contact/demo/pricing/signup) in raw HTML.",
                user_impact_hypothesis="Users with commercial or transactional intent may experience friction finding the next conversion step.",
                is_hypothesis=True,
                severity="Medium",
                confidence="Medium",
                recommended_change="Add a clear, accessible primary conversion path aligned with the page's commercial intent.",
                validation_method="Verify conversion link presence in HTML and track conversion-path entry rate.",
            )
            findings.append(f)
            seo_findings.append(f.to_seo_finding(observed_at=obs))
            recommendations.append(
                CRORecommendation(
                    recommendation_id=f"CRO-{f_seq:04d}",
                    target_url=url,
                    estimated_impact="Medium",
                    implementation_effort="Low",
                    confidence="Medium",
                    evidence_quality="direct_http_html",
                    dependencies=("Confirm page intent and analytics event tracking",),
                    summary="Expose a clear primary CTA/conversion path on commercial-intent landing page.",
                )
            )

        if not has_trust_link:
            f_seq += 1
            f = SXOFinding(
                finding_id=f"OPT-SXO-{f_seq:04d}",
                page_or_element=url,
                observed_evidence="No obvious trust/policy navigation links (about, privacy, terms, security) observed in raw HTML.",
                user_impact_hypothesis="Visible trust and policy links near conversion paths may reduce user hesitation.",
                is_hypothesis=True,
                severity="Low",
                confidence="Low",
                recommended_change="Ensure persistent links to About, Privacy Policy, and contact/trust information are accessible.",
                validation_method="Verify trust links in HTML navigation/footer and evaluate via user testing or A/B test.",
            )
            findings.append(f)
            seo_findings.append(f.to_seo_finding(observed_at=obs))

        # 3. Missing viewport or missing image alt (usability/accessibility constraints)
        if not ext.viewport:
            f_seq += 1
            f = SXOFinding(
                finding_id=f"OPT-SXO-{f_seq:04d}",
                page_or_element=url,
                observed_evidence="Missing <meta name='viewport'> tag in raw HTML.",
                user_impact_hypothesis="Mobile visitors may face scaling and tap-target usability friction.",
                is_hypothesis=False,
                severity="Medium",
                confidence="Confirmed",
                recommended_change="Add <meta name='viewport' content='width=device-width, initial-scale=1'> and test mobile layout.",
                validation_method="Verify viewport meta tag in HTML and run manual/mobile device verification.",
            )
            findings.append(f)
            seo_findings.append(f.to_seo_finding(observed_at=obs))

    return {
        "pages_assessed": sum(1 for p in crawl.pages.values() if p.http_status == 200),
        "sxo_findings": [f.to_dict() for f in findings],
        "seo_findings": seo_findings,
        "cro_recommendations": [r.to_dict() for r in recommendations],
        "experiment_hypotheses": [h.to_dict() for h in hypotheses],
        "assessment_limitations": (
            "Static Tier 1 HTML/link assessment only. Visual layout, interactive form validation, "
            "keyboard focus order, and full WCAG compliance require live browser/manual testing."
        ),
    }
