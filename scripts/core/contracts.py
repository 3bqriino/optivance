"""Two-layer contract validation utilities for Optivance (ADR-001).

Layer 1 (`validate_runtime_contract`):
    Always-available Python 3.11+ standard-library checks for explicitly documented
    structural and semantic invariants. This is NOT advertised as full JSON Schema
    Draft 2020-12 compliance.

Layer 2 (`validate_json_schema`):
    Optional full JSON Schema Draft 2020-12 validation using the `jsonschema` package
    (installed via `pip install "optivance[validation]"` or in CI). When unavailable,
    reports `status="unavailable"` explicitly instead of silently passing.
"""

from __future__ import annotations

import datetime as _dt
import importlib.metadata as _metadata
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scripts.core.errors import (
    ContractValidationError,
    SchemaUnavailableError,
    SchemaVersionError,
)
from scripts.core.serialization import load_json_file

SCHEMA_VERSION = "1.0.0"
_SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_FINDING_ID_RE = re.compile(r"^OPT-[A-Z0-9-]+-[0-9]{4,}$")
_ACTION_ID_RE = re.compile(r"^ACT-[0-9]{4,}$")

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMAS_DIR = REPO_ROOT / "schemas"

CONTRACT_SCHEMAS: dict[str, str] = {
    "website_profile": "website-profile.schema.json",
    "url_inventory": "url-inventory.schema.json",
    "finding": "finding.schema.json",
    "action_plan": "action-plan.schema.json",
    "performance_snapshot": "performance-snapshot.schema.json",
}

# Documented Layer 1 structural metadata (mirrors schemas/ for stdlib runtime checks).
_REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "website_profile": ("schema_version", "website_url", "website_type", "observed_at"),
    "url_inventory": (
        "schema_version",
        "url",
        "discovery_source",
        "http_status",
        "crawlability",
        "indexability",
        "last_observed_at",
    ),
    "finding": (
        "schema_version",
        "finding_id",
        "category",
        "affected_url",
        "finding_title",
        "description",
        "evidence",
        "evidence_source",
        "rule_provenance",
        "observed_at",
        "severity",
        "confidence",
        "impact",
        "effort",
        "risk",
        "recommendation",
        "verification_method",
        "status",
    ),
    "action_plan": (
        "schema_version",
        "action_id",
        "related_finding_ids",
        "objective",
        "proposed_changes",
        "risk",
        "approval_required",
        "validation_procedure",
        "rollback_instructions",
    ),
    "performance_snapshot": (
        "schema_version",
        "source",
        "date_range",
        "data_freshness",
        "rows",
    ),
}

_ALLOWED_FIELDS: dict[str, frozenset[str]] = {
    "website_profile": frozenset({
        "schema_version", "website_url", "canonical_host", "website_type",
        "cms_or_framework", "rendering_model", "primary_language",
        "additional_languages", "target_markets", "sitemap_locations",
        "robots_txt_url", "known_integrations", "business_goals",
        "observed_at", "metadata",
    }),
    "url_inventory": frozenset({
        "schema_version", "url", "final_url", "discovery_source",
        "http_status", "redirect_chain", "canonical_url", "robots_directives",
        "crawlability", "indexability", "crawl_depth", "inbound_internal_links",
        "content_hash", "rendered_dom_checked", "gsc_index_verdict",
        "last_observed_at",
    }),
    "finding": frozenset({
        "schema_version", "finding_id", "category", "affected_url",
        "affected_url_count", "finding_title", "description", "evidence",
        "evidence_source", "rule_provenance", "source_reference_url",
        "observed_at", "severity", "confidence", "impact", "effort", "risk",
        "recommendation", "verification_method", "status", "suppression_reason",
    }),
    "action_plan": frozenset({
        "schema_version", "action_id", "related_finding_ids", "objective",
        "proposed_changes", "dependencies", "priority_score", "risk",
        "approval_required", "approval_status", "validation_procedure",
        "rollback_instructions", "backup_reference",
    }),
    "performance_snapshot": frozenset({
        "schema_version", "source", "property_id", "date_range",
        "data_freshness", "rows",
    }),
}

_ENUMS: dict[str, dict[str, frozenset[str]]] = {
    "website_profile": {
        "website_type": frozenset({
            "saas", "ecommerce", "publisher", "local_business", "documentation",
            "marketplace", "agency", "portfolio", "hybrid", "unknown",
        }),
        "rendering_model": frozenset({"static", "ssr", "hybrid", "csr_spa", "unknown"}),
    },
    "url_inventory": {
        "crawlability": frozenset({
            "crawlable", "blocked_by_robots", "unreachable", "redirected", "error", "unknown",
        }),
        "indexability": frozenset({
            "indexable", "noindex", "canonicalized_elsewhere", "non_200", "unknown",
        }),
    },
    "finding": {
        "category": frozenset({
            "discovery", "crawlability", "indexability", "technical_seo", "on_page",
            "structured_data", "cwv_performance", "js_rendering", "international",
            "content_quality", "geo_aeo", "internal_linking", "backlinks",
            "growth_cro", "analytics", "security_safety",
        }),
        "evidence_source": frozenset({
            "direct_http", "rendered_dom", "robots_txt", "xml_sitemap", "gsc_api",
            "url_inspection_api", "psi_crux_api", "bing_api", "analytics_api",
            "commercial_provider", "user_export", "manual_observation", "model_inference",
        }),
        "rule_provenance": frozenset({
            "official_requirement", "industry_practice", "experimental", "configurable_default",
        }),
        "severity": frozenset({"Critical", "High", "Medium", "Low", "Informational"}),
        "confidence": frozenset({"Confirmed", "High", "Medium", "Low", "Hypothesis", "Unknown"}),
        "impact": frozenset({"High", "Medium", "Low"}),
        "effort": frozenset({"Low", "Medium", "High"}),
        "risk": frozenset({"Low", "Medium", "High"}),
        "status": frozenset({"open", "verified", "suppressed", "in_progress", "resolved", "wont_fix"}),
    },
    "action_plan": {
        "risk": frozenset({"Low", "Medium", "High"}),
        "approval_status": frozenset({"pending", "approved", "rejected", "not_required"}),
    },
    "performance_snapshot": {
        "source": frozenset({
            "gsc_api", "bing_webmaster_api", "ga4_api", "matomo_api",
            "user_export", "commercial_provider",
        }),
    },
}


@dataclass(frozen=True)
class ValidationResult:
    """Structured result for runtime or JSON Schema validation."""

    contract_name: str
    validator: str
    status: str  # "passed" | "failed" | "unavailable"
    errors: list[str] = field(default_factory=list)
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract": self.contract_name,
            "validator": self.validator,
            "status": self.status,
            "errors": list(self.errors),
            "message": self.message,
        }


def _ensure_known_contract(contract_name: str) -> None:
    if contract_name not in CONTRACT_SCHEMAS:
        raise ContractValidationError(
            f"Unknown contract '{contract_name}'. Expected one of: {sorted(CONTRACT_SCHEMAS)}",
            contract_name=contract_name,
            violations=[f"Unknown contract name: {contract_name}"],
        )


def load_schema(contract_name: str) -> dict[str, Any]:
    """Load the authoritative JSON Schema Draft 2020-12 file for a contract."""
    _ensure_known_contract(contract_name)
    schema_path = SCHEMAS_DIR / CONTRACT_SCHEMAS[contract_name]
    schema = load_json_file(schema_path)
    if not isinstance(schema, dict):
        raise ContractValidationError(
            f"Schema file '{schema_path}' must contain a JSON object.",
            contract_name=contract_name,
            violations=["Top-level schema is not a JSON object."],
        )
    return schema


def check_schema_version(
    payload: dict[str, Any],
    *,
    expected_version: str = SCHEMA_VERSION,
) -> tuple[int, int, int]:
    """Verify `schema_version` presence, SemVer syntax, and exact/major compatibility."""
    if not isinstance(payload, dict):
        raise SchemaVersionError("Contract payload must be a JSON object.")

    version = payload.get("schema_version")
    if not isinstance(version, str):
        raise SchemaVersionError(
            "Missing or non-string 'schema_version' field.",
            details={"expected": expected_version, "actual": version},
        )

    match = _SEMVER_RE.match(version)
    if not match:
        raise SchemaVersionError(
            f"Invalid SemVer format for 'schema_version': {version!r}",
            details={"expected": expected_version, "actual": version},
        )

    parsed = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    exp_parts = tuple(int(p) for p in expected_version.split("."))
    if parsed != exp_parts:
        raise SchemaVersionError(
            f"Incompatible schema_version {version!r}; expected {expected_version!r}.",
            details={"expected": expected_version, "actual": version},
        )
    return parsed


def validate_runtime_contract(
    contract_name: str,
    payload: Any,
    *,
    raise_on_error: bool = False,
) -> ValidationResult:
    """Run stdlib-only structural and semantic invariant checks (Tier 1).

    NOTE: This function enforces documented structural and cross-field semantic
    invariants only. It does NOT implement full JSON Schema Draft 2020-12
    validation (use `validate_json_schema()` with the optional `jsonschema`
    package for full Draft 2020-12 compliance).
    """
    _ensure_known_contract(contract_name)
    violations: list[str] = []

    if not isinstance(payload, dict):
        violations.append("Payload must be a JSON object.")
        result = ValidationResult(
            contract_name=contract_name,
            validator="stdlib_runtime_invariants",
            status="failed",
            errors=violations,
            message="Runtime invariant validation failed.",
        )
        if raise_on_error:
            raise ContractValidationError(
                result.message, contract_name=contract_name, violations=violations
            )
        return result

    # 1. Schema version check
    try:
        check_schema_version(payload)
    except SchemaVersionError as exc:
        violations.append(exc.message)

    # 2. Required top-level fields
    for req in _REQUIRED_FIELDS[contract_name]:
        if req not in payload:
            violations.append(f"Missing required field: '{req}'.")

    # 3. Unknown top-level properties (matches additionalProperties: false)
    unknown_keys = sorted(set(payload.keys()) - _ALLOWED_FIELDS[contract_name])
    for key in unknown_keys:
        violations.append(f"Unknown top-level property: '{key}'.")

    # 4. Top-level enum checks
    for field_name, allowed in _ENUMS[contract_name].items():
        if field_name in payload:
            val = payload[field_name]
            if not isinstance(val, str) or val not in allowed:
                violations.append(
                    f"Invalid value for '{field_name}': {val!r} (allowed: {sorted(allowed)})."
                )

    # 5. Contract-specific structural & semantic invariants (beyond basic JSON Schema)
    if contract_name == "url_inventory":
        _check_url_inventory_semantics(payload, violations)
    elif contract_name == "finding":
        _check_finding_semantics(payload, violations)
    elif contract_name == "action_plan":
        _check_action_plan_semantics(payload, violations)
    elif contract_name == "performance_snapshot":
        _check_performance_snapshot_semantics(payload, violations)

    status = "passed" if not violations else "failed"
    message = (
        "Stdlib runtime structural and semantic invariants passed (not full Draft 2020-12)."
        if status == "passed"
        else f"Runtime invariant validation failed with {len(violations)} violation(s)."
    )
    result = ValidationResult(
        contract_name=contract_name,
        validator="stdlib_runtime_invariants",
        status=status,
        errors=violations,
        message=message,
    )
    if raise_on_error and not result.ok:
        raise ContractValidationError(
            result.message, contract_name=contract_name, violations=violations
        )
    return result


def _check_url_inventory_semantics(payload: dict[str, Any], violations: list[str]) -> None:
    crawlability = payload.get("crawlability")
    indexability = payload.get("indexability")
    gsc_verdict = payload.get("gsc_index_verdict")

    # ADR-004: Crawlability vs. Indexability strict separation.
    # A robots.txt block prevents crawling, so crawl observation alone cannot prove
    # indexable or noindex status; indexability must be "unknown" unless first-party
    # GSC URL Inspection provides an out-of-band verdict.
    if crawlability == "blocked_by_robots" and not gsc_verdict:
        if indexability in {"indexable", "noindex"}:
            violations.append(
                "Semantic invariant (ADR-004): When crawlability is 'blocked_by_robots' "
                "without a 'gsc_index_verdict', indexability cannot be 'indexable' or "
                "'noindex' (must be 'unknown')."
            )

    http_status = payload.get("http_status")
    if http_status is not None:
        if isinstance(http_status, bool) or not isinstance(http_status, int) or not (100 <= http_status <= 599):
            violations.append(f"'http_status' must be an integer 100..599 or null, got {http_status!r}.")


def _check_finding_semantics(payload: dict[str, Any], violations: list[str]) -> None:
    finding_id = payload.get("finding_id")
    if isinstance(finding_id, str) and not _FINDING_ID_RE.match(finding_id):
        violations.append(f"'finding_id' does not match required pattern OPT-*-NNNN: {finding_id!r}.")

    evidence = payload.get("evidence")
    if isinstance(evidence, dict):
        summary = evidence.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            violations.append("'evidence.summary' must be a non-empty string.")
    elif "evidence" in payload:
        violations.append("'evidence' must be a JSON object.")

    # ADR-005: Orthogonal confidence & epistemic ceilings.
    source = payload.get("evidence_source")
    confidence = payload.get("confidence")
    if source == "model_inference" and confidence in {"Confirmed", "High"}:
        violations.append(
            "Semantic invariant (ADR-005): Findings with evidence_source='model_inference' "
            f"cannot have confidence={confidence!r} (max allowed: 'Medium')."
        )
    if source == "commercial_provider" and confidence == "Confirmed":
        violations.append(
            "Semantic invariant (ADR-005): Findings with evidence_source='commercial_provider' "
            "cannot have confidence='Confirmed' (third-party estimates are not directly verified)."
        )

    status = payload.get("status")
    suppression_reason = payload.get("suppression_reason")
    if status == "suppressed" and (not isinstance(suppression_reason, str) or not suppression_reason.strip()):
        violations.append(
            "Semantic invariant: Findings with status='suppressed' require a non-empty 'suppression_reason'."
        )


def _check_action_plan_semantics(payload: dict[str, Any], violations: list[str]) -> None:
    action_id = payload.get("action_id")
    if isinstance(action_id, str) and not _ACTION_ID_RE.match(action_id):
        violations.append(f"'action_id' does not match required pattern ACT-NNNN: {action_id!r}.")

    risk = payload.get("risk")
    approval_required = payload.get("approval_required")
    if "approval_required" in payload and not isinstance(approval_required, bool):
        violations.append("'approval_required' must be a boolean.")
    if risk == "High" and approval_required is not True:
        violations.append(
            "Semantic invariant (Security Policy): ActionPlan items with risk='High' "
            "MUST set approval_required=true."
        )


def _check_performance_snapshot_semantics(payload: dict[str, Any], violations: list[str]) -> None:
    date_range = payload.get("date_range")
    if isinstance(date_range, dict):
        start_raw = date_range.get("start_date")
        end_raw = date_range.get("end_date")
        if isinstance(start_raw, str) and isinstance(end_raw, str):
            try:
                start_d = _dt.date.fromisoformat(start_raw)
                end_d = _dt.date.fromisoformat(end_raw)
                if start_d > end_d:
                    violations.append(
                        f"Semantic invariant: date_range.start_date ({start_raw}) "
                        f"must not be after end_date ({end_raw})."
                    )
            except ValueError:
                violations.append(
                    "Invalid ISO 8601 date in 'date_range' (expected YYYY-MM-DD)."
                )


def validate_json_schema(
    contract_name: str,
    payload: Any,
    *,
    strict_missing_validator: bool = False,
) -> ValidationResult:
    """Validate payload against the authoritative JSON Schema Draft 2020-12 file.

    Requires the optional `jsonschema` package. When `jsonschema` is not installed:
    - If `strict_missing_validator=True`, raises `SchemaUnavailableError`.
    - Otherwise returns `ValidationResult(status="unavailable", ...)`.
    """
    _ensure_known_contract(contract_name)
    try:
        import jsonschema  # type: ignore[import-not-found]
        from jsonschema import Draft202012Validator  # type: ignore[import-not-found]
    except ImportError as exc:
        msg = (
            "Optional dependency 'jsonschema' is not installed; full JSON Schema "
            "Draft 2020-12 validation was NOT executed. Install with: "
            "pip install 'optivance[validation]'"
        )
        if strict_missing_validator:
            raise SchemaUnavailableError(
                msg, details={"contract": contract_name, "missing_package": "jsonschema"}
            ) from exc
        return ValidationResult(
            contract_name=contract_name,
            validator="jsonschema_draft_2020_12",
            status="unavailable",
            errors=[],
            message=msg,
        )

    try:
        js_version = _metadata.version("jsonschema")
    except _metadata.PackageNotFoundError:
        js_version = "unknown"

    schema = load_schema(contract_name)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(
        schema,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    errors = sorted(validator.iter_errors(payload), key=lambda e: list(e.path))
    if errors:
        formatted = [
            f"{'/'.join(str(p) for p in err.path) or '<root>'}: {err.message}"
            for err in errors
        ]
        return ValidationResult(
            contract_name=contract_name,
            validator=f"jsonschema_draft_2020_12 ({js_version})",
            status="failed",
            errors=formatted,
            message=f"JSON Schema Draft 2020-12 validation failed with {len(formatted)} error(s).",
        )

    return ValidationResult(
        contract_name=contract_name,
        validator=f"jsonschema_draft_2020_12 ({js_version})",
        status="passed",
        errors=[],
        message="Full JSON Schema Draft 2020-12 validation passed.",
    )


def validate_contract(
    contract_name: str,
    payload: Any,
    *,
    require_jsonschema: bool = False,
) -> dict[str, ValidationResult]:
    """Run both Layer 1 (stdlib runtime invariants) and Layer 2 (optional Draft 2020-12)."""
    runtime_res = validate_runtime_contract(contract_name, payload, raise_on_error=False)
    schema_res = validate_json_schema(
        contract_name, payload, strict_missing_validator=require_jsonschema
    )
    return {
        "runtime_invariants": runtime_res,
        "json_schema": schema_res,
    }
