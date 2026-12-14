"""Stdlib structural and governance contract validation for Phase 6 Organic Growth artifacts.

Preserves the five authoritative Architecture v1.2 schemas in ``schemas/`` unchanged
while providing deterministic structural and provenance validation for all 7 Phase 6
record types:
1. ``link_opportunity``
2. ``digital_pr_opportunity``
3. ``distribution_plan``
4. ``repurposed_asset``
5. ``sxo_cro_finding``
6. ``growth_experiment``
7. ``learning_record``
"""

from __future__ import annotations

from typing import Any

from scripts.core.contracts import ValidationResult

PHASE6_CONTRACT_TYPES: frozenset[str] = frozenset(
    {
        "link_opportunity",
        "digital_pr_opportunity",
        "distribution_plan",
        "repurposed_asset",
        "sxo_cro_finding",
        "growth_experiment",
        "learning_record",
    }
)

_REQUIRED_KEYS: dict[str, tuple[str, ...]] = {
    "link_opportunity": (
        "opportunity_id",
        "source_identifier",
        "target_website",
        "opportunity_type",
        "topical_relevance",
        "evidence",
        "estimated_effort",
        "potential_value_estimate",
        "confidence",
        "risk_indicators",
        "recommended_next_action",
        "status",
    ),
    "digital_pr_opportunity": (
        "pr_id",
        "story_angle",
        "supporting_evidence",
        "relevant_audience",
        "publication_categories",
        "expert_positioning",
        "editorial_pitch_outline",
        "missing_evidence_warnings",
    ),
    "distribution_plan": (
        "plan_id",
        "original_content_ref",
        "recommended_channels",
        "publication_sequence",
        "auto_publish_permitted",
    ),
    "repurposed_asset": (
        "asset_id",
        "original_content_ref",
        "target_format",
        "target_audience",
        "main_message",
        "content_outline",
        "source_references",
        "editorial_review_required",
        "lifecycle_state",
        "auto_publish_permitted",
    ),
    "sxo_cro_finding": (
        "finding_id",
        "page_or_element",
        "observed_evidence",
        "user_impact_hypothesis",
        "is_hypothesis",
        "severity",
        "confidence",
        "recommended_change",
        "validation_method",
    ),
    "growth_experiment": (
        "experiment_id",
        "objective",
        "hypothesis",
        "target_pages",
        "baseline_evidence",
        "proposed_intervention",
        "primary_kpi",
        "secondary_kpis",
        "guardrail_metrics",
        "expected_direction",
        "required_instrumentation",
        "sample_requirements",
        "status",
    ),
    "learning_record": (
        "learning_id",
        "experiment_id",
        "outcome",
        "decision",
        "lessons_learned",
        "evidence_provenance",
        "recorded_at",
    ),
}


def validate_phase6_contract(contract_type: str, payload: Any) -> ValidationResult:
    """Validate a Phase 6 Organic Growth record deterministically (stdlib only)."""
    if contract_type not in PHASE6_CONTRACT_TYPES:
        return ValidationResult(
            contract_name=contract_type,
            validator="phase6_stdlib_contract",
            status="failed",
            errors=[f"Unknown Phase 6 contract type: {contract_type!r}."],
            message="Unknown Phase 6 contract type.",
        )
    if not isinstance(payload, dict):
        return ValidationResult(
            contract_name=contract_type,
            validator="phase6_stdlib_contract",
            status="failed",
            errors=["Payload must be a JSON object."],
            message="Payload must be a JSON object.",
        )

    errors: list[str] = []
    for key in _REQUIRED_KEYS[contract_type]:
        if key not in payload:
            errors.append(f"Missing required field: '{key}'.")

    # Safety invariants: never permit auto-publish or auto-send in Phase 6
    if contract_type in {"distribution_plan", "repurposed_asset"}:
        if payload.get("auto_publish_permitted") is not False:
            errors.append("Safety invariant: 'auto_publish_permitted' MUST be False in Phase 6.")
    if contract_type == "link_opportunity":
        if payload.get("status") == "auto_sent":
            errors.append("Safety invariant: automatic outreach sending is prohibited.")

    return ValidationResult(
        contract_name=contract_type,
        validator="phase6_stdlib_contract",
        status="passed" if not errors else "failed",
        errors=errors,
        message="Phase 6 contract validation passed." if not errors else f"Failed with {len(errors)} error(s).",
    )
