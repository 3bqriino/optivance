"""Unit tests for stdlib foundation contract, serialization, and error utilities."""

from __future__ import annotations

import io
import sys
import unittest
from unittest import mock

from scripts.core.contracts import (
    check_schema_version,
    validate_contract,
    validate_json_schema,
    validate_runtime_contract,
)
from scripts.core.errors import (
    ContractValidationError,
    SchemaUnavailableError,
    SchemaVersionError,
    SerializationError,
    emit_error,
)
from scripts.core.serialization import dumps_deterministic, emit_json, loads_strict
from tests.schemas.test_schemas import (
    valid_action_plan,
    valid_finding,
    valid_performance_snapshot,
    valid_url_inventory,
    valid_website_profile,
)


class TestSerializationAndErrors(unittest.TestCase):
    def test_deterministic_key_sorting_and_roundtrip(self) -> None:
        a = {"b": 1, "a": {"z": 2, "m": 3}}
        b = {"a": {"m": 3, "z": 2}, "b": 1}
        self.assertEqual(dumps_deterministic(a), dumps_deterministic(b))
        self.assertEqual(dumps_deterministic(a), '{"a":{"m":3,"z":2},"b":1}')
        self.assertEqual(loads_strict(dumps_deterministic(a)), a)

    def test_rejects_nan_and_infinity(self) -> None:
        with self.assertRaises(SerializationError):
            dumps_deterministic({"value": float("nan")})
        with self.assertRaises(SerializationError):
            dumps_deterministic({"value": float("inf")})
        with self.assertRaises(SerializationError):
            loads_strict('{"value": NaN}')
        with self.assertRaises(SerializationError):
            loads_strict('{"value": Infinity}')

    def test_invalid_json_and_non_utf8_bytes_raise_serialization_error(self) -> None:
        with self.assertRaises(SerializationError):
            loads_strict("{not valid json")
        with self.assertRaises(SerializationError):
            loads_strict(b"\xff\xfe\x00")

    def test_stdout_and_stderr_deterministic_envelopes(self) -> None:
        out = io.StringIO()
        emit_json({"b": 2, "a": 1}, stream=out, indent=None)
        self.assertEqual(out.getvalue(), '{"a":1,"b":2}\n')

        err_stream = io.StringIO()
        err = SchemaVersionError("Bad version", details={"actual": "2.0.0"})
        emit_error(err, stream=err_stream)
        parsed = loads_strict(err_stream.getvalue())
        self.assertEqual(parsed["error"]["code"], "SCHEMA_VERSION_ERROR")
        self.assertEqual(parsed["error"]["details"]["actual"], "2.0.0")


class TestSchemaVersionAndOptionalValidator(unittest.TestCase):
    def test_schema_version_checking(self) -> None:
        self.assertEqual(check_schema_version({"schema_version": "1.0.0"}), (1, 0, 0))
        with self.assertRaises(SchemaVersionError):
            check_schema_version({})
        with self.assertRaises(SchemaVersionError):
            check_schema_version({"schema_version": "v1.0"})
        with self.assertRaises(SchemaVersionError):
            check_schema_version({"schema_version": "2.0.0"})

    def test_optional_jsonschema_unavailable_reports_explicit_status(self) -> None:
        payload = valid_website_profile()
        with mock.patch.dict(sys.modules, {"jsonschema": None}):
            res = validate_json_schema("website_profile", payload, strict_missing_validator=False)
            self.assertEqual(res.status, "unavailable")
            self.assertFalse(res.ok)
            self.assertIn("not installed", res.message.lower())

            with self.assertRaises(SchemaUnavailableError):
                validate_json_schema("website_profile", payload, strict_missing_validator=True)

            combined = validate_contract("website_profile", payload, require_jsonschema=False)
            self.assertEqual(combined["runtime_invariants"].status, "passed")
            self.assertEqual(combined["json_schema"].status, "unavailable")


class TestRuntimeSemanticInvariants(unittest.TestCase):
    def test_crawlability_vs_indexability_separation_adr004(self) -> None:
        # Robots-blocked URL with unknown indexability is valid
        inv_ok = valid_url_inventory()
        inv_ok["crawlability"] = "blocked_by_robots"
        inv_ok["indexability"] = "unknown"
        inv_ok["http_status"] = None
        self.assertTrue(validate_runtime_contract("url_inventory", inv_ok).ok)

        # Robots-blocked URL claiming noindex without GSC verdict MUST fail
        inv_bad = valid_url_inventory()
        inv_bad["crawlability"] = "blocked_by_robots"
        inv_bad["indexability"] = "noindex"
        res = validate_runtime_contract("url_inventory", inv_bad)
        self.assertEqual(res.status, "failed")
        self.assertTrue(any("ADR-004" in e for e in res.errors))

        # Robots-blocked URL with explicit GSC verdict IS permitted to report indexability
        inv_gsc = valid_url_inventory()
        inv_gsc["crawlability"] = "blocked_by_robots"
        inv_gsc["indexability"] = "indexable"
        inv_gsc["gsc_index_verdict"] = "PASS (Indexed, though blocked by robots.txt)"
        self.assertTrue(validate_runtime_contract("url_inventory", inv_gsc).ok)

    def test_confidence_model_epistemic_ceilings_adr005(self) -> None:
        # model_inference cannot be Confirmed or High
        for forbidden_conf in ("Confirmed", "High"):
            f = valid_finding()
            f["evidence_source"] = "model_inference"
            f["confidence"] = forbidden_conf
            res = validate_runtime_contract("finding", f)
            self.assertEqual(res.status, "failed")
            self.assertTrue(any("ADR-005" in e for e in res.errors))

        # model_inference at Hypothesis is valid
        f_ok = valid_finding()
        f_ok["evidence_source"] = "model_inference"
        f_ok["confidence"] = "Hypothesis"
        self.assertTrue(validate_runtime_contract("finding", f_ok).ok)

        # commercial_provider cannot be Confirmed
        f_comm = valid_finding()
        f_comm["evidence_source"] = "commercial_provider"
        f_comm["confidence"] = "Confirmed"
        self.assertEqual(validate_runtime_contract("finding", f_comm).status, "failed")

    def test_suppressed_finding_requires_suppression_reason(self) -> None:
        f = valid_finding()
        f["status"] = "suppressed"
        f["suppression_reason"] = None
        with self.assertRaises(ContractValidationError):
            validate_runtime_contract("finding", f, raise_on_error=True)

        f["suppression_reason"] = "Superseded by verified canonical redirect finding OPT-TECH-0002."
        self.assertTrue(validate_runtime_contract("finding", f).ok)

    def test_high_risk_action_plan_requires_approval(self) -> None:
        plan = valid_action_plan()
        plan["risk"] = "High"
        plan["approval_required"] = False
        res = validate_runtime_contract("action_plan", plan)
        self.assertEqual(res.status, "failed")

        plan["approval_required"] = True
        self.assertTrue(validate_runtime_contract("action_plan", plan).ok)

    def test_performance_snapshot_date_order_invariant(self) -> None:
        snap = valid_performance_snapshot()
        snap["date_range"]["start_date"] = "2026-12-01"
        snap["date_range"]["end_date"] = "2026-11-01"
        res = validate_runtime_contract("performance_snapshot", snap)
        self.assertEqual(res.status, "failed")


if __name__ == "__main__":
    unittest.main()
