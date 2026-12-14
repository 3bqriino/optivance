"""Tests for Phase 7 Provider Integration Foundation, Optional Adapters, Auth, and CSV Import."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from typing import Any

from integrations.auth import (
    OAUTH_READ_ONLY_SCOPES,
    check_token_expiry,
    load_env_credential,
    safe_auth_error_message,
)
from integrations.base import (
    FallbackLadder,
    ProviderConfig,
    ProviderRegistry,
    QuotaTracker,
)
from integrations.bing.webmaster import BingWebmasterAdapter, IndexNowAdapter
from integrations.google.ga4 import GA4Adapter
from integrations.google.gsc import GSCAdapter
from integrations.google.psi_crux import PSICrUXAdapter
from integrations.optional.csv_import import import_csv_dataset
from scripts.core.audit_gate import ExecutionMode
from scripts.core.errors import SecurityError


class TestProviderFoundationAndAuth(unittest.TestCase):
    def test_oauth_scopes_are_read_only_and_expiry_enforced(self) -> None:
        self.assertIn(
            "https://www.googleapis.com/auth/webmasters.readonly",
            OAUTH_READ_ONLY_SCOPES["google_search_console"],
        )
        self.assertIn(
            "https://www.googleapis.com/auth/analytics.readonly",
            OAUTH_READ_ONLY_SCOPES["google_analytics_4"],
        )
        self.assertTrue(check_token_expiry("2020-01-01T00:00:00Z"))
        self.assertFalse(check_token_expiry("2099-01-01T00:00:00Z"))
        self.assertTrue(check_token_expiry("not-a-timestamp"))  # fail closed

        secret = "tok-" + "expired123456"
        err = safe_auth_error_message(f"Authorization: Bearer {secret} failed with 401")
        self.assertNotIn(secret, err)

    def test_env_loader_returns_unconfigured_when_unset_and_redacts_state(self) -> None:
        os.environ.pop("OPTIVANCE_TEST_MISSING_TOKEN", None)
        state, token = load_env_credential("google_search_console", env_var="OPTIVANCE_TEST_MISSING_TOKEN")
        self.assertFalse(state.configured)
        self.assertIsNone(token)

        env_name = "OPTIVANCE_TEST_PRESENT_TOKEN"
        secret_val = "mock-" + "secret-xyz987"
        os.environ[env_name] = secret_val
        try:
            state2, token2 = load_env_credential("google_search_console", env_var=env_name)
            self.assertTrue(state2.configured)
            self.assertEqual(token2, secret_val)
            self.assertNotIn(secret_val, str(state2.to_safe_dict()))
        finally:
            os.environ.pop(env_name, None)

    def test_provider_registry_requires_explicit_opt_in(self) -> None:
        reg = ProviderRegistry()
        gsc_disabled = GSCAdapter(ProviderConfig(provider_id="google_search_console", enabled=False))
        reg.register(gsc_disabled)
        self.assertEqual(reg.find_by_capability("search_analytics"), [])

        gsc_enabled = GSCAdapter(ProviderConfig(provider_id="google_search_console", enabled=True))
        reg.register(gsc_enabled)
        self.assertEqual(len(reg.find_by_capability("search_analytics")), 1)

    def test_quota_tracker_tracks_limits_429_and_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "quota.json"
            qt = QuotaTracker(persistence_path=state_path)
            qt.record_request("google_search_console", daily_limit=100, remaining=99)
            qt.record_request("google_search_console", rate_limited=True, retry_after_seconds=60)
            status = qt.get_status("google_search_console")
            self.assertEqual(status["requests"], 2)
            self.assertEqual(status["rate_limit_hits"], 1)
            self.assertEqual(status["last_retry_after_seconds"], 60)
            self.assertTrue(state_path.is_file())

            qt2 = QuotaTracker(persistence_path=state_path)
            self.assertEqual(qt2.get_status("google_search_console")["requests"], 2)

    def test_fallback_ladder_degrades_honestly_to_unavailable(self) -> None:
        ladder = FallbackLadder()
        res = ladder.resolve(
            live_provider_fn=lambda: None,
            user_export_fn=lambda: None,
            fresh_cache_fn=lambda: None,
            local_analysis_fn=lambda: None,
        )
        self.assertFalse(res.available)
        self.assertEqual(res.source_tier, "unavailable")
        self.assertIsNone(res.data)

        res_local = ladder.resolve(
            live_provider_fn=lambda: None,
            local_analysis_fn=lambda: {"pages": 5},
        )
        self.assertTrue(res_local.available)
        self.assertEqual(res_local.source_tier, "local_analysis")
        self.assertEqual(res_local.data, {"pages": 5})


class TestOptionalAdaptersMocked(unittest.TestCase):
    def test_gsc_search_analytics_and_url_inspection(self) -> None:
        env_var = "OPTIVANCE_TEST_GSC_TOK"
        os.environ[env_var] = "mock-" + "gsc-token-9999"
        try:
            def fake_transport(method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None) -> tuple[int, dict[str, Any]]:
                if "searchAnalytics" in url:
                    return 200, {
                        "rows": [
                            {"keys": ["https://example.com/", "seo audit"], "clicks": 42, "impressions": 1000, "ctr": 0.042, "position": 4.2}
                        ]
                    }
                if "urlInspection" in url:
                    return 200, {
                        "inspectionResult": {
                            "indexStatusResult": {
                                "verdict": "PASS",
                                "coverageState": "Submitted and indexed",
                                "googleCanonical": "https://example.com/",
                                "lastCrawlTime": "2026-03-01T10:00:00Z",
                            }
                        }
                    }
                return 404, {}

            adapter = GSCAdapter(
                ProviderConfig(provider_id="google_search_console", enabled=True, property_id="https://example.com/"),
                token_env=env_var,
                transport=fake_transport,
            )
            sa = adapter.execute(
                "search_analytics",
                {"site_url": "https://example.com/", "start_date": "2026-02-01", "end_date": "2026-02-28"},
            )
            self.assertEqual(sa.status, "ok")
            self.assertEqual(sa.normalized_data["rows"][0]["clicks"], 42)
            self.assertEqual(sa.normalized_data["source"], "gsc_api")

            insp = adapter.execute(
                "url_inspection",
                {"site_url": "https://example.com/", "inspection_url": "https://example.com/"},
            )
            self.assertEqual(insp.status, "ok")
            self.assertEqual(insp.normalized_data["google_canonical"], "https://example.com/")
            self.assertTrue(any("guarantee" in n.lower() for n in insp.limitations))
        finally:
            os.environ.pop(env_var, None)

    def test_psi_crux_separates_field_and_lab_data(self) -> None:
        env_var = "OPTIVANCE_TEST_PSI_KEY"
        os.environ[env_var] = "mock-" + "psi-key-1234"
        try:
            def fake_transport(method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None) -> tuple[int, dict[str, Any]]:
                return 200, {
                    "loadingExperience": {
                        "metrics": {
                            "LARGEST_CONTENTFUL_PAINT_MS": {"percentile": 2800},
                            "INTERACTION_TO_NEXT_PAINT": {"percentile": 180},
                            "CUMULATIVE_LAYOUT_SHIFT_SCORE": {"percentile": 8},
                        }
                    },
                    "lighthouseResult": {
                        "audits": {
                            "largest-contentful-paint": {"numericValue": 2100},
                            "cumulative-layout-shift": {"numericValue": 0.04},
                        }
                    },
                }

            adapter = PSICrUXAdapter(
                ProviderConfig(provider_id="google_psi_crux", enabled=True),
                api_key_env=env_var,
                transport=fake_transport,
            )
            res = adapter.execute("analyze_url", {"url": "https://example.com/", "strategy": "mobile"})
            self.assertEqual(res.status, "ok")
            self.assertTrue(all(obs["measurement_type"] == "field" for obs in res.normalized_data["field_cwv"]))
            self.assertTrue(all(obs["measurement_type"] == "lab" for obs in res.normalized_data["lab_cwv"]))
            self.assertGreaterEqual(len(res.normalized_data["field_cwv"]), 2)
            self.assertGreaterEqual(len(res.normalized_data["lab_cwv"]), 2)
        finally:
            os.environ.pop(env_var, None)

    def test_ga4_requires_explicit_conversion_event_configuration(self) -> None:
        env_var = "OPTIVANCE_TEST_GA4_TOK"
        os.environ[env_var] = "mock-" + "ga4-token-9999"
        try:
            def fake_transport(method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None) -> tuple[int, dict[str, Any]]:
                return 200, {
                    "rows": [
                        {
                            "landing_page": "/pricing",
                            "sessions": 120,
                            "users": 95,
                            "event_name": "form_submit",
                            "event_count": 18,
                        }
                    ]
                }

            adapter = GA4Adapter(
                ProviderConfig(provider_id="google_analytics_4", enabled=True, property_id="12345"),
                token_env=env_var,
                transport=fake_transport,
            )
            res_unconf = adapter.execute(
                "run_report",
                {"property_id": "12345", "start_date": "2026-02-01", "end_date": "2026-02-28"},
            )
            self.assertEqual(res_unconf.status, "ok")
            self.assertFalse(res_unconf.normalized_data["rows"][0]["is_configured_conversion"])

            adapter_conf = GA4Adapter(
                ProviderConfig(
                    provider_id="google_analytics_4",
                    enabled=True,
                    property_id="12345",
                    extra={"conversion_events": ["form_submit"]},
                ),
                token_env=env_var,
                transport=fake_transport,
            )
            res_conf = adapter_conf.execute(
                "run_report",
                {"property_id": "12345", "start_date": "2026-02-01", "end_date": "2026-02-28"},
            )
            self.assertTrue(res_conf.normalized_data["rows"][0]["is_configured_conversion"])
        finally:
            os.environ.pop(env_var, None)

    def test_bing_and_indexnow_execution_mode_guard(self) -> None:
        bing_env = "OPTIVANCE_TEST_BING_KEY"
        idx_env = "OPTIVANCE_TEST_IDX_KEY"
        os.environ[bing_env] = "mock-" + "bing-key"
        os.environ[idx_env] = "mock-" + "idx-key"
        try:
            def fake_transport(method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None) -> tuple[int, dict[str, Any]]:
                return 200, {"d": [{"Query": "seo", "Clicks": 10, "Impressions": 200, "AvgClickPosition": 3.5}]}

            bing = BingWebmasterAdapter(
                ProviderConfig(provider_id="bing_webmaster", enabled=True),
                api_key_env=bing_env,
                transport=fake_transport,
            )
            res = bing.execute("search_performance", {"site_url": "https://example.com/"})
            self.assertEqual(res.status, "ok")
            self.assertEqual(len(res.normalized_data["rows"]), 1)

            idx = IndexNowAdapter(
                ProviderConfig(provider_id="indexnow", enabled=True),
                key_env=idx_env,
                transport=lambda m, u, h, b: (202, {"status": "accepted"}),
            )
            # Blocked in Discovery mode (fail-closed auth_error)
            blocked = idx.execute(
                "submit_urls",
                {
                    "host": "example.com",
                    "urls": ["https://example.com/new"],
                    "execution_mode": ExecutionMode.DISCOVERY,
                    "approved_by": "reviewer@example.com",
                },
            )
            self.assertEqual(blocked.status, "auth_error")
            self.assertEqual(blocked.error_code, "approval_required")
            # Allowed in Controlled Execution with human approval
            ok_res = idx.execute(
                "submit_urls",
                {
                    "host": "example.com",
                    "urls": ["https://example.com/new"],
                    "execution_mode": ExecutionMode.CONTROLLED_EXECUTION,
                    "approved_by": "reviewer@example.com",
                },
            )
            self.assertEqual(ok_res.status, "ok")
            self.assertTrue(any("guarantee" in n.lower() for n in ok_res.limitations))
        finally:
            os.environ.pop(bing_env, None)
            os.environ.pop(idx_env, None)


class TestCSVImportAdapter(unittest.TestCase):
    def test_csv_import_valid_and_rejects_unknown_columns_and_formula_injection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "gsc.csv"
            good.write_text(
                "date,landing_page,query,clicks,impressions,ctr,average_position\n"
                "2026-02-01,https://example.com/,seo audit,15,300,0.05,4.1\n"
                "2026-02-01,https://example.com/,seo audit,15,300,0.05,4.1\n",
                encoding="utf-8",
            )
            res = import_csv_dataset(good, dataset_type="search_performance")
            self.assertEqual(len(res.rows), 1)
            self.assertEqual(res.duplicate_count, 1)
            self.assertEqual(len(res.rejected_rows), 0)

            bad_col = Path(tmp) / "bad_col.csv"
            bad_col.write_text("landing_page,mystery_col\nhttps://example.com/,123\n", encoding="utf-8")
            bad_res = import_csv_dataset(bad_col, dataset_type="search_performance")
            self.assertEqual(bad_res.status, "rejected")
            self.assertIn("mystery_col", bad_res.unknown_columns)

            formula = Path(tmp) / "formula.csv"
            formula.write_text(
                "date,landing_page,query,clicks,impressions,ctr,average_position\n"
                "2026-02-01,https://example.com/,=CMD|' /C calc'!A0,10,100,0.1,2.0\n",
                encoding="utf-8",
            )
            fres = import_csv_dataset(formula, dataset_type="search_performance")
            self.assertEqual(len(fres.rows), 0)
            self.assertEqual(len(fres.rejected_rows), 1)


if __name__ == "__main__":
    unittest.main()
