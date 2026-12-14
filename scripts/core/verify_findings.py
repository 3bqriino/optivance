"""Deterministic finding verification and epistemic confidence enforcement (ADR-005).

Enforces Optivance's honesty and evidence invariants:
- Preserves the exact confidence scale from Architecture v1.2 and
  ``schemas/finding.schema.json``:
  ``Confirmed``, ``High``, ``Medium``, ``Low``, ``Hypothesis``, ``Unknown``.
- ``model_inference`` can NEVER produce ``Confirmed`` or ``High`` confidence.
- ``commercial_provider`` estimates can NEVER be labeled ``Confirmed``.
- Missing optional providers can NEVER increase confidence and must be
  reflected in ``evidence.limitations`` when claiming high certainty.
- ``Confirmed`` requires deterministic evidence, a non-empty verification
  method, and successful verification (never converts an assumption into fact).
- ``status == "suppressed"`` requires a non-empty ``suppression_reason``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from scripts.core.contracts import validate_runtime_contract

CONFIDENCE_RANK: dict[str, int] = {
    "Unknown": 0,
    "Hypothesis": 1,
    "Low": 2,
    "Medium": 3,
    "High": 4,
    "Confirmed": 5,
}

# Maximum confidence ceiling permitted per evidence_source (ADR-005).
EVIDENCE_SOURCE_MAX_CONFIDENCE: dict[str, str] = {
    "direct_http": "Confirmed",
    "rendered_dom": "Confirmed",
    "robots_txt": "Confirmed",
    "xml_sitemap": "Confirmed",
    "gsc_api": "Confirmed",
    "url_inspection_api": "Confirmed",
    "psi_crux_api": "Confirmed",
    "bing_api": "Confirmed",
    "analytics_api": "Confirmed",
    "user_export": "Confirmed",
    "manual_observation": "High",
    "commercial_provider": "High",
    "model_inference": "Medium",
}

DETERMINISTIC_CONFIRMED_SOURCES: frozenset[str] = frozenset(
    {
        "direct_http",
        "rendered_dom",
        "robots_txt",
        "xml_sitemap",
        "gsc_api",
        "url_inspection_api",
        "psi_crux_api",
        "bing_api",
        "analytics_api",
        "user_export",
    }
)


@dataclass(frozen=True)
class FindingVerificationResult:
    """Deterministic verification outcome for a single ``SeoFinding`` payload."""

    finding_id: str
    verified: bool
    confidence: str
    max_allowed_confidence: str
    evidence_source: str
    rule_provenance: str
    violations: tuple[str, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "finding_id": self.finding_id,
            "verified": self.verified,
            "confidence": self.confidence,
            "max_allowed_confidence": self.max_allowed_confidence,
            "evidence_source": self.evidence_source,
            "rule_provenance": self.rule_provenance,
            "violations": list(self.violations),
            "warnings": list(self.warnings),
        }


def max_confidence_for_source(evidence_source: str) -> str:
    """Return the maximum permitted confidence level for ``evidence_source``."""
    return EVIDENCE_SOURCE_MAX_CONFIDENCE.get(evidence_source, "Unknown")


def verify_finding(
    finding: Any,
    *,
    verification_passed: bool | None = None,
    missing_providers: Sequence[str] = (),
) -> FindingVerificationResult:
    """Verify an ``SeoFinding`` payload against contract and epistemic invariants.

    Never mutates ``finding`` and never silently upgrades assumptions to facts.
    """
    violations: list[str] = []
    warnings: list[str] = []

    if not isinstance(finding, dict):
        return FindingVerificationResult(
            finding_id="<unknown>",
            verified=False,
            confidence="Unknown",
            max_allowed_confidence="Unknown",
            evidence_source="<missing>",
            rule_provenance="<missing>",
            violations=("Finding payload must be a JSON object.",),
            warnings=(),
        )

    finding_id = str(finding.get("finding_id", "<missing>"))
    evidence_source = str(finding.get("evidence_source", "<missing>"))
    rule_provenance = str(finding.get("rule_provenance", "<missing>"))
    confidence = str(finding.get("confidence", "Unknown"))
    max_allowed = max_confidence_for_source(evidence_source)

    # 1. Layer 1 runtime contract invariants
    runtime_res = validate_runtime_contract("finding", finding, raise_on_error=False)
    if not runtime_res.ok:
        violations.extend(runtime_res.errors)

    # 2. Epistemic ceiling check against evidence_source
    if confidence in CONFIDENCE_RANK and evidence_source in EVIDENCE_SOURCE_MAX_CONFIDENCE:
        if CONFIDENCE_RANK[confidence] > CONFIDENCE_RANK[max_allowed]:
            violations.append(
                f"Confidence {confidence!r} exceeds maximum allowed {max_allowed!r} "
                f"for evidence_source={evidence_source!r}."
            )

    # 3. Evidence completeness & verification bar for Confirmed findings
    evidence = finding.get("evidence")
    verification_method = finding.get("verification_method")
    if not isinstance(verification_method, str) or len(verification_method.strip()) < 5:
        violations.append(
            "Finding must specify a non-empty 'verification_method' (at least 5 characters)."
        )

    has_concrete_evidence = False
    limitations: list[str] = []
    if isinstance(evidence, dict):
        measured = evidence.get("measured_values")
        raw_snippet = evidence.get("raw_snippet")
        raw_limitations = evidence.get("limitations")
        if isinstance(raw_limitations, list):
            limitations = [str(item) for item in raw_limitations if isinstance(item, str) and item.strip()]
        if (isinstance(measured, dict) and len(measured) > 0) or (
            isinstance(raw_snippet, str) and bool(raw_snippet.strip())
        ):
            has_concrete_evidence = True

    if confidence == "Confirmed":
        if evidence_source not in DETERMINISTIC_CONFIRMED_SOURCES:
            violations.append(
                f"Confirmed confidence requires a deterministic or verified first-party "
                f"evidence source, not {evidence_source!r}."
            )
        if not has_concrete_evidence and verification_passed is not True:
            violations.append(
                "Confirmed finding lacks concrete supporting evidence "
                "(requires non-empty 'evidence.measured_values' or 'evidence.raw_snippet', "
                "or explicit deterministic verification confirmation)."
            )
        if verification_passed is False:
            violations.append(
                "Finding claims confidence='Confirmed' but deterministic verification failed."
            )

    if finding.get("status") == "verified" and verification_passed is False:
        violations.append("Finding status='verified' conflicts with failed verification.")

    if finding.get("status") == "verified" and not has_concrete_evidence and verification_passed is not True:
        violations.append(
            "Finding cannot be marked status='verified' without concrete supporting evidence."
        )

    # 4. Missing optional providers rule (ADR-005): missing providers NEVER increase confidence
    clean_missing = [p.strip() for p in missing_providers if isinstance(p, str) and p.strip()]
    if clean_missing:
        if not limitations:
            if confidence in {"Confirmed", "High"}:
                violations.append(
                    "Missing optional providers "
                    f"({', '.join(clean_missing)}) must be documented in 'evidence.limitations' "
                    "and cannot be ignored when claiming Confirmed or High confidence."
                )
            else:
                warnings.append(
                    f"Missing optional providers ({', '.join(clean_missing)}) should be recorded in 'evidence.limitations'."
                )

    return FindingVerificationResult(
        finding_id=finding_id,
        verified=len(violations) == 0,
        confidence=confidence,
        max_allowed_confidence=max_allowed,
        evidence_source=evidence_source,
        rule_provenance=rule_provenance,
        violations=tuple(violations),
        warnings=tuple(warnings),
    )


def verify_findings_batch(
    findings: Sequence[Any],
    *,
    missing_providers: Sequence[str] = (),
) -> dict[str, Any]:
    """Verify a sequence of findings and detect duplicate finding IDs."""
    results: list[FindingVerificationResult] = []
    seen_ids: set[str] = set()
    duplicate_ids: list[str] = []

    for item in findings:
        res = verify_finding(item, missing_providers=missing_providers)
        results.append(res)
        if res.finding_id != "<missing>" and res.finding_id != "<unknown>":
            if res.finding_id in seen_ids:
                duplicate_ids.append(res.finding_id)
            else:
                seen_ids.add(res.finding_id)

    passed = sum(1 for r in results if r.verified)
    failed = len(results) - passed
    return {
        "all_verified": failed == 0 and len(duplicate_ids) == 0,
        "total": len(results),
        "verified_count": passed,
        "failed_count": failed,
        "duplicate_finding_ids": duplicate_ids,
        "results": [r.to_dict() for r in results],
    }
