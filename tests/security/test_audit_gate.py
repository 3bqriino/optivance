"""Adversarial tests for finding verification, AuditGate, and 4-mode execution safety."""

from __future__ import annotations

import copy
import unittest

from scripts.core.audit_gate import (
    DEFAULT_EXECUTION_MODE,
    AuditGate,
    ExecutionMode,
    parse_execution_mode,
)
from scripts.core.errors import AuditGateError
from scripts.core.verify_findings import verify_finding, verify_findings_batch
from tests.schemas.test_schemas import valid_action_plan, valid_finding


class TestFindingVerificationAndAuditGate(unittest.TestCase):
    def test_valid_confirmed_finding_passes(self) -> None:
        finding = valid_finding()
        ver = verify_finding(finding)
        self.assertTrue(ver.verified, f"Expected verified finding, got violations: {ver.violations}")

        gate = AuditGate()
        decision = gate.evaluate_finding(finding)
        self.assertTrue(decision.allowed, f"Expected allowed decision, got: {decision.violations}")
        self.assertEqual(decision.execution_mode, "Discovery")

    def test_unsupported_confirmed_finding_rejected(self) -> None:
        finding = valid_finding()
        finding["confidence"] = "Confirmed"
        finding["evidence"] = {"summary": "Looks broken maybe."}  # No measured_values or raw_snippet
        ver = verify_finding(finding)
        self.assertFalse(ver.verified)
        self.assertTrue(any("lacks concrete supporting evidence" in v for v in ver.violations))

        gate = AuditGate()
        decision = gate.evaluate_finding(finding)
        self.assertFalse(decision.allowed)

    def test_model_inference_claiming_high_or_confirmed_rejected(self) -> None:
        gate = AuditGate()
        for bad_conf in ("Confirmed", "High"):
            with self.subTest(confidence=bad_conf):
                finding = valid_finding()
                finding["evidence_source"] = "model_inference"
                finding["confidence"] = bad_conf
                decision = gate.evaluate_finding(finding)
                self.assertFalse(decision.allowed)
                self.assertTrue(any("model_inference" in v for v in decision.violations))

    def test_commercial_provider_claiming_confirmed_rejected(self) -> None:
        finding = valid_finding()
        finding["evidence_source"] = "commercial_provider"
        finding["confidence"] = "Confirmed"
        decision = AuditGate().evaluate_finding(finding)
        self.assertFalse(decision.allowed)
        self.assertTrue(any("commercial_provider" in v for v in decision.violations))

    def test_missing_evidence_and_missing_provenance_rejected(self) -> None:
        finding = valid_finding()
        del finding["evidence"]
        del finding["rule_provenance"]
        decision = AuditGate().evaluate_finding(finding)
        self.assertFalse(decision.allowed)
        self.assertTrue(any("evidence" in v for v in decision.violations))
        self.assertTrue(any("rule_provenance" in v for v in decision.violations))

    def test_missing_optional_providers_cannot_be_ignored_on_confirmed(self) -> None:
        finding = valid_finding()
        finding["evidence"]["limitations"] = []
        decision = AuditGate().evaluate_finding(
            finding,
            missing_providers=["gsc_api", "playwright"],
        )
        self.assertFalse(decision.allowed)
        self.assertTrue(any("Missing optional providers" in v for v in decision.violations))

        # When limitations are documented, verification succeeds
        finding["evidence"]["limitations"] = ["GSC API and Playwright not configured; static HTTP only."]
        decision2 = AuditGate().evaluate_finding(
            finding,
            missing_providers=["gsc_api", "playwright"],
        )
        self.assertTrue(decision2.allowed)

    def test_suppressed_finding_without_reason_rejected(self) -> None:
        finding = valid_finding()
        finding["status"] = "suppressed"
        finding["suppression_reason"] = None
        decision = AuditGate().evaluate_finding(finding)
        self.assertFalse(decision.allowed)
        self.assertTrue(any("suppression_reason" in v for v in decision.violations))

    def test_batch_verification_detects_duplicates(self) -> None:
        f1 = valid_finding()
        f2 = copy.deepcopy(f1)
        summary = verify_findings_batch([f1, f2])
        self.assertFalse(summary["all_verified"])
        self.assertEqual(summary["duplicate_finding_ids"], [f1["finding_id"]])


class TestExecutionSafetyStateMachineAndActionGate(unittest.TestCase):
    def test_default_execution_mode_is_discovery_and_invalid_modes_fail_closed(self) -> None:
        self.assertEqual(DEFAULT_EXECUTION_MODE, ExecutionMode.DISCOVERY)
        with self.assertRaises(AuditGateError):
            parse_execution_mode("Autonomous")
        with self.assertRaises(AuditGateError):
            parse_execution_mode("YOLO")

        plan = valid_action_plan()
        decision = AuditGate().evaluate_action_plan(plan, execution_mode="InvalidMode")
        self.assertFalse(decision.allowed)
        self.assertTrue(any("Invalid execution mode" in v for v in decision.violations))

    def test_discovery_and_monitoring_prohibit_action_plan_execution(self) -> None:
        gate = AuditGate()
        plan = valid_action_plan()
        for ro_mode in (ExecutionMode.DISCOVERY, ExecutionMode.CONTINUOUS_MONITORING):
            with self.subTest(mode=ro_mode.value):
                decision = gate.evaluate_action_plan(plan, execution_mode=ro_mode, dry_run=False)
                self.assertFalse(decision.allowed)
                self.assertTrue(any("prohibited in read-only mode" in v for v in decision.violations))

    def test_strategy_mode_allows_dry_run_only(self) -> None:
        gate = AuditGate()
        plan = valid_action_plan()
        live = gate.evaluate_action_plan(plan, execution_mode=ExecutionMode.STRATEGY, dry_run=False)
        self.assertFalse(live.allowed)
        self.assertTrue(any("Live mutation is prohibited" in v for v in live.violations))

        dry = gate.evaluate_action_plan(plan, execution_mode=ExecutionMode.STRATEGY, dry_run=True)
        self.assertTrue(dry.allowed, f"Expected dry-run Strategy to pass, got: {dry.violations}")

    def test_high_risk_action_cannot_bypass_approval_or_backup(self) -> None:
        gate = AuditGate()
        plan = valid_action_plan()
        plan["risk"] = "High"
        plan["approval_required"] = True
        plan["approval_status"] = "pending"
        plan["backup_reference"] = "git-sha-abc1234"

        # Unapproved high-risk action blocked in Controlled Execution
        dec_pending = gate.evaluate_action_plan(
            plan,
            execution_mode=ExecutionMode.CONTROLLED_EXECUTION,
            dry_run=False,
        )
        self.assertFalse(dec_pending.allowed)
        self.assertTrue(any("approval_status='approved'" in v for v in dec_pending.violations))

        # Attempting to bypass by falsely setting risk='Low' on a robots.txt/delete action still blocked
        bypass_plan = valid_action_plan()
        bypass_plan["risk"] = "Low"
        bypass_plan["approval_required"] = False
        bypass_plan["proposed_changes"] = [
            {"target": "/robots.txt", "operation": "modify", "summary": "Allow crawling"}
        ]
        dec_bypass = gate.evaluate_action_plan(
            bypass_plan,
            execution_mode=ExecutionMode.CONTROLLED_EXECUTION,
            dry_run=False,
        )
        self.assertFalse(dec_bypass.allowed)
        self.assertTrue(any("High-risk action requires approval_required=true" in v for v in dec_bypass.violations))

        # Approved high-risk action WITHOUT backup_reference is blocked
        plan["approval_status"] = "approved"
        plan["backup_reference"] = None
        dec_no_backup = gate.evaluate_action_plan(
            plan,
            execution_mode=ExecutionMode.CONTROLLED_EXECUTION,
            dry_run=False,
            approved_by="site-owner@example.com",
        )
        self.assertFalse(dec_no_backup.allowed)
        self.assertTrue(any("backup_reference" in v for v in dec_no_backup.violations))

        # Approved high-risk action WITH operator attribution and backup_reference passes
        plan["backup_reference"] = "git-commit-9f8e7d6"
        dec_ok = gate.evaluate_action_plan(
            plan,
            execution_mode=ExecutionMode.CONTROLLED_EXECUTION,
            dry_run=False,
            approved_by="site-owner@example.com",
        )
        self.assertTrue(dec_ok.allowed, f"Expected approved action to pass, got: {dec_ok.violations}")

    def test_invalid_rollback_metadata_and_malformed_contract_rejected(self) -> None:
        gate = AuditGate()
        plan = valid_action_plan()
        plan["rollback_instructions"] = "TODO"
        dec = gate.evaluate_action_plan(plan, execution_mode=ExecutionMode.STRATEGY, dry_run=True)
        self.assertFalse(dec.allowed)
        self.assertTrue(any("rollback_instructions" in v for v in dec.violations))

        # Malformed non-dict contract fails closed (and raises when raise_on_reject=True)
        with self.assertRaises(AuditGateError):
            gate.evaluate_action_plan("not-an-object", raise_on_reject=True)


if __name__ == "__main__":
    unittest.main()
