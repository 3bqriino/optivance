# Optivance Execution Safety & Audit Gate

**Modules:** `scripts/core/verify_findings.py`, `scripts/core/audit_gate.py`, `scripts/core/contracts.py`  
**Status:** Implemented & Tested

---

## 1. Four-Mode Execution Safety State Machine

Preserved unchanged from Architecture Specification v1.2:

| Mode | Enum Value | Default | ActionPlan Behavior |
|---|---|---|---|
| Discovery | `ExecutionMode.DISCOVERY` | **Yes** | Read-only. ActionPlan execution is prohibited. |
| Strategy | `ExecutionMode.STRATEGY` | No | Analysis & planning. `dry_run=True` ActionPlan review permitted; live mutation prohibited. |
| Controlled Execution | `ExecutionMode.CONTROLLED_EXECUTION` | No (Opt-In) | Live mutation permitted only with valid contract, concrete rollback instructions, `backup_reference`, and (for approval-gated/high-risk actions) `approval_status == "approved"` + `approved_by` attribution. |
| Continuous Monitoring | `ExecutionMode.CONTINUOUS_MONITORING` | No | Read-only drift monitoring. ActionPlan execution is prohibited. |

Invalid or unknown execution modes fail closed (`AuditGateError`).

## 2. High-Risk Approval Enforcement

An `ActionPlanItem` requires explicit human approval (`approval_required: true`, `approval_status: "approved"`, non-empty `approved_by`) whenever:
- `risk == "High"`, OR
- Any entry in `proposed_changes` uses a high-risk operation (`delete`, `redirect`) or targets protected SEO directives (`robots.txt`, `X-Robots-Tag`, `canonical`, `noindex`, `.htaccess`, `nginx.conf`, `redirects`).

Attempting to lower `risk` to `"Low"` while targeting `/robots.txt` or performing a `delete` is caught and rejected by `AuditGate`.

## 3. Finding Verification & Epistemic Invariants (ADR-005)

`verify_finding()` and `AuditGate.evaluate_finding()` enforce:
- `model_inference` cannot claim `Confirmed` or `High` (max `Medium`).
- `commercial_provider` cannot claim `Confirmed` (max `High`).
- `Confirmed` requires a deterministic or verified first-party evidence source, non-empty `verification_method`, and concrete supporting evidence (`evidence.measured_values` or `evidence.raw_snippet`, or explicit verification confirmation).
- Missing optional providers (`missing_providers`) can never increase confidence and must be documented in `evidence.limitations` when claiming `Confirmed` or `High`.
- `status == "suppressed"` requires a non-empty `suppression_reason`.
- All audit decisions serialize through `redact_data()` so secrets cannot leak into audit logs.
