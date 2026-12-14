"""Tests for Phase 7 Monitoring Snapshots, Drift Comparison, and Safe Multi-Format Report Rendering."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.core.errors import SecurityError
from scripts.monitoring.drift_compare import compare_snapshots
from scripts.monitoring.drift_snapshot import (
    create_monitoring_snapshot,
    load_snapshot,
    save_snapshot,
    verify_snapshot_integrity,
)
from scripts.reporting.render_report import (
    render_json_report,
    render_markdown_unified_report,
    render_standalone_html_report,
)


class TestMonitoringAndDrift(unittest.TestCase):
    def test_snapshot_integrity_and_tamper_rejection(self) -> None:
        snap = create_monitoring_snapshot(
            snapshot_id="snap-001",
            site_id="https://example.com",
            source_provider="optivance_tier1",
            source_date_range=("2026-02-01", "2026-02-28"),
            pages=[{"url": "https://example.com/", "crawlability": "crawlable", "indexability": "indexable"}],
        )
        raw = snap.to_dict()
        self.assertTrue(verify_snapshot_integrity(raw))

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "snap.json"
            save_snapshot(snap, p)
            loaded = load_snapshot(p)
            self.assertEqual(loaded["snapshot_id"], "snap-001")

            # Tamper with payload on disk
            tampered = json.loads(p.read_text(encoding="utf-8"))
            tampered["site_id"] = "https://evil.example"
            p.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaises(SecurityError):
                load_snapshot(p)

    def test_drift_detection_regressions_and_incompatible_rejection(self) -> None:
        base = create_monitoring_snapshot(
            snapshot_id="snap-base",
            site_id="https://example.com",
            source_provider="optivance_tier1",
            source_date_range=("2026-01-01", "2026-01-28"),
            pages=[
                {
                    "url": "https://example.com/pricing",
                    "crawlability": "crawlable",
                    "indexability": "indexable",
                    "canonical_url": "https://example.com/pricing",
                }
            ],
            technical_findings=[
                {"category": "on_page", "affected_url": "https://example.com/old", "finding_title": "Old issue", "severity": "Low"}
            ],
            cwv_observations=[
                {"target": "https://example.com/", "metric": "LCP", "device": "mobile", "measurement_type": "field", "value": 1900, "unit": "ms", "rating": "good"}
            ],
            search_performance={"rows": [{"clicks": 1000, "impressions": 20000}]},
        )
        curr = create_monitoring_snapshot(
            snapshot_id="snap-curr",
            site_id="https://example.com",
            source_provider="optivance_tier1",
            source_date_range=("2026-02-01", "2026-02-28"),
            pages=[
                {
                    "url": "https://example.com/pricing",
                    "crawlability": "blocked_by_robots",
                    "indexability": "noindex",
                    "canonical_url": "https://example.com/other",
                }
            ],
            technical_findings=[
                {"category": "indexability", "affected_url": "https://example.com/pricing", "finding_title": "Noindex added", "severity": "Critical"}
            ],
            cwv_observations=[
                {"target": "https://example.com/", "metric": "LCP", "device": "mobile", "measurement_type": "field", "value": 4200, "unit": "ms", "rating": "poor"}
            ],
            search_performance={"rows": [{"clicks": 600, "impressions": 19000}]},
        )

        diff = compare_snapshots(base, curr)
        self.assertEqual(diff.status, "compared")
        cats = {a.category for a in diff.alerts}
        self.assertIn("new_finding", cats)
        self.assertIn("resolved_finding", cats)
        self.assertIn("indexability_regression", cats)
        self.assertIn("robots_regression", cats)
        self.assertIn("canonical_change", cats)
        self.assertIn("cwv_regression", cats)
        self.assertIn("search_clicks_drop", cats)

        # Incompatible provider rejected
        other_prov = create_monitoring_snapshot(
            snapshot_id="snap-other",
            site_id="https://example.com",
            source_provider="bing_webmaster",
            source_date_range=("2026-02-01", "2026-02-28"),
        )
        rej = compare_snapshots(base, other_prov)
        self.assertEqual(rej.status, "incompatible_comparison_rejected")

        # Missing baseline handled cleanly
        missing = compare_snapshots(None, curr)
        self.assertEqual(missing.status, "baseline_missing")


class TestSafeReportRendering(unittest.TestCase):
    def test_html_markdown_json_escape_xss_redact_secrets_and_have_no_external_assets(self) -> None:
        payload = {
            "site_id": "https://example.com/<script>alert(1)</script>",
            "findings": [
                {
                    "severity": "High",
                    "category": "on_page",
                    "finding_title": "<img src=x onerror=alert(1)> Title issue",
                    "affected_url": "https://example.com/?token=super_secret_token_value",
                    "confidence": "Confirmed",
                    "evidence_source": "direct_http",
                    "evidence": {"summary": "Observed Authorization: Bearer my_secret_bearer_token"},
                }
            ],
            "provider_coverage": {"google_search_console": "unavailable"},
            "missing_evidence": ["Field CrUX data unavailable"],
            "known_limitations": ["Tier 1 HTML-only crawl"],
        }

        html = render_standalone_html_report(payload)
        self.assertIn("Content-Security-Policy", html)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("<img src=x onerror=alert(1)>", html)
        self.assertNotIn("my_secret_bearer_token", html)
        self.assertNotIn("super_secret_token_value", html)
        self.assertNotIn("<script src=", html)
        self.assertNotIn("https://cdn", html)

        md = render_markdown_unified_report(payload)
        self.assertNotIn("my_secret_bearer_token", md)
        self.assertIn("Tier 1 HTML-only crawl", md)

        js = render_json_report(payload)
        parsed = json.loads(js)
        self.assertNotIn("my_secret_bearer_token", js)
        self.assertIn("findings", parsed)


if __name__ == "__main__":
    unittest.main()
