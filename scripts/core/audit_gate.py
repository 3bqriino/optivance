"""Independent audit gate and four-mode execution safety state machine (stdlib only).

Preserves the four Architecture v1.2 execution modes:
1. ``Discovery`` (default — read-only inspection only).
2. ``Strategy`` (analysis, planning, dry-run diffs; no live mutations).
3. ``Controlled Execution`` (opt-in only; explicit approval, backup, rollback).
4. ``Continuous Monitoring`` (read-only drift snapshots & alerts; no live mutations).

Fail-closed design:
- Any missing/invalid contract field, epistemic ceiling violation, unauthorized
  execution mode, missing high-risk approval, or placeholder rollback metadata
  results in rejection.
"""

from __future__ import annotations

import datetime as _dt
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any

from scripts.core.contracts import validate_json_schema, validate_runtime_contract
from scripts.core.errors import AuditGateError
from scripts.core.redaction import redact_data
from scripts.core.verify_findings import verify_finding


class ExecutionMode(str, Enum):
    """Four-mode execution safety state machine (Architecture v1.2)."""

    DISCOVERY = "Discovery"
    STRATEGY = "Strategy"
    CONTROLLED_EXECUTION = "Controlled Execution"
    CONTINUOUS_MONITORING = "Continuous Monitoring"


DEFAULT_EXECUTION_MODE = ExecutionMode.DISCOVERY

VALID_EXECUTION_MODES: frozenset[str] = frozenset(mode.value for mode in ExecutionMode)

# Operations or targets that always require explicit human approval regardless of declared risk.
HIGH_RISK_OPERATIONS: frozenset[str] = frozenset({"delete", "redirect"})
HIGH_RISK_TARGET_KEYWORDS: tuple[str, ...] = (
    "robots.txt",
    "x-robots-tag",
    "canonical",
    "noindex",
    ".htaccess",
    "nginx.conf",
    "redirects",
)
PLACEHOLDER_ROLLBACK_VALUES: frozenset[str] = frozenset(
    {"todo", "tbd", "n/a", "na", "none", "placeholder", "manual", "revert"}
)


@dataclass(frozen=True)
class AuditDecision:
    """Immutable audit gate verdict with redacted evidence summary."""

    allowed: bool
    subject_type: str  # "finding" | "action_plan"
    subject_id: str
    execution_mode: str
    dry_run: bool
    violations: tuple[str, ...]
    warnings: tuple[str, ...]
    evidence_summary: dict[str, Any]
    decided_at: str

    def to_dict(self) -> dict[str, Any]:
        return redact_data(
            {
                "allowed": self.allowed,
                "subject_type": self.subject_type,
                "subject_id": self.subject_id,
                "execution_mode": self.execution_mode,
                "dry_run": self.dry_run,
                "violations": list(self.violations),
                "warnings": list(self.warnings),
                "evidence_summary": self.evidence_summary,
                "decided_at": self.decided_at,
            }
        )


def parse_execution_mode(mode: ExecutionMode | str) -> ExecutionMode:
    """Strictly parse an execution mode, failing closed on invalid values."""
    if isinstance(mode, ExecutionMode):
        return mode
    if isinstance(mode, str):
        for candidate in ExecutionMode:
            if candidate.value == mode:
                return candidate
    raise AuditGateError(
        f"Invalid execution mode {mode!r}; expected one of: {sorted(VALID_EXECUTION_MODES)}.",
        violations=[f"Invalid execution mode: {mode!r}"],
    )


def _utc_now_iso() -> str:
    return _dt.datetime.now(tz=_dt.timezone.utc).isoformat().replace("+00:00", "Z")


def _is_valid_rollback_instructions(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    if len(stripped) < 10:
        return False
    if stripped.lower() in PLACEHOLDER_ROLLBACK_VALUES:
        return False
    return True


def _requires_high_risk_approval(action_plan: dict[str, Any]) -> tuple[bool, list[str]]:
    """Determine if an ActionPlanItem triggers mandatory human approval."""
    reasons: list[str] = []
    if action_plan.get("risk") == "High":
        reasons.append("risk='High'")

    proposed = action_plan.get("proposed_changes")
    if isinstance(proposed, list):
        for idx, change in enumerate(proposed):
            if not isinstance(change, dict):
                continue
            op = str(change.get("operation", "")).lower()
            target = str(change.get("target", "")).lower()
            if op in HIGH_RISK_OPERATIONS:
                reasons.append(f"proposed_changes[{idx}].operation='{op}'")
            if any(kw in target for kw in HIGH_RISK_TARGET_KEYWORDS):
                reasons.append(f"proposed_changes[{idx}].target touches protected directive")
    return len(reasons) > 0, reasons


class AuditGate:
    """Independent final gate validating findings and action plans before emission/execution."""

    def __init__(
        self,
        *,
        default_mode: ExecutionMode = DEFAULT_EXECUTION_MODE,
        require_jsonschema: bool = False,
    ) -> None:
        self.default_mode = default_mode
        self.require_jsonschema = require_jsonschema

    def evaluate_finding(
        self,
        finding: Any,
        *,
        execution_mode: ExecutionMode | str | None = None,
        verification_passed: bool | None = None,
        missing_providers: Sequence[str] = (),
        raise_on_reject: bool = False,
    ) -> AuditDecision:
        """Validate a ``SeoFinding`` payload before emission."""
        violations: list[str] = []
        warnings: list[str] = []

        mode_raw = self.default_mode if execution_mode is None else execution_mode
        try:
            mode = parse_execution_mode(mode_raw)
            mode_label = mode.value
        except AuditGateError as exc:
            violations.extend(exc.violations)
            mode_label = str(mode_raw)

        ver = verify_finding(
            finding,
            verification_passed=verification_passed,
            missing_providers=missing_providers,
        )
        violations.extend(ver.violations)
        warnings.extend(ver.warnings)

        # Layer 2 Draft 2020-12 check when jsonschema is installed or required
        schema_res = validate_json_schema(
            "finding",
            finding,
            strict_missing_validator=False,
        )
        if schema_res.status == "failed":
            violations.extend(schema_res.errors)
        elif schema_res.status == "unavailable" and self.require_jsonschema:
            violations.append(schema_res.message)

        decision = AuditDecision(
            allowed=len(violations) == 0,
            subject_type="finding",
            subject_id=ver.finding_id,
            execution_mode=mode_label,
            dry_run=True,
            violations=tuple(violations),
            warnings=tuple(warnings),
            evidence_summary={
                "confidence": ver.confidence,
                "max_allowed_confidence": ver.max_allowed_confidence,
                "evidence_source": ver.evidence_source,
                "rule_provenance": ver.rule_provenance,
                "schema_validator_status": schema_res.status,
            },
            decided_at=_utc_now_iso(),
        )
        if raise_on_reject and not decision.allowed:
            raise AuditGateError(
                f"Audit gate rejected finding {ver.finding_id!r} with {len(violations)} violation(s).",
                violations=violations,
                details=decision.to_dict(),
            )
        return decision

    def evaluate_action_plan(
        self,
        action_plan: Any,
        *,
        execution_mode: ExecutionMode | str | None = None,
        dry_run: bool = False,
        approved_by: str | None = None,
        raise_on_reject: bool = False,
    ) -> AuditDecision:
        """Validate an ``ActionPlanItem`` against contract, rollback, and execution-mode rules."""
        violations: list[str] = []
        warnings: list[str] = []

        mode_raw = self.default_mode if execution_mode is None else execution_mode
        mode: ExecutionMode | None = None
        try:
            mode = parse_execution_mode(mode_raw)
            mode_label = mode.value
        except AuditGateError as exc:
            violations.extend(exc.violations)
            mode_label = str(mode_raw)

        if not isinstance(action_plan, dict):
            violations.append("ActionPlan payload must be a JSON object.")
            decision = AuditDecision(
                allowed=False,
                subject_type="action_plan",
                subject_id="<unknown>",
                execution_mode=mode_label,
                dry_run=dry_run,
                violations=tuple(violations),
                warnings=(),
                evidence_summary={"contract_valid": False},
                decided_at=_utc_now_iso(),
            )
            if raise_on_reject:
                raise AuditGateError(
                    "Audit gate rejected malformed ActionPlan payload.",
                    violations=violations,
                    details=decision.to_dict(),
                )
            return decision

        action_id = str(action_plan.get("action_id", "<missing>"))

        # 1. Layer 1 runtime invariants
        runtime_res = validate_runtime_contract("action_plan", action_plan, raise_on_error=False)
        if not runtime_res.ok:
            violations.extend(runtime_res.errors)

        # 2. Layer 2 Draft 2020-12 check when installed or required
        schema_res = validate_json_schema(
            "action_plan",
            action_plan,
            strict_missing_validator=False,
        )
        if schema_res.status == "failed":
            violations.extend(schema_res.errors)
        elif schema_res.status == "unavailable" and self.require_jsonschema:
            violations.append(schema_res.message)

        # 3. Structural completeness of changes, validation, and rollback metadata
        proposed = action_plan.get("proposed_changes")
        if not isinstance(proposed, list) or len(proposed) == 0:
            violations.append("'proposed_changes' must be a non-empty list of concrete changes.")
        else:
            for idx, item in enumerate(proposed):
                if not isinstance(item, dict):
                    violations.append(f"proposed_changes[{idx}] must be an object.")
                    continue
                for req_k in ("target", "operation", "summary"):
                    val = item.get(req_k)
                    if not isinstance(val, str) or not val.strip():
                        violations.append(
                            f"proposed_changes[{idx}].{req_k} must be a non-empty string."
                        )

        val_proc = action_plan.get("validation_procedure")
        if not isinstance(val_proc, str) or len(val_proc.strip()) < 5:
            violations.append(
                "'validation_procedure' must be a non-empty string describing post-change checks."
            )

        rollback = action_plan.get("rollback_instructions")
        if not _is_valid_rollback_instructions(rollback):
            violations.append(
                "'rollback_instructions' must contain concrete, testable revert steps "
                "(at least 10 characters and not a placeholder)."
            )

        # 4. High-risk approval invariant (cannot be bypassed via alternative risk labels)
        high_risk_triggered, high_risk_reasons = _requires_high_risk_approval(action_plan)
        approval_required = action_plan.get("approval_required")
        approval_status = action_plan.get("approval_status")

        if high_risk_triggered and approval_required is not True:
            violations.append(
                "High-risk action requires approval_required=true "
                f"(triggered by: {', '.join(high_risk_reasons)})."
            )

        # 5. Four-mode execution safety state machine enforcement
        if mode is not None:
            if mode in {ExecutionMode.DISCOVERY, ExecutionMode.CONTINUOUS_MONITORING}:
                violations.append(
                    f"ActionPlan execution is prohibited in read-only mode '{mode.value}'. "
                    "Use 'Strategy' for dry-run planning or 'Controlled Execution' for approved changes."
                )
            elif mode == ExecutionMode.STRATEGY:
                if not dry_run:
                    violations.append(
                        "Live mutation is prohibited in 'Strategy' mode; set dry_run=True for "
                        "planning diffs or transition explicitly to 'Controlled Execution' mode."
                    )
            elif mode == ExecutionMode.CONTROLLED_EXECUTION:
                if not dry_run:
                    if approval_status == "rejected":
                        violations.append("ActionPlan has approval_status='rejected' and cannot execute.")
                    elif approval_required is True or high_risk_triggered:
                        if approval_status != "approved":
                            violations.append(
                                "ActionPlan requires explicit approval (approval_status='approved') "
                                "before live execution."
                            )
                        if not isinstance(approved_by, str) or not approved_by.strip():
                            violations.append(
                                "Live execution of an approval-gated ActionPlan requires explicit "
                                "'approved_by' operator attribution."
                            )
                    elif approval_status == "pending":
                        violations.append("ActionPlan has approval_status='pending' and cannot execute live.")

                    backup_ref = action_plan.get("backup_reference")
                    if not isinstance(backup_ref, str) or not backup_ref.strip():
                        violations.append(
                            "Live execution in 'Controlled Execution' mode requires a non-empty "
                            "'backup_reference' (Git commit SHA or backup path) prior to mutation."
                        )

        decision = AuditDecision(
            allowed=len(violations) == 0,
            subject_type="action_plan",
            subject_id=action_id,
            execution_mode=mode_label,
            dry_run=dry_run,
            violations=tuple(violations),
            warnings=tuple(warnings),
            evidence_summary={
                "risk": action_plan.get("risk"),
                "high_risk_triggered": high_risk_triggered,
                "approval_required": approval_required,
                "approval_status": approval_status,
                "has_backup_reference": bool(action_plan.get("backup_reference")),
                "schema_validator_status": schema_res.status,
            },
            decided_at=_utc_now_iso(),
        )
        if raise_on_reject and not decision.allowed:
            raise AuditGateError(
                f"Audit gate rejected ActionPlan {action_id!r} with {len(violations)} violation(s).",
                violations=violations,
                details=decision.to_dict(),
            )
        return decision
