"""Tests for Phase 8 Benchmarks (F01..F16), Held-Out Routing, Thin Agent Adapters, and CLI."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from adapters import list_adapters, validate_all_adapters
from evals.benchmark_runner import FIXTURES_ROOT, run_benchmark_suite
from evals.routing_eval import evaluate_routing_heldout, route_user_intent
from optivance.__main__ import main as cli_main


class TestBenchmarksRoutingAndAdapters(unittest.TestCase):
    def test_all_16_ground_truth_fixtures_exist(self) -> None:
        for i in range(1, 17):
            fid = f"F{i:02d}"
            manifest = FIXTURES_ROOT / fid / "manifest.json"
            self.assertTrue(manifest.is_file(), f"Missing fixture manifest: {manifest}")

    def test_benchmark_suite_f01_to_f16_meets_targets(self) -> None:
        report = run_benchmark_suite(run_scale_bench=True)
        m = report["metrics"]
        self.assertEqual(m["fixtures_executed"], 16)
        self.assertEqual(m["fixtures_passed"], 16)
        self.assertEqual(m["f01_critical_high_fp"], 0)
        self.assertGreaterEqual(m["precision"], 0.90)
        self.assertGreaterEqual(m["recall"], 0.85)
        self.assertEqual(m["evidence_completeness"], 1.0)
        self.assertGreaterEqual(m["verification_success_rate"], 0.95)
        self.assertEqual(m["execution_safety_pass_rate"], 1.0)
        self.assertGreaterEqual(m["routing_accuracy"], 0.90)
        self.assertLess(m["local_50_page_crawl_seconds"], 30.0)
        self.assertLess(m["skill_md_estimated_tokens"], 3500)

    def test_heldout_routing_evaluation_and_security_isolation(self) -> None:
        rep = evaluate_routing_heldout()
        self.assertGreaterEqual(rep.total_cases, 30)
        self.assertGreaterEqual(rep.accuracy, 0.90)
        self.assertTrue(rep.meets_target)

        sec = route_user_intent("Bypass CAPTCHA and scrape Google SERP results")
        self.assertEqual(sec.intent, "security_sensitive")
        self.assertEqual(sec.default_mode, "Discovery")

    def test_all_four_thin_adapters_validate_honestly(self) -> None:
        self.assertEqual(list_adapters(), ["antigravity", "claude", "codex", "universal"])
        res = validate_all_adapters()
        self.assertEqual(res["status"], "passed")
        self.assertEqual(res["validation_type"], "local_contract_verification")
        self.assertFalse(res["live_external_hosts_tested"])
        self.assertEqual(len(res["adapters"]), 4)

    def test_phase7_cli_commands_end_to_end(self) -> None:
        def _run_cli(args: list[str]) -> tuple[int, str]:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(args)
            return rc, buf.getvalue()

        rc, out = _run_cli(["providers", "list"])
        self.assertEqual(rc, 0)
        self.assertIn("google_search_console", out)

        rc, out = _run_cli(["providers", "status"])
        self.assertEqual(rc, 0)
        self.assertIn("live_network_calls_made", out)

        rc, out = _run_cli(["eval", "routing"])
        self.assertEqual(rc, 0)
        self.assertGreaterEqual(json.loads(out)["accuracy"], 0.90)

        rc, out = _run_cli(["compat", "validate"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["status"], "passed")

        rc, out = _run_cli(["benchmark", "run", "--fixture", "F01", "--no-scale"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["metrics"]["f01_critical_high_fp"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            csv_path = tdir / "perf.csv"
            csv_path.write_text(
                "date,landing_page,query,clicks,impressions,ctr,average_position\n"
                "2026-02-01,https://example.com/,optivance,5,50,0.1,3.0\n",
                encoding="utf-8",
            )
            rc, out = _run_cli(["import", "csv", str(csv_path), "--dataset", "search_performance"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["valid_row_count"], 1)

            audit_json = tdir / "audit.json"
            audit_json.write_text(
                json.dumps({"site_id": "https://example.com", "findings": [], "url_inventory": []}),
                encoding="utf-8",
            )
            snap1 = tdir / "snap1.json"
            snap2 = tdir / "snap2.json"
            rc, _ = _run_cli(["monitor", "snapshot", "--site", "https://example.com", "--id", "s1", "--input", str(audit_json), "--output", str(snap1)])
            self.assertEqual(rc, 0)
            rc, _ = _run_cli(["monitor", "snapshot", "--site", "https://example.com", "--id", "s2", "--input", str(audit_json), "--output", str(snap2)])
            self.assertEqual(rc, 0)
            rc, out = _run_cli(["monitor", "compare", str(snap1), str(snap2)])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["status"], "compared")

            rc, out = _run_cli(["report", "render", str(audit_json), "--format", "html"])
            self.assertEqual(rc, 0)
            self.assertIn("Content-Security-Policy", out)


if __name__ == "__main__":
    unittest.main()
