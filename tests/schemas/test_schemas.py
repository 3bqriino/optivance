"""JSON Schema Draft 2020-12 tests for all five Optivance data contracts."""

from __future__ import annotations

import copy
import os
import unittest
from typing import Any

from scripts.core.contracts import (
    CONTRACT_SCHEMAS,
    load_schema,
    validate_json_schema,
    validate_runtime_contract,
)

REQUIRE_JSONSCHEMA = os.environ.get("OPTIVANCE_REQUIRE_JSONSCHEMA") == "1"


def _jsonschema_available() -> bool:
    try:
        import jsonschema  # noqa: F401
        return True
    except ImportError:
        return False


def valid_website_profile() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "website_url": "https://example.com/",
        "canonical_host": "example.com",
        "website_type": "saas",
        "cms_or_framework": "Next.js",
        "rendering_model": "ssr",
        "primary_language": "en-US",
        "additional_languages": ["fr", "de"],
        "target_markets": ["US", "CA"],
        "sitemap_locations": ["https://example.com/sitemap.xml"],
        "robots_txt_url": "https://example.com/robots.txt",
        "known_integrations": [
            {"provider": "gsc", "status": "connected", "access_level": "read_only"}
        ],
        "business_goals": ["increase qualified organic signups"],
        "observed_at": "2026-12-13T12:00:00Z",
        "metadata": {"custom_tag": "foundation-test", "nested": {"ok": True}},
    }


def valid_url_inventory() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "url": "https://example.com/pricing",
        "final_url": "https://example.com/pricing",
        "discovery_source": ["sitemap", "internal_link"],
        "http_status": 200,
        "redirect_chain": [],
        "canonical_url": "https://example.com/pricing",
        "robots_directives": {
            "robots_txt_allowed": True,
            "meta_robots": ["index", "follow"],
            "x_robots_tag": [],
        },
        "crawlability": "crawlable",
        "indexability": "indexable",
        "crawl_depth": 1,
        "inbound_internal_links": 14,
        "content_hash": "sha256:abcdef123456",
        "rendered_dom_checked": False,
        "gsc_index_verdict": None,
        "last_observed_at": "2026-12-13T12:05:00Z",
    }


def valid_finding() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "finding_id": "OPT-TECH-0001",
        "category": "indexability",
        "affected_url": "https://example.com/pricing",
        "affected_url_count": 1,
        "finding_title": "Canonical URL points to non-200 destination",
        "description": "The HTML rel=canonical tag references a URL returning HTTP 404.",
        "evidence": {
            "summary": "GET https://example.com/old-pricing returned HTTP 404.",
            "measured_values": {"canonical_http_status": 404},
            "raw_snippet": "<link rel=\"canonical\" href=\"https://example.com/old-pricing\">",
            "limitations": [],
        },
        "evidence_source": "direct_http",
        "rule_provenance": "official_requirement",
        "source_reference_url": "https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls",
        "observed_at": "2026-12-13T12:10:00Z",
        "severity": "High",
        "confidence": "Confirmed",
        "impact": "High",
        "effort": "Low",
        "risk": "Low",
        "recommendation": "Update the rel=canonical tag to point to the live 200 OK canonical URL.",
        "verification_method": "Re-fetch the page and confirm rel=canonical target returns HTTP 200.",
        "status": "verified",
        "suppression_reason": None,
    }


def valid_action_plan() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "action_id": "ACT-0001",
        "related_finding_ids": ["OPT-TECH-0001"],
        "objective": "Fix broken canonical tag on pricing page.",
        "proposed_changes": [
            {
                "target": "templates/pricing.html",
                "operation": "modify",
                "summary": "Point rel=canonical to https://example.com/pricing",
                "dry_run_diff": "- href=\"/old-pricing\"\n+ href=\"/pricing\"",
            }
        ],
        "dependencies": [],
        "priority_score": 82.5,
        "risk": "Low",
        "approval_required": True,
        "approval_status": "pending",
        "validation_procedure": "Fetch /pricing and verify canonical target returns 200 OK.",
        "rollback_instructions": "git revert <commit-sha>",
        "backup_reference": None,
    }


def valid_performance_snapshot() -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "source": "gsc_api",
        "property_id": "sc-domain:example.com",
        "date_range": {
            "start_date": "2026-11-01",
            "end_date": "2026-11-28",
        },
        "data_freshness": {
            "fetched_at": "2026-12-13T12:15:00Z",
            "estimated_lag_days": 3,
            "truncated": False,
            "notes": "Standard 28-day GSC window.",
        },
        "rows": [
            {
                "landing_page": "https://example.com/pricing",
                "query": "example pricing",
                "country": "USA",
                "device": "desktop",
                "clicks": 120,
                "impressions": 2400,
                "ctr": 0.05,
                "average_position": 4.2,
            }
        ],
    }


VALID_PAYLOADS = {
    "website_profile": valid_website_profile,
    "url_inventory": valid_url_inventory,
    "finding": valid_finding,
    "action_plan": valid_action_plan,
    "performance_snapshot": valid_performance_snapshot,
}


class TestSchemaFilesParse(unittest.TestCase):
    """Always-run stdlib checks verifying all 5 schema files exist and parse."""

    def test_all_five_schemas_parse_with_draft_2020_12_id(self) -> None:
        self.assertEqual(len(CONTRACT_SCHEMAS), 5)
        for name, filename in CONTRACT_SCHEMAS.items():
            schema = load_schema(name)
            self.assertEqual(
                schema.get("$schema"),
                "https://json-schema.org/draft/2020-12/schema",
                f"{filename} must declare Draft 2020-12 $schema",
            )
            self.assertTrue(
                str(schema.get("$id", "")).startswith("https://optivance.dev/schemas/"),
                f"{filename} must declare stable $id",
            )
            self.assertEqual(schema.get("additionalProperties"), False)


class TestDraft202012SchemaValidation(unittest.TestCase):
    """Full Draft 2020-12 schema validation tests (runs whenever jsonschema is installed)."""

    def setUp(self) -> None:
        if not _jsonschema_available():
            if REQUIRE_JSONSCHEMA:
                self.fail(
                    "OPTIVANCE_REQUIRE_JSONSCHEMA=1 is set, but 'jsonschema' is not installed."
                )
            self.skipTest("Optional dependency 'jsonschema' not installed in this environment.")

    def test_valid_payloads_accepted(self) -> None:
        for contract_name, factory in VALID_PAYLOADS.items():
            payload = factory()
            res = validate_json_schema(contract_name, payload, strict_missing_validator=True)
            self.assertTrue(res.ok, f"{contract_name} should pass: {res.errors}")

    def test_missing_required_field_rejected(self) -> None:
        cases = [
            ("website_profile", "website_type"),
            ("url_inventory", "crawlability"),
            ("finding", "rule_provenance"),
            ("action_plan", "rollback_instructions"),
            ("performance_snapshot", "data_freshness"),
        ]
        for contract_name, field_to_drop in cases:
            payload = VALID_PAYLOADS[contract_name]()
            del payload[field_to_drop]
            res = validate_json_schema(contract_name, payload, strict_missing_validator=True)
            self.assertEqual(res.status, "failed", f"{contract_name} missing {field_to_drop}")

    def test_invalid_enum_rejected_including_removed_blocked_indexability(self) -> None:
        # ADR-004: "blocked" was removed from UrlInventory.indexability
        inv = valid_url_inventory()
        inv["indexability"] = "blocked"
        res = validate_json_schema("url_inventory", inv, strict_missing_validator=True)
        self.assertEqual(res.status, "failed")

        finding = valid_finding()
        finding["confidence"] = "Guaranteed"
        res2 = validate_json_schema("finding", finding, strict_missing_validator=True)
        self.assertEqual(res2.status, "failed")

    def test_wrong_type_rejected(self) -> None:
        inv = valid_url_inventory()
        inv["http_status"] = "200"  # string instead of int/null
        res = validate_json_schema("url_inventory", inv, strict_missing_validator=True)
        self.assertEqual(res.status, "failed")

        plan = valid_action_plan()
        plan["approval_required"] = "yes"
        res2 = validate_json_schema("action_plan", plan, strict_missing_validator=True)
        self.assertEqual(res2.status, "failed")

    def test_unknown_top_level_and_nested_properties_rejected(self) -> None:
        # Top-level unknown key
        prof = valid_website_profile()
        prof["unexpected_key"] = True
        res = validate_json_schema("website_profile", prof, strict_missing_validator=True)
        self.assertEqual(res.status, "failed")

        # Nested unknown key (ADR-006)
        inv = valid_url_inventory()
        inv["robots_directives"]["meta_robot"] = ["noindex"]  # typo
        res2 = validate_json_schema("url_inventory", inv, strict_missing_validator=True)
        self.assertEqual(res2.status, "failed")

        # Open extension container still allowed
        prof_ok = valid_website_profile()
        prof_ok["metadata"]["arbitrary_extension"] = [1, 2, 3]
        res3 = validate_json_schema("website_profile", prof_ok, strict_missing_validator=True)
        self.assertTrue(res3.ok)

    def test_schema_version_mismatch_rejected(self) -> None:
        for contract_name, factory in VALID_PAYLOADS.items():
            payload = factory()
            payload["schema_version"] = "2.0.0"
            res = validate_json_schema(contract_name, payload, strict_missing_validator=True)
            self.assertEqual(res.status, "failed")

    def test_distinction_between_draft_2020_12_and_runtime_semantic_validation(self) -> None:
        # Case A: Caught by Draft 2020-12 (numeric range on nested row.ctr),
        # NOT checked by minimal Layer 1 stdlib runtime invariants.
        snap = valid_performance_snapshot()
        snap["rows"][0]["ctr"] = 1.5  # violates schema maximum: 1
        schema_res = validate_json_schema("performance_snapshot", snap, strict_missing_validator=True)
        runtime_res = validate_runtime_contract("performance_snapshot", snap)
        self.assertEqual(schema_res.status, "failed")
        self.assertEqual(runtime_res.status, "passed")

        # Case B: Caught by Layer 1 runtime semantic invariants (ADR-005),
        # NOT expressible in plain Draft 2020-12 schema alone.
        finding = copy.deepcopy(valid_finding())
        finding["evidence_source"] = "model_inference"
        finding["confidence"] = "Confirmed"
        schema_res_b = validate_json_schema("finding", finding, strict_missing_validator=True)
        runtime_res_b = validate_runtime_contract("finding", finding)
        self.assertEqual(schema_res_b.status, "passed")
        self.assertEqual(runtime_res_b.status, "failed")


if __name__ == "__main__":
    unittest.main()
