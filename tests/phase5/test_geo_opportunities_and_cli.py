"""Deterministic tests for GEO/AEO, AI Citations, Crawler Policy, Unified Opportunities, and Phase 5 CLI."""

from __future__ import annotations

import http.server
import io
import json
import os
import socket
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

from optivance.__main__ import main as cli_main
from scripts.ai_visibility.ai_crawler_policy import analyze_ai_crawler_policy
from scripts.ai_visibility.geo_analysis import analyze_geo_readiness, import_ai_citations
from scripts.core.http_client import SafeHTTPClient
from scripts.crawler.crawl_site import CrawlConfig, crawl_site
from scripts.discovery.robots_parser import parse_robots_txt
from scripts.reporting.opportunity_model import build_unified_opportunities


class TestGEOAEOAndAICrawlerPolicy(unittest.TestCase):
    def test_ai_crawler_policy_distinguishes_search_training_retrieval_and_unknown(self) -> None:
        robots = parse_robots_txt(
            "User-agent: GPTBot\nDisallow: /\n"
            "User-agent: OAI-SearchBot\nAllow: /\n"
            "User-agent: *\nAllow: /\n"
        )
        rep = analyze_ai_crawler_policy(robots, extra_user_agents=["CustomUnknownBot"])
        by_ua = {e.user_agent: e for e in rep.entries}
        self.assertEqual(by_ua["Googlebot"].category, "search_crawler")
        self.assertTrue(by_ua["Googlebot"].root_allowed)
        self.assertEqual(by_ua["GPTBot"].category, "ai_training_crawler")
        self.assertFalse(by_ua["GPTBot"].root_allowed)
        self.assertEqual(by_ua["OAI-SearchBot"].category, "ai_search_retrieval_crawler")
        self.assertTrue(by_ua["OAI-SearchBot"].root_allowed)
        self.assertEqual(by_ua["ChatGPT-User"].category, "ai_user_triggered_crawler")
        self.assertEqual(by_ua["CustomUnknownBot"].category, "unknown_bot")

    def test_ai_citation_import_rejects_model_predictions_and_accepts_external_observations(self) -> None:
        payload = {
            "citations": [
                {
                    "ai_platform": "ChatGPT Search",
                    "query": "technical seo audit",
                    "locale": "en-US",
                    "observed_at": "2026-12-13T10:00:00Z",
                    "target_domain": "example.com",
                    "citation_url": "https://example.com/guide",
                    "source_type": "manual_observation",
                    "evidence_reference": "screenshot-001",
                },
                {
                    "ai_platform": "Perplexity",
                    "query": "technical seo audit",
                    "locale": "en-US",
                    "observed_at": "2026-12-13T10:00:00Z",
                    "target_domain": "example.com",
                    "citation_url": "https://example.com/guide",
                    "source_type": "model_prediction",  # MUST be rejected
                    "evidence_reference": "guess",
                },
            ]
        }
        res = import_ai_citations(payload)
        self.assertEqual(res["visibility_status"], "observed")
        self.assertEqual(res["observed_count"], 1)
        self.assertEqual(len(res["rejected"]), 1)

    def test_geo_readiness_entity_consistency_and_unified_opportunities(self) -> None:
        class _GEOHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/robots.txt":
                    body = b"User-agent: *\nAllow: /\n"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                html = b"""<!doctype html>
<html lang="en">
<head>
  <title>What Is Technical SEO? (2026 Guide)</title>
  <meta name="description" content="Technical SEO refers to optimizing crawlability and indexability.">
  <meta property="og:site_name" content="Optivance Labs">
  <script type="application/ld+json">
  {"@context":"https://schema.org","@type":"Organization","name":"Optivance Labs"}
  </script>
</head>
<body>
  <h1>What Is Technical SEO?</h1>
  <h2>Definition</h2>
  <p>Technical SEO refers to optimizing website infrastructure as of 2026-12-13.</p>
  <a href="https://www.rfc-editor.org/rfc/rfc9309">RFC 9309</a>
</body>
</html>"""
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)

        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _GEOHandler)
        httpd.daemon_threads = True
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            resolver = lambda h, p, f=0, s=0: [  # noqa: E731
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
            ]

            def factory(ip: str, p: int, fam: int, timeout: float) -> socket.socket:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(timeout)
                sock.connect(("127.0.0.1", port))
                return sock

            client = SafeHTTPClient(resolver=resolver, socket_factory=factory)
            crawl = crawl_site("http://geo.example.com/", http_client=client, config=CrawlConfig(max_pages=5))
            geo = analyze_geo_readiness(crawl, expected_organization_name="Optivance Labs")
            self.assertEqual(geo.ai_citation_visibility_status, "not_observed")
            self.assertTrue(geo.entity_consistency.consistent)
            self.assertGreaterEqual(geo.heuristic_readiness_score, 80.0)
            self.assertAlmostEqual(
                sum(geo.score_components.values()), geo.heuristic_readiness_score, places=2
            )

            # Entity inconsistency flagged when expected organization name does not match JSON-LD
            geo_mismatch = analyze_geo_readiness(crawl, expected_organization_name="Different Corp")
            self.assertFalse(geo_mismatch.entity_consistency.consistent)
            self.assertTrue(geo_mismatch.entity_consistency.inconsistencies)

            # Live local-fixture CLI commands (content audit, geo analyze, competitors analyze, opportunities report)
            with mock.patch.dict(
                os.environ, {"OPTIVANCE_LOCAL_TARGETS": f"127.0.0.1:{port}"}, clear=False
            ):
                base_local = f"http://127.0.0.1:{port}/"
                for argv, expected_key in (
                    (["content", "audit", base_local, "--max-pages", "3", "--allow-local-targets"], "inventory"),
                    (["geo", "analyze", base_local, "--max-pages", "3", "--allow-local-targets"], "heuristic_readiness_score"),
                    (
                        ["competitors", "analyze", "--domain", base_local, "--competitor", base_local, "--max-pages", "2", "--allow-local-targets"],
                        "competitors",
                    ),
                    (["opportunities", "report", base_local, "--max-pages", "3", "--allow-local-targets"], "opportunities"),
                ):
                    out_buf = io.StringIO()
                    with redirect_stdout(out_buf):
                        rc = cli_main(argv)
                    self.assertEqual(rc, 0, f"CLI failed for {argv}")
                    self.assertIn(expected_key, json.loads(out_buf.getvalue()))

            # Unified opportunities link content creation to critical technical blockers
            unified = build_unified_opportunities(
                technical_findings=[
                    {
                        "finding_id": "OPT-TECH-0001",
                        "severity": "Critical",
                        "category": "indexability",
                        "affected_url": "http://geo.example.com/",
                        "evidence": {"summary": "Sitewide noindex"},
                        "recommendation": "Remove sitewide noindex",
                        "verification_method": "Re-fetch homepage",
                    }
                ],
                keyword_analysis={
                    "opportunities": [
                        {
                            "normalized_query": "technical seo guide",
                            "intent": "informational",
                            "heuristic_score": 75.0,
                            "metrics_status": "unavailable",
                            "existing_coverage": "uncovered",
                            "estimated_effort": "Medium",
                        }
                    ]
                },
            )
            self.assertEqual(unified["technical_blockers_detected"], 1)
            self.assertEqual(unified["opportunities"][0]["opportunity_type"], "technical_blocker")
            content_opp = unified["opportunities"][1]
            self.assertIn("resolve_technical_blocker:OPT-TECH-0001", content_opp["dependencies"])
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(timeout=2.0)


class TestPhase5CLICommands(unittest.TestCase):
    def test_keywords_topics_brief_and_citations_cli_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kw_csv = Path(tmp) / "seeds.csv"
            kw_csv.write_text(
                "keyword,business_relevance\n"
                "how to audit seo,0.9\n"
                "seo audit checklist guide,0.8\n",
                encoding="utf-8",
            )
            cites_json = Path(tmp) / "cites.json"
            cites_json.write_text(
                json.dumps(
                    {
                        "citations": [
                            {
                                "ai_platform": "Perplexity",
                                "query": "seo audit",
                                "locale": "en-US",
                                "observed_at": "2026-12-13T10:00:00Z",
                                "target_domain": "example.com",
                                "citation_url": "https://example.com/",
                                "source_type": "user_export",
                                "evidence_reference": "row-1",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            buf1 = io.StringIO()
            with redirect_stdout(buf1):
                self.assertEqual(cli_main(["keywords", "analyze", str(kw_csv)]), 0)
            self.assertEqual(json.loads(buf1.getvalue())["unique_keywords"], 2)

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                self.assertEqual(cli_main(["topics", "cluster", "--input", str(kw_csv)]), 0)
            self.assertEqual(len(json.loads(buf2.getvalue())["clusters"]), 1)

            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                self.assertEqual(cli_main(["content", "brief", "--topic", "technical seo audit", "--format", "markdown"]), 0)
            self.assertIn("# Content Brief:", buf3.getvalue())

            buf4 = io.StringIO()
            with redirect_stdout(buf4):
                self.assertEqual(cli_main(["geo", "import-citations", str(cites_json)]), 0)
            self.assertEqual(json.loads(buf4.getvalue())["observed_count"], 1)


if __name__ == "__main__":
    unittest.main()
