"""Module 6.4 — Organic Growth Experimentation & Portable Learning Repository (stdlib only).

Implements:
- 9-state experiment lifecycle with strict transition validation.
- Complete 18-field ``GrowthExperiment`` contract.
- Transparent, decomposable prioritization (zero statistical certainty claims).
- Honest result interpretation distinguishing observed improvement/decline, no
  measurable change, insufficient data, and inconclusive outcomes.
- Portable JSON-backed ``LearningRepository`` (zero external database).
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from scripts.core.redaction import redact_data
from scripts.core.serialization import dumps_deterministic, loads_strict
from scripts.growth.sxo_cro import ExperimentHypothesis

EXPERIMENT_STATES: tuple[str, ...] = (
    "proposed",
    "evidence_required",
    "ready",
    "approved",
    "running",
    "paused",
    "completed",
    "inconclusive",
    "rejected",
)

EXPERIMENT_OUTCOMES: frozenset[str] = frozenset(
    {
        "observed_improvement",
        "observed_decline",
        "no_measurable_change",
        "insufficient_data",
        "inconclusive_experiment",
    }
)

_ALLOWED_EXPERIMENT_TRANSITIONS: dict[str, frozenset[str]] = {
    "proposed": frozenset({"evidence_required", "ready", "rejected"}),
    "evidence_required": frozenset({"ready", "rejected"}),
    "ready": frozenset({"approved", "evidence_required", "rejected"}),
    "approved": frozenset({"running", "paused", "rejected"}),
    "running": frozenset({"paused", "completed", "inconclusive"}),
    "paused": frozenset({"running", "completed", "inconclusive", "rejected"}),
    "completed": frozenset(),
    "inconclusive": frozenset(),
    "rejected": frozenset(),
}


@dataclass(frozen=True)
class GrowthExperiment:
    experiment_id: str
    objective: str
    hypothesis: str
    target_pages: tuple[str, ...]
    baseline_evidence: str
    proposed_intervention: str
    primary_kpi: str
    secondary_kpis: tuple[str, ...]
    guardrail_metrics: tuple[str, ...]
    expected_direction: str  # "increase" | "decrease"
    required_instrumentation: tuple[str, ...]
    sample_requirements: str
    start_date: str | None = None
    end_date: str | None = None
    owner: str | None = None
    status: str = "proposed"
    results: dict[str, Any] | None = None
    decision: str | None = None
    lessons_learned: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return redact_data(
            {
                "experiment_id": self.experiment_id,
                "objective": self.objective,
                "hypothesis": self.hypothesis,
                "target_pages": list(self.target_pages),
                "baseline_evidence": self.baseline_evidence,
                "proposed_intervention": self.proposed_intervention,
                "primary_kpi": self.primary_kpi,
                "secondary_kpis": list(self.secondary_kpis),
                "guardrail_metrics": list(self.guardrail_metrics),
                "expected_direction": self.expected_direction,
                "required_instrumentation": list(self.required_instrumentation),
                "sample_requirements": self.sample_requirements,
                "start_date": self.start_date,
                "end_date": self.end_date,
                "owner": self.owner,
                "status": self.status,
                "results": self.results,
                "decision": self.decision,
                "lessons_learned": self.lessons_learned,
            }
        )


def create_experiment_from_hypothesis(
    hypothesis: ExperimentHypothesis,
    *,
    experiment_id: str = "EXP-0001",
    baseline_evidence: str = "Baseline analytics not yet attached; evidence required before launch.",
    owner: str | None = None,
) -> GrowthExperiment:
    """Convert a CRO ``ExperimentHypothesis`` into a governed ``GrowthExperiment`` contract."""
    has_baseline = "not yet attached" not in baseline_evidence.lower() and bool(baseline_evidence.strip())
    return GrowthExperiment(
        experiment_id=experiment_id,
        objective=f"Evaluate {hypothesis.category} intervention on {hypothesis.target_url}",
        hypothesis=hypothesis.hypothesis,
        target_pages=(hypothesis.target_url,),
        baseline_evidence=baseline_evidence,
        proposed_intervention=f"Control: {hypothesis.control_concept} | Variant: {hypothesis.variant_concept}",
        primary_kpi=hypothesis.primary_metric,
        secondary_kpis=("Engaged sessions",),
        guardrail_metrics=(hypothesis.guardrail_metric,),
        expected_direction="increase",
        required_instrumentation=("First-party event tracking for primary KPI and guardrail metric",),
        sample_requirements=hypothesis.required_sample_note,
        owner=owner,
        status="ready" if has_baseline else "evidence_required",
    )


def transition_experiment_status(
    experiment: GrowthExperiment,
    new_status: str,
    *,
    approved_by: str | None = None,
) -> GrowthExperiment:
    """Enforce deterministic experiment lifecycle transitions and human approval before running."""
    target = new_status.strip().lower()
    if target not in EXPERIMENT_STATES:
        raise ValueError(f"Invalid experiment status {new_status!r}; expected one of {EXPERIMENT_STATES}.")
    allowed = _ALLOWED_EXPERIMENT_TRANSITIONS.get(experiment.status, frozenset())
    if target not in allowed:
        raise ValueError(
            f"Invalid experiment transition '{experiment.status}' -> '{target}' (allowed: {sorted(allowed)})."
        )
    if target == "approved" and (not approved_by or not approved_by.strip()):
        raise ValueError("Transitioning an experiment to 'approved' requires explicit 'approved_by' attribution.")
    return replace(experiment, status=target, owner=approved_by or experiment.owner)


def prioritize_experiments(
    experiments: list[GrowthExperiment],
    *,
    effort_by_id: dict[str, str] | None = None,
    business_priority_by_id: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Transparently prioritize experiments exposing every contributing factor (no certainty claims)."""
    eff_map = effort_by_id or {}
    biz_map = business_priority_by_id or {}
    scored: list[dict[str, Any]] = []

    for exp in experiments:
        has_baseline = "not yet attached" not in exp.baseline_evidence.lower() and bool(exp.baseline_evidence.strip())
        readiness_pts = 35.0 if exp.status in {"ready", "approved"} else (20.0 if has_baseline else 5.0)
        eff = eff_map.get(exp.experiment_id, "Medium")
        effort_pts = {"Low": 30.0, "Medium": 20.0, "High": 10.0}.get(eff, 15.0)
        biz = biz_map.get(exp.experiment_id, "Medium")
        biz_pts = {"High": 35.0, "Medium": 20.0, "Low": 10.0}.get(biz, 20.0)
        total = round(readiness_pts + effort_pts + biz_pts, 2)

        scored.append(
            {
                "experiment_id": exp.experiment_id,
                "status": exp.status,
                "internal_priority_index": total,
                "factors": {
                    "evidence_and_readiness": readiness_pts,
                    "inverse_effort": effort_pts,
                    "business_priority": biz_pts,
                },
                "disclaimer": "Internal prioritization index only; does NOT imply statistical certainty or guaranteed lift.",
            }
        )

    scored.sort(key=lambda item: (-item["internal_priority_index"], item["experiment_id"]))
    return scored


def interpret_experiment_results(
    *,
    control_value: float | None,
    variant_value: float | None,
    sample_size_control: int,
    sample_size_variant: int,
    min_required_sample_per_arm: int = 100,
    expected_direction: str = "increase",
    guardrail_regressed: bool = False,
    minimum_practical_delta_pct: float = 5.0,
) -> dict[str, Any]:
    """Honestly interpret experiment observations without claiming unsupported causation."""
    if (
        control_value is None
        or variant_value is None
        or sample_size_control < min_required_sample_per_arm
        or sample_size_variant < min_required_sample_per_arm
    ):
        return {
            "outcome": "insufficient_data",
            "relative_delta_pct": None,
            "recommended_decision": "Do not declare a winner; collect adequate baseline and sample evidence.",
            "causation_note": "Insufficient sample or missing observations; no causal conclusion permitted.",
        }

    if guardrail_regressed:
        return {
            "outcome": "inconclusive_experiment",
            "relative_delta_pct": None,
            "recommended_decision": "Do not ship variant; guardrail metric regressed during observation.",
            "causation_note": "Guardrail regression invalidates unilateral rollout.",
        }

    if control_value == 0:
        return {
            "outcome": "inconclusive_experiment",
            "relative_delta_pct": None,
            "recommended_decision": "Review raw counts manually; zero baseline prevents relative delta calculation.",
            "causation_note": "Observational comparison only.",
        }

    delta_pct = round(((variant_value - control_value) / abs(control_value)) * 100.0, 2)
    if abs(delta_pct) < minimum_practical_delta_pct:
        outcome = "no_measurable_change"
        decision = "No practical difference observed; retain control or revise hypothesis."
    elif (expected_direction == "increase" and delta_pct > 0) or (expected_direction == "decrease" and delta_pct < 0):
        outcome = "observed_improvement"
        decision = "Observed directional improvement meeting practical threshold; verify confounders before full rollout."
    else:
        outcome = "observed_decline"
        decision = "Observed directional decline; keep control and document lesson learned."

    return {
        "outcome": outcome,
        "relative_delta_pct": delta_pct,
        "recommended_decision": decision,
        "causation_note": (
            "Observational threshold check only; correlation does not prove causation without "
            "controlled randomization and statistical review."
        ),
    }


@dataclass(frozen=True)
class LearningRecord:
    learning_id: str
    experiment_id: str
    outcome: str
    decision: str
    lessons_learned: str
    evidence_provenance: str
    recorded_at: str
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return redact_data(
            {
                "learning_id": self.learning_id,
                "experiment_id": self.experiment_id,
                "outcome": self.outcome,
                "decision": self.decision,
                "lessons_learned": self.lessons_learned,
                "evidence_provenance": self.evidence_provenance,
                "recorded_at": self.recorded_at,
                "tags": list(self.tags),
            }
        )


class LearningRepository:
    """Portable, zero-dependency JSON file repository for experiment learnings."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load_all(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        raw = loads_strict(self.path.read_bytes())
        if not isinstance(raw, dict) or not isinstance(raw.get("learnings"), list):
            return []
        return list(raw["learnings"])

    def record(
        self,
        *,
        experiment_id: str,
        outcome: str,
        decision: str,
        lessons_learned: str,
        evidence_provenance: str,
        tags: list[str] | None = None,
    ) -> LearningRecord:
        if outcome not in EXPERIMENT_OUTCOMES:
            raise ValueError(f"Invalid experiment outcome {outcome!r}; expected one of {sorted(EXPERIMENT_OUTCOMES)}.")
        existing = self.load_all()
        now_iso = _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")
        rec = LearningRecord(
            learning_id=f"LRN-{len(existing) + 1:04d}",
            experiment_id=experiment_id,
            outcome=outcome,
            decision=decision,
            lessons_learned=lessons_learned,
            evidence_provenance=evidence_provenance,
            recorded_at=now_iso,
            tags=tuple(tags or ()),
        )
        existing.append(rec.to_dict())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            dumps_deterministic({"format_version": "1.0.0", "learnings": existing}, indent=2) + "\n",
            encoding="utf-8",
        )
        return rec

    def find_by_tag(self, tag: str) -> list[dict[str, Any]]:
        target = tag.strip().lower()
        return [
            item
            for item in self.load_all()
            if any(str(t).lower() == target for t in item.get("tags", []))
        ]
