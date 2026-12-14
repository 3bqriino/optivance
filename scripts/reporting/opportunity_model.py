"""Unified, dependency-aware opportunity and prioritization model (stdlib only).

Integrates Phase 4 technical SEO blockers with Phase 5 keyword, topic, content,
and GEO/AEO opportunities. Explicitly links content-creation opportunities to
critical technical crawlability/indexability dependencies and never fabricates
traffic or revenue projections.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from scripts.core.redaction import redact_data


@dataclass(frozen=True)
class UnifiedOpportunity:
    opportunity_id: str
    opportunity_type: str  # "technical_blocker" | "content_creation" | "content_refresh" | "internal_linking" | "geo_readiness"
    target: str
    business_relevance: str  # "High" | "Medium" | "Low" | "Unspecified"
    search_intent: str
    evidence: tuple[str, ...]
    confidence: str
    expected_work: str  # "Low" | "Medium" | "High"
    dependencies: tuple[str, ...]
    risk: str  # "Low" | "Medium" | "High"
    suggested_next_action: str
    verification_method: str
    priority_rank_score: float  # Transparent internal ordering score (0..100), NOT a traffic forecast

    def to_dict(self) -> dict[str, Any]:
        return {
            "opportunity_id": self.opportunity_id,
            "opportunity_type": self.opportunity_type,
            "target": self.target,
            "business_relevance": self.business_relevance,
            "search_intent": self.search_intent,
            "evidence": list(self.evidence),
            "confidence": self.confidence,
            "expected_work": self.expected_work,
            "dependencies": list(self.dependencies),
            "risk": self.risk,
            "suggested_next_action": self.suggested_next_action,
            "verification_method": self.verification_method,
            "priority_rank_score": self.priority_rank_score,
        }


def build_unified_opportunities(
    *,
    technical_findings: list[dict[str, Any]],
    keyword_analysis: dict[str, Any] | None = None,
    content_audit_result: dict[str, Any] | None = None,
    geo_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a unified, dependency-aware prioritized opportunity list."""
    opportunities: list[UnifiedOpportunity] = []
    seq = 0

    # 1. Identify critical/high technical crawlability & indexability blockers first
    blocker_ids: list[str] = []
    for f in technical_findings:
        sev = str(f.get("severity", ""))
        cat = str(f.get("category", ""))
        if sev in {"Critical", "High"} and cat in {"crawlability", "indexability", "technical_seo"}:
            fid = str(f.get("finding_id", "OPT-TECH"))
            blocker_ids.append(fid)
            seq += 1
            opportunities.append(
                UnifiedOpportunity(
                    opportunity_id=f"OPP-{seq:04d}",
                    opportunity_type="technical_blocker",
                    target=str(f.get("affected_url", "")),
                    business_relevance="High",
                    search_intent="n/a",
                    evidence=(str(f.get("evidence", {}).get("summary", f.get("finding_title", ""))),),
                    confidence=str(f.get("confidence", "Confirmed")),
                    expected_work=str(f.get("effort", "Medium")),
                    dependencies=(),
                    risk=str(f.get("risk", "Medium")),
                    suggested_next_action=str(f.get("recommendation", "")),
                    verification_method=str(f.get("verification_method", "")),
                    priority_rank_score=95.0 if sev == "Critical" else 88.0,
                )
            )

    blocker_deps = tuple(f"resolve_technical_blocker:{bid}" for bid in blocker_ids[:5])

    # 2. Content refresh opportunities from content audit
    if content_audit_result:
        for ref in content_audit_result.get("refresh_recommendations", []):
            seq += 1
            opportunities.append(
                UnifiedOpportunity(
                    opportunity_id=f"OPP-{seq:04d}",
                    opportunity_type="content_refresh",
                    target=str(ref.get("url", "")),
                    business_relevance="Medium",
                    search_intent="mixed",
                    evidence=tuple(str(r) for r in ref.get("reasons", [])),
                    confidence=str(ref.get("confidence", "Medium")),
                    expected_work="Medium",
                    dependencies=blocker_deps,
                    risk="Low",
                    suggested_next_action="Refresh existing page structure, subheadings, internal links, and supporting evidence.",
                    verification_method="Re-crawl updated page and verify heading structure, schema, and internal links.",
                    priority_rank_score=70.0 if not blocker_deps else 58.0,
                )
            )

    # 3. Keyword / content creation opportunities (explicitly dependent on technical blockers if present)
    if keyword_analysis:
        for kw_opp in keyword_analysis.get("opportunities", [])[:15]:
            seq += 1
            is_uncovered = kw_opp.get("existing_coverage") == "uncovered"
            base_score = float(kw_opp.get("heuristic_score", 50.0))
            # Down-rank new content creation slightly when critical technical blockers are unresolved
            adj_score = round(base_score * (0.8 if (is_uncovered and blocker_deps) else 1.0), 2)
            opportunities.append(
                UnifiedOpportunity(
                    opportunity_id=f"OPP-{seq:04d}",
                    opportunity_type="content_creation" if is_uncovered else "content_refresh",
                    target=str(kw_opp.get("normalized_query", "")),
                    business_relevance="Unspecified",
                    search_intent=str(kw_opp.get("intent", "unknown")),
                    evidence=(
                        f"Heuristic score {base_score}/100 (metrics_status={kw_opp.get('metrics_status')}, "
                        f"coverage={kw_opp.get('existing_coverage')}).",
                    ),
                    confidence="Medium",
                    expected_work=str(kw_opp.get("estimated_effort", "Medium")),
                    dependencies=blocker_deps if is_uncovered else (),
                    risk="Low",
                    suggested_next_action=(
                        "Create original content brief and publish after verifying technical readiness."
                        if is_uncovered
                        else "Optimize existing covering URL to better satisfy search intent."
                    ),
                    verification_method="Verify new/updated page is indexable, self-canonical, and internally linked.",
                    priority_rank_score=adj_score,
                )
            )

    # 4. GEO/AEO readiness opportunity if readiness score < 70
    if geo_report and float(geo_report.get("heuristic_readiness_score", 100.0)) < 70.0:
        seq += 1
        opportunities.append(
            UnifiedOpportunity(
                opportunity_id=f"OPP-{seq:04d}",
                opportunity_type="geo_readiness",
                target="sitewide",
                business_relevance="Medium",
                search_intent="informational",
                evidence=(
                    f"GEO/AEO heuristic readiness score {geo_report['heuristic_readiness_score']}/100 "
                    f"(citation_visibility={geo_report.get('ai_citation_visibility_status')}).",
                ),
                confidence="Medium",
                expected_work="Medium",
                dependencies=blocker_deps,
                risk="Low",
                suggested_next_action="Improve direct answer clarity, entity consistency in JSON-LD, and review AI retrieval crawler policy.",
                verification_method="Re-run 'optivance geo analyze' and verify entity consistency and answer-readiness signals.",
                priority_rank_score=65.0 if not blocker_deps else 52.0,
            )
        )

    opportunities.sort(key=lambda o: (-o.priority_rank_score, o.opportunity_id))
    return redact_data(
        {
            "technical_blockers_detected": len(blocker_ids),
            "total_opportunities": len(opportunities),
            "opportunities": [o.to_dict() for o in opportunities],
            "prioritization_disclaimer": (
                "Prioritization uses transparent internal dependency and heuristic rules. "
                "Zero traffic, ranking, or revenue forecasts are generated."
            ),
        }
    )
