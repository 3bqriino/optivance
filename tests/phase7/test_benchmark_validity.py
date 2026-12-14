"""Regression tests for Phase 7+8 benchmark metric validity (P7-REVIEW-01 & P7-REVIEW-02)."""

from __future__ import annotations

import unittest
from typing import Any

from evals.benchmark_runner import (
    FixtureRunResult,
    aggregate_fixture_metrics,
    match_findings_one_to_one,
    verify_findings_with_audit_gate,
)


def _valid_seo_finding(finding_id: str = "OPT-TEST-0001") -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "finding_id": finding_id,
        "category": "on_page",
        "affected_url": "https://example.com/",
        "affected_url_count": 1,
        "finding_title": "Missing or empty HTML <title> element",
        "description": "The page has no non-empty <title> element.",
        "evidence": {
            "summary": "Observed empty <title> in HTML response.",
            "measured_values": {"title": ""},
            "limitations": [],
        },
        "evidence_source": "direct_http",
        "rule_provenance": "official_requirement",
        "source_reference_url": "https://developers.google.com/search/docs/appearance/title-link",
        "observed_at": "2026-03-01T00:00:00Z",
        "severity": "High",
        "confidence": "Confirmed",
        "impact": "High",
        "effort": "Low",
        "risk": "Low",
        "recommendation": "Add a unique, descriptive <title> element.",
        "verification_method": "Re-fetch page and confirm non-empty <title>.",
        "status": "open",
        "suppression_reason": None,
    }


class TestBenchmarkPrecisionValidity(unittest.TestCase):
    def test_unmatched_emitted_finding_increments_fp(self) -> None:
        emitted = [
            {"category": "on_page", "severity": "High", "affected_url": "/", "finding_title": "Missing <title>"},
            {"category": "on_page", "severity": "Low", "affected_url": "/", "finding_title": "Unexpected extra signal"},
        ]
        expected = [{"category": "on_page", "title_contains": "<title>", "severity_in": ["High"]}]
        res = match_findings_one_to_one(emitted, expected)
        self.assertEqual(res.true_positives, 1)
        self.assertEqual(res.false_positives, 1)
        self.assertEqual(res.false_negatives, 0)
        self.assertEqual(len(res.unmatched_emitted), 1)

    def test_unmatched_expectation_increments_fn(self) -> None:
        emitted = [
            {"category": "on_page", "severity": "High", "affected_url": "/", "finding_title": "Missing <title>"},
        ]
        expected = [
            {"category": "on_page", "title_contains": "<title>", "severity_in": ["High"]},
            {"category": "on_page", "title_contains": "<h1>", "severity_in": ["Low", "Medium"]},
        ]
        res = match_findings_one_to_one(emitted, expected)
        self.assertEqual(res.true_positives, 1)
        self.assertEqual(res.false_positives, 0)
        self.assertEqual(res.false_negatives, 1)

    def test_single_emitted_finding_cannot_satisfy_two_expectations(self) -> None:
        emitted = [
            {"category": "on_page", "severity": "Medium", "affected_url": "/", "finding_title": "Duplicate <title>"},
        ]
        expected = [
            {"category": "on_page", "title_contains": "duplicate", "severity_in": ["Medium"]},
            {"category": "on_page", "title_contains": "<title>", "severity_in": ["Medium"]},
        ]
        res = match_findings_one_to_one(emitted, expected)
        self.assertEqual(res.true_positives, 1)
        self.assertEqual(res.false_negatives, 1)
        self.assertEqual(res.false_positives, 0)

    def test_duplicate_emitted_finding_counts_as_fp(self) -> None:
        emitted = [
            {"category": "on_page", "severity": "High", "affected_url": "/", "finding_title": "Missing <title>"},
            {"category": "on_page", "severity": "High", "affected_url": "/", "finding_title": "Missing <title>"},
        ]
        expected = [{"category": "on_page", "title_contains": "<title>", "severity_in": ["High"]}]
        res = match_findings_one_to_one(emitted, expected)
        self.assertEqual(res.true_positives, 1)
        self.assertEqual(res.false_positives, 1)
        self.assertEqual(res.false_negatives, 0)

    def test_allowed_auxiliary_findings_explicit_and_bounded_1_to_1(self) -> None:
        emitted = [
            {"category": "on_page", "severity": "Medium", "affected_url": "/", "finding_title": "Images missing alt"},
            {"category": "on_page", "severity": "Low", "affected_url": "/", "finding_title": "Images missing width/height"},
            {"category": "on_page", "severity": "Low", "affected_url": "/", "finding_title": "Images missing width/height"},
        ]
        expected = [{"category": "on_page", "title_contains": "alt", "severity_in": ["Medium"]}]
        allowed = [{"category": "on_page", "title_contains": "width/height", "severity_in": ["Low"]}]
        res = match_findings_one_to_one(emitted, expected, allowed)
        self.assertEqual(res.true_positives, 1)
        self.assertEqual(res.allowed_auxiliary_matched, 1)
        # Second duplicate auxiliary finding is NOT silently absorbed — counts as FP
        self.assertEqual(res.false_positives, 1)

    def test_incomplete_ground_truth_prevents_precision_claim(self) -> None:
        incomplete_fixture = FixtureRunResult(
            fixture_id="F99",
            scenario="Incomplete GT",
            mode="http_audit",
            ground_truth_complete=False,
            runtime_seconds=0.1,
            emitted_findings_count=2,
            rejected_findings_count=0,
            expected_count=2,
            allowed_count=0,
            true_positives=2,
            false_positives=0,
            false_negatives=0,
            allowed_auxiliary_matched=0,
            critical_high_count=1,
            evidence_complete_count=2,
            verification_status="verified",
            verification_attempted=2,
            verification_passed=2,
            verification_failed=0,
            passed_expectations=True,
        )
        agg = aggregate_fixture_metrics([incomplete_fixture])
        self.assertFalse(agg["ground_truth_complete"])
        self.assertFalse(agg["precision_measurable"])
        self.assertIsNone(agg["precision"])

    def test_f01_critical_high_control_remains_independent(self) -> None:
        f01 = FixtureRunResult(
            fixture_id="F01",
            scenario="Clean baseline",
            mode="http_audit",
            ground_truth_complete=True,
            runtime_seconds=0.1,
            emitted_findings_count=0,
            rejected_findings_count=0,
            expected_count=0,
            allowed_count=0,
            true_positives=0,
            false_positives=0,
            false_negatives=0,
            allowed_auxiliary_matched=0,
            critical_high_count=0,
            evidence_complete_count=0,
            verification_status="not_applicable",
            verification_attempted=0,
            verification_passed=0,
            verification_failed=0,
            passed_expectations=True,
        )
        f02 = FixtureRunResult(
            fixture_id="F02",
            scenario="Extra FP outside F01",
            mode="http_audit",
            ground_truth_complete=True,
            runtime_seconds=0.1,
            emitted_findings_count=2,
            rejected_findings_count=0,
            expected_count=1,
            allowed_count=0,
            true_positives=1,
            false_positives=1,
            false_negatives=0,
            allowed_auxiliary_matched=0,
            critical_high_count=0,
            evidence_complete_count=2,
            verification_status="verified",
            verification_attempted=2,
            verification_passed=2,
            verification_failed=0,
            passed_expectations=False,
        )
        agg = aggregate_fixture_metrics([f01, f02])
        self.assertEqual(agg["f01_critical_high_fp"], 0)
        self.assertEqual(agg["false_positives"], 1)
        self.assertEqual(agg["precision"], 0.5)

    def test_reproduces_original_p7_review_01_defect_36_emitted_22_expected(self) -> None:
        """Reproduces 36 emitted findings vs 22 expected (14 unmatched) and proves precision=0.6111."""
        expected = [
            {"category": "on_page", "title_contains": f"issue-{i}", "severity_in": ["Medium"]}
            for i in range(22)
        ]
        emitted = [
            {"category": "on_page", "severity": "Medium", "affected_url": f"/{i}", "finding_title": f"issue-{i}"}
            for i in range(22)
        ] + [
            {"category": "on_page", "severity": "Low", "affected_url": f"/extra-{j}", "finding_title": f"extra-{j}"}
            for j in range(14)
        ]
        res = match_findings_one_to_one(emitted, expected)
        self.assertEqual(res.true_positives, 22)
        self.assertEqual(res.false_positives, 14)
        self.assertEqual(res.false_negatives, 0)
        self.assertAlmostEqual(res.true_positives / (res.true_positives + res.false_positives), 22 / 36, places=4)


class TestBenchmarkVerificationValidity(unittest.TestCase):
    def test_zero_attempted_verification_is_not_applicable_never_100_percent(self) -> None:
        ver = verify_findings_with_audit_gate([])
        self.assertEqual(ver.status, "not_applicable")
        self.assertEqual(ver.attempted, 0)
        self.assertIsNone(ver.success_rate)

        na_fixture = FixtureRunResult(
            fixture_id="F15",
            scenario="Drift only",
            mode="cwv_drift",
            ground_truth_complete=True,
            runtime_seconds=0.01,
            emitted_findings_count=2,
            rejected_findings_count=0,
            expected_count=2,
            allowed_count=0,
            true_positives=2,
            false_positives=0,
            false_negatives=0,
            allowed_auxiliary_matched=0,
            critical_high_count=2,
            evidence_complete_count=2,
            verification_status="not_applicable",
            verification_attempted=0,
            verification_passed=0,
            verification_failed=0,
            passed_expectations=True,
        )
        agg = aggregate_fixture_metrics([na_fixture])
        self.assertEqual(agg["verification_status"], "not_applicable")
        self.assertIsNone(agg["verification_success_rate"])

    def test_verification_uses_real_audit_gate_and_counts_failures_in_denominator(self) -> None:
        valid = _valid_seo_finding("OPT-TEST-0001")
        invalid_epistemic = _valid_seo_finding("OPT-TEST-0002")
        invalid_epistemic["evidence_source"] = "model_inference"
        invalid_epistemic["confidence"] = "Confirmed"  # Must be rejected by AuditGate

        ver = verify_findings_with_audit_gate([valid, invalid_epistemic])
        self.assertEqual(ver.status, "verified")
        self.assertEqual(ver.attempted, 2)
        self.assertEqual(ver.passed, 1)
        self.assertEqual(ver.failed, 1)
        self.assertEqual(ver.success_rate, 0.5)
        self.assertEqual(len(ver.failure_reasons), 1)


if __name__ == "__main__":
    unittest.main()
