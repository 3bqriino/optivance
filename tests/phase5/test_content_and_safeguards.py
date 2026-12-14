"""Deterministic tests for Topic Clustering, Site Architecture, Content Audit, Briefs, Programmatic & Multilingual."""

from __future__ import annotations

import http.server
import socket
import threading
import unittest
from typing import Any

from scripts.content.content_audit import audit_content
from scripts.content.content_briefs import generate_content_brief
from scripts.content.multilingual_content import (
    audit_multilingual_content,
    detect_page_language_with_uncertainty,
)
from scripts.content.programmatic_content import ProgrammaticPagePlan, evaluate_programmatic_plan
from scripts.content.site_architecture import build_site_architecture_plan
from scripts.content.topic_clustering import build_topic_clusters
from scripts.core.audit_gate import AuditGate, ExecutionMode
from scripts.core.contracts import validate_json_schema, validate_runtime_contract
from scripts.core.http_client import SafeHTTPClient
from scripts.crawler.crawl_site import CrawlConfig, crawl_site
from scripts.search.keyword_research import import_keywords_from_json


class TestTopicClusteringAndContentBriefs(unittest.TestCase):
    def test_deterministic_clustering_intent_separation_and_unclustered(self) -> None:
        recs = import_keywords_from_json(
            {
                "keywords": [
                    "how to run technical seo audit",
                    "technical seo audit checklist guide",
                    "buy technical seo audit tool",  # Different intent -> should not merge into informational cluster
                    "completely unrelated astronomy topic",
                ]
            }
        )
        clusters, unclustered = build_topic_clusters(recs)
        self.assertEqual(len(clusters), 1)
        self.assertEqual(clusters[0].search_intents, ("informational",))
        self.assertIn("buy technical seo audit tool", unclustered)
        self.assertIn("completely unrelated astronomy topic", unclustered)

        arch = build_site_architecture_plan(clusters)
        self.assertEqual(len(arch["page_recommendations"]), 1)
        self.assertEqual(arch["page_recommendations"][0]["action"], "create_new")

    def test_content_briefs_english_and_arabic(self) -> None:
        brief_en = generate_content_brief("technical seo audit", secondary_keywords=["robots.txt audit"])
        d_en = brief_en.to_dict()
        self.assertEqual(d_en["language"], "en")
        self.assertEqual(d_en["audience_confidence"], "Low")
        self.assertTrue(d_en["limitations"])
        self.assertTrue(d_en["verification_checklist"])

        brief_ar = generate_content_brief("تحسين محركات البحث التقني", target_audience="أصحاب المواقع")
        d_ar = brief_ar.to_dict()
        self.assertEqual(d_ar["language"], "ar")
        self.assertEqual(d_ar["audience_confidence"], "High")


class TestProgrammaticAndMultilingualSafeguards(unittest.TestCase):
    def test_programmatic_safeguards_block_template_swaps_and_mass_unreviewed_batches(self) -> None:
        bad_plan = ProgrammaticPagePlan(
            pattern_type="location_pages",
            planned_page_count=50,
            unique_value_criterion="city swap",
            data_source_defensibility="template_swap_only",
            human_review_plan="",
            sample_page_texts=(
                "Best plumber in Cairo call us today for fast repair service.",
                "Best plumber in Alexandria call us today for fast repair service.",
            ),
        )
        res_bad = evaluate_programmatic_plan(bad_plan)
        self.assertFalse(res_bad.approved_for_planning)
        self.assertEqual(res_bad.risk_level, "High")
        self.assertTrue(res_bad.human_approval_required)
        self.assertGreaterEqual(len(res_bad.detected_risks), 3)

        good_plan = ProgrammaticPagePlan(
            pattern_type="dataset_driven",
            planned_page_count=3,
            unique_value_criterion="Each page publishes original first-party benchmark telemetry and verified lab data.",
            data_source_defensibility="first_party_proprietary",
            human_review_plan="Senior technical editor reviews every page before publication.",
        )
        res_good = evaluate_programmatic_plan(good_plan)
        self.assertTrue(res_good.approved_for_planning)
        self.assertEqual(res_good.risk_level, "Low")

    def test_multilingual_arabic_dialect_preservation_and_mismatch_detection(self) -> None:
        dialect = detect_page_language_with_uncertainty("عايز اعرف ازاي احسن سرعة الموقع عشان الزوار")
        self.assertEqual(dialect["detected_language"], "ar")
        self.assertTrue(dialect["dialect_markers_present"])

        uncertain = detect_page_language_with_uncertainty("OK 123")
        self.assertEqual(uncertain["detected_language"], "unknown")
        self.assertEqual(uncertain["confidence"], "Low")

        class _MultiLangHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                if self.path == "/robots.txt":
                    body = b"User-agent: *\nAllow: /\n"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/":
                    html = (
                        "<html lang='en'><head><title>Technical SEO Audit Guide</title></head>"
                        "<body><h1>Technical SEO Audit Guide</h1>"
                        "<a href='/overlap'>Overlap</a><a href='/ar-mismatch'>AR</a></body></html>"
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.send_header("Content-Length", str(len(html)))
                    self.end_headers()
                    self.wfile.write(html)
                elif self.path == "/overlap":
                    html = (
                        "<html lang='en'><head><title>Technical SEO Audit Guide Complete</title></head>"
                        "<body><h1>Technical SEO Audit Guide</h1></body></html>"
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.send_header("Content-Length", str(len(html)))
                    self.end_headers()
                    self.wfile.write(html)
                elif self.path == "/ar-mismatch":
                    html = (
                        "<html lang='en'><head><title>دليل تحسين محركات البحث الكامل</title></head>"
                        "<body><h1>دليل تحسين محركات البحث للمواقع العربية الحديثة</h1></body></html>"
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(html)))
                    self.end_headers()
                    self.wfile.write(html)
                else:
                    self.send_response(404)
                    self.end_headers()

        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MultiLangHandler)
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
            crawl = crawl_site("http://multi.example.com/", http_client=client, config=CrawlConfig(max_pages=10))

            # Content audit detects cannibalization_candidate and passes AuditGate + Draft 2020-12
            audit_res = audit_content(crawl)
            titles = {f["finding_title"] for f in audit_res["findings"]}
            self.assertIn("Overlapping topic coverage (cannibalization_candidate)", titles)
            gate = AuditGate(default_mode=ExecutionMode.DISCOVERY)
            for f in audit_res["findings"]:
                self.assertTrue(validate_runtime_contract("finding", f).ok)
                self.assertIn(validate_json_schema("finding", f).status, ("passed", "unavailable"))
                self.assertTrue(gate.evaluate_finding(f).allowed)

            # Multilingual audit detects declared lang='en' vs observed Arabic script
            ml = audit_multilingual_content(crawl)
            by_url = {s["url"]: s for s in ml["page_statuses"]}
            self.assertEqual(by_url["http://multi.example.com/ar-mismatch"]["translation_status"], "mismatch_detected")

            # Short valid page is NOT falsely flagged as low quality by word count alone
            self.assertFalse(
                any("thin" in f["finding_title"].lower() for f in audit_res["findings"])
            )

            # Site architecture internal linking & content strategy end-to-end
            from scripts.content.content_strategy import build_content_strategy

            strat = build_content_strategy(crawl)
            self.assertIn("site_architecture", strat)
            self.assertIn("content_audit", strat)
            self.assertIn("topic_clusters", strat)
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
