"""Programmatic SEO safeguards against Scaled Content Abuse and doorway pages (stdlib only).

Requires a documented unique-value criterion and explicit human review before
approving programmatic expansion; blocks near-duplicate/template-swap mass generation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from scripts.search.keyword_research import _meaningful_tokens

ALLOWED_PROGRAMMATIC_PATTERNS: frozenset[str] = frozenset(
    {
        "location_pages",
        "product_category",
        "comparison_pages",
        "dataset_driven",
        "template_content",
        "scaled_landing_pages",
    }
)


@dataclass(frozen=True)
class ProgrammaticPagePlan:
    pattern_type: str
    planned_page_count: int
    unique_value_criterion: str
    data_source_defensibility: str  # "first_party_proprietary" | "verified_public_structured" | "editorial_curated" | "template_swap_only"
    human_review_plan: str
    sample_page_texts: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProgrammaticRiskAssessment:
    approved_for_planning: bool
    risk_level: str  # "Low" | "Medium" | "High"
    detected_risks: tuple[str, ...]
    required_safeguards: tuple[str, ...]
    human_approval_required: bool
    max_template_similarity: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "approved_for_planning": self.approved_for_planning,
            "risk_level": self.risk_level,
            "detected_risks": list(self.detected_risks),
            "required_safeguards": list(self.required_safeguards),
            "human_approval_required": self.human_approval_required,
            "max_template_similarity": self.max_template_similarity,
        }


def _pairwise_max_jaccard(samples: tuple[str, ...]) -> float | None:
    if len(samples) < 2:
        return None
    token_sets = [_meaningful_tokens(s.lower()) for s in samples]
    max_sim = 0.0
    for i in range(len(token_sets)):
        for j in range(i + 1, len(token_sets)):
            u = token_sets[i] | token_sets[j]
            if not u:
                continue
            sim = len(token_sets[i] & token_sets[j]) / len(u)
            if sim > max_sim:
                max_sim = sim
    return round(max_sim, 3)


def evaluate_programmatic_plan(plan: ProgrammaticPagePlan) -> ProgrammaticRiskAssessment:
    """Evaluate a programmatic SEO plan against Scaled Content Abuse and doorway risks."""
    risks: list[str] = []
    safeguards: list[str] = []

    if plan.pattern_type not in ALLOWED_PROGRAMMATIC_PATTERNS:
        risks.append(f"Unrecognized programmatic pattern type: {plan.pattern_type!r}.")

    if not plan.unique_value_criterion or len(plan.unique_value_criterion.strip()) < 20:
        risks.append("Missing concrete 'unique_value_criterion' justifying why each page provides distinct user value.")

    if plan.data_source_defensibility == "template_swap_only":
        risks.append("Doorway / Scaled Content Abuse risk: pages rely solely on template/location token substitution.")

    if plan.planned_page_count > 5 and (not plan.human_review_plan or len(plan.human_review_plan.strip()) < 15):
        risks.append(
            f"Mass-generation batch ({plan.planned_page_count} pages > 5) lacks a documented human editorial review plan."
        )

    max_sim = _pairwise_max_jaccard(plan.sample_page_texts)
    if max_sim is not None and max_sim >= 0.85:
        risks.append(
            f"Near-identical template duplication detected across sample pages (Jaccard similarity {max_sim:.2f} >= 0.85)."
        )

    if plan.sample_page_texts and any(len(s.split()) < 30 for s in plan.sample_page_texts):
        risks.append("Sample programmatic page(s) show thin boilerplate signals (<30 words) without substantive data.")

    if plan.planned_page_count > 5:
        safeguards.append("Explicit human approval and batch-level quality review required before publishing (>5 pages).")
    safeguards.append("Verify every generated page supplies unique first-party or verified structured value.")
    safeguards.append("Audit sample output against Google Scaled Content Abuse and Doorway Abuse spam policies.")

    high_risk = (
        plan.data_source_defensibility == "template_swap_only"
        or plan.planned_page_count > 5
        or len(risks) >= 2
    )
    risk_level = "High" if high_risk else ("Medium" if risks else "Low")
    approved = len(risks) == 0

    return ProgrammaticRiskAssessment(
        approved_for_planning=approved,
        risk_level=risk_level,
        detected_risks=tuple(risks),
        required_safeguards=tuple(safeguards),
        human_approval_required=(plan.planned_page_count > 5 or risk_level == "High"),
        max_template_similarity=max_sim,
    )
