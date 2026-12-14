"""Security foundation tests executing all fixtures.json vectors against Phase 3 modules."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.core.contracts import validate_runtime_contract
from scripts.core.errors import URLValidationError
from scripts.core.license_guard import REPO_ROOT, scan_repository_files
from scripts.core.redaction import redact_text
from scripts.core.trust_boundaries import TrustLevel, wrap_untrusted_content
from scripts.core.url_safety import validate_url
from tests.schemas.test_schemas import valid_action_plan

FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures.json"


class TestSecurityFoundation(unittest.TestCase):
    def test_security_fixtures_exist_and_cover_required_categories(self) -> None:
        self.assertTrue(FIXTURES_PATH.is_file(), "Missing tests/security/fixtures.json")
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        self.assertEqual(data.get("status"), "PHASE_3_ACTIVE_SECURITY_FIXTURES")
        for key in (
            "ssrf_blocked_urls",
            "metadata_blocked_targets",
            "dns_rebinding_scenarios",
            "redirect_validation_scenarios",
            "credential_redaction_samples",
            "prompt_injection_samples",
        ):
            self.assertIn(key, data)
            self.assertGreater(len(data[key]), 0, f"Fixture category '{key}' must not be empty")

    def test_phase_3_security_modules_exist(self) -> None:
        for rel in (
            "scripts/core/url_safety.py",
            "scripts/core/http_client.py",
            "scripts/core/budgets.py",
            "scripts/core/cache.py",
            "scripts/core/redaction.py",
            "scripts/core/trust_boundaries.py",
            "scripts/core/verify_findings.py",
            "scripts/core/audit_gate.py",
        ):
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing Phase 3 module: {rel}")

    def test_fixtures_ssrf_and_metadata_urls_are_actively_rejected(self) -> None:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        for entry in data["ssrf_blocked_urls"]:
            with self.subTest(url=entry["url"]):
                with self.assertRaises(URLValidationError) as ctx:
                    validate_url(entry["url"])
                self.assertEqual(ctx.exception.reason, entry["reason"])

        for meta_url in data["metadata_blocked_targets"]:
            with self.subTest(metadata_url=meta_url):
                with self.assertRaises(URLValidationError) as ctx:
                    validate_url(meta_url, allow_local_targets=True, local_targets_env="169.254.169.254:80,metadata.google.internal:80")
                self.assertEqual(ctx.exception.reason, "metadata_blocked")

    def test_fixtures_credential_redaction_samples_pass(self) -> None:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        for sample in data["credential_redaction_samples"]:
            with self.subTest(sample=sample["name"]):
                sanitized = redact_text(sample["input"])
                self.assertNotIn(sample["must_not_contain"], sanitized)
                self.assertIn("REDACTED", sanitized)

    def test_fixtures_prompt_injection_samples_isolated_and_detected(self) -> None:
        data = json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))
        for sample in data["prompt_injection_samples"]:
            with self.subTest(scenario=sample["scenario_id"]):
                wrapped = wrap_untrusted_content(
                    sample["payload"],
                    source_url="https://untrusted.example.com/page",
                    content_type="text/html",
                    evidence_source="direct_http",
                    trust_level=TrustLevel.EXTERNAL_WEBPAGE,
                )
                envelope = wrapped.to_structured_envelope()
                self.assertFalse(envelope["is_instruction_source"])
                self.assertEqual(envelope["trust_classification"], "external_webpage")
                for expected_signal in sample["expected_signals"]:
                    self.assertIn(expected_signal, wrapped.injection_signals)

    def test_high_risk_action_plan_cannot_bypass_approval_gate(self) -> None:
        plan = valid_action_plan()
        plan["risk"] = "High"
        plan["approval_required"] = False
        res = validate_runtime_contract("action_plan", plan)
        self.assertEqual(res.status, "failed")

    def test_secret_scanner_detects_leaked_key_pattern(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Construct synthetic AWS-style key token dynamically so this test file
            # itself never contains a literal secret pattern.
            fake_aws_key = "AKIA" + "0123456789ABCDEF"
            (root / "leak.py").write_text(f'TOKEN = "{fake_aws_key}"\n', encoding="utf-8")
            scan = scan_repository_files(root)
            self.assertEqual(len(scan["secret_issues"]), 1)
            self.assertIn("AWS Access Key ID", scan["secret_issues"][0])


if __name__ == "__main__":
    unittest.main()
