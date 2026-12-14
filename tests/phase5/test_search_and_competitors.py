"""Deterministic tests for Keyword Research, Search Intent, SERP Evidence, and Competitor Analysis."""

from __future__ import annotations

import http.server
import socket
import threading
import unittest
from typing import Any

from scripts.core.http_client import SafeHTTPClient
from scripts.crawler.crawl_site import CrawlConfig, crawl_site
from scripts.search.competitor_analysis import (
    analyze_competitor_gaps,
    classify_competitor_domain,
    crawl_competitor_public_content,
)
from scripts.search.keyword_research import (
    analyze_keywords,
    classify_search_intent,
    import_keywords_from_csv,
    import_keywords_from_json,
    normalize_keyword,
)
from scripts.search.serp_intelligence import import_serp_observations, missing_serp_status


class TestKeywordResearchAndIntent(unittest.TestCase):
    def test_normalization_arabic_english_mixed_and_variant_preservation(self) -> None:
        norm_en, _, lang_en = normalize_keyword("  How   to  Audit SEO?!  ")
        self.assertEqual(norm_en, "how to audit seo")
        self.assertEqual(lang_en, "en")

        # Arabic spelling variants stay distinct in normalized_query but share variant_fold_key
        n1, f1, l1 = normalize_keyword("أفضل شركة تسويق")
        n2, f2, l2 = normalize_keyword("افضل شركه تسويق")
        self.assertEqual(l1, "ar")
        self.assertEqual(l2, "ar")
        self.assertNotEqual(n1, n2)
        self.assertEqual(f1, f2)

        _, _, l_mix = normalize_keyword("تحسين محركات البحث SEO guide")
        self.assertEqual(l_mix, "mixed")

    def test_csv_and_json_import_no_fabricated_metrics_and_score_decomposition(self) -> None:
        csv_data = (
            "keyword,search_volume,business_relevance\n"
            "how to audit technical seo,,0.9\n"
            "buy seo audit tool,1200,0.8\n"
            "أفضل أداة سيو,,0.7\n"
            "افضل اداة سيو,,0.7\n"
        )
        recs = import_keywords_from_csv(csv_data)
        self.assertEqual(len(recs), 4)
        self.assertEqual(recs[0].metrics_status, "unavailable")
        self.assertIsNone(recs[0].provider_volume)
        self.assertEqual(recs[1].metrics_status, "provider_supplied")
        self.assertEqual(recs[1].provider_volume, 1200)

        json_recs = import_keywords_from_json(
            '{"keywords": ["how to audit technical seo", {"keyword": "clinic near me", "intent": "local"}]}'
        )
        analysis = analyze_keywords(recs + json_recs)
        # Duplicate "how to audit technical seo" deduplicated cleanly
        self.assertEqual(analysis["unique_keywords"], 5)
        self.assertEqual(analysis["provider_metrics_available_count"], 1)
        by_norm = {k["normalized_query"]: k for k in analysis["keywords"]}
        self.assertIn("افضل اداة سيو", by_norm["أفضل أداة سيو"]["arabic_variants"])
        for opp in analysis["opportunities"]:
            self.assertIn("score_components", opp)
            self.assertAlmostEqual(sum(opp["score_components"].values()), opp["heuristic_score"], places=2)

    def test_intent_classification_and_manual_override(self) -> None:
        self.assertEqual(classify_search_intent("how to fix canonical loop").intent, "informational")
        self.assertEqual(classify_search_intent("best technical seo tools comparison").intent, "commercial_investigation")
        self.assertEqual(classify_search_intent("buy enterprise seo audit").intent, "transactional")
        self.assertEqual(classify_search_intent("seo agency in dubai").intent, "local")
        self.assertEqual(classify_search_intent("أفضل أداة تحليل سيو").intent, "commercial_investigation")
        self.assertEqual(classify_search_intent("سعر خدمة السيو").intent, "transactional")

        override = classify_search_intent("ambiguous term", manual_intent="navigational")
        self.assertEqual(override.intent, "navigational")
        self.assertEqual(override.classification_source, "manual_override")


class TestSERPAndCompetitorIntelligence(unittest.TestCase):
    def test_serp_import_validation_and_unavailable_status(self) -> None:
        unavail = missing_serp_status()
        self.assertEqual(unavail.status, "unavailable")
        self.assertEqual(len(unavail.snapshots), 0)

        payload = {
            "serp_observations": [
                {
                    "query": "technical seo audit",
                    "locale": "en-US",
                    "device": "desktop",
                    "observed_at": "2026-12-13T12:00:00Z",
                    "source": "user_export",
                    "organic_results": [
                        {"position": 1, "url": "https://comp.example.com/guide", "title": "SEO Guide"}
                    ],
                    "features": [
                        {"feature_type": "ai_overview", "evidence_reference": "export-row-1"},
                        {"feature_type": "featured_snippet", "evidence_reference": ""},  # rejected: no evidence
                    ],
                },
                {
                    "query": "missing timestamp query",
                    "locale": "en-US",
                    "source": "user_export",
                },
            ]
        }
        res = import_serp_observations(payload)
        self.assertEqual(res.status, "available")
        self.assertEqual(len(res.snapshots), 1)
        self.assertEqual(len(res.snapshots[0].features), 1)
        self.assertEqual(res.snapshots[0].features[0].feature_type, "ai_overview")
        # Both the unsupported feature and the missing-timestamp record were rejected
        self.assertEqual(len(res.rejected_records), 2)

    def test_competitor_classification_and_bounded_public_gap_analysis(self) -> None:
        self.assertEqual(classify_competitor_domain("amazon.com"), "marketplace_directory")
        self.assertEqual(classify_competitor_domain("en.wikipedia.org"), "informational_publisher")
        self.assertEqual(classify_competitor_domain("rival.example.com", declared_type="business_competitor"), "business_competitor")

        class _DualSiteHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                host = (self.headers.get("Host") or "").lower()
                if self.path == "/robots.txt":
                    body = b"User-agent: *\nAllow: /\n"
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if "target.example.com" in host:
                    html = b"<html lang='en'><head><title>Technical SEO Audit</title></head><body><h1>Technical SEO Audit</h1></body></html>"
                else:
                    html = b"<html lang='en'><head><title>Technical SEO Audit & Schema Markup</title></head><body><h1>Schema Markup Guide</h1></body></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)

        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _DualSiteHandler)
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
            target_crawl = crawl_site("http://target.example.com/", http_client=client, config=CrawlConfig(max_pages=5))
            comp_profile, _ = crawl_competitor_public_content(
                "http://comp.example.com/",
                http_client=client,
                declared_type="business_competitor",
                max_pages=5,
            )
            gap = analyze_competitor_gaps(target_crawl, [comp_profile])
            self.assertIn("schema", gap.competitor_only_topics)
            self.assertIn("audit", gap.shared_topics)

            # Explicit domain exclusion removes competitor from gap comparison
            gap_excl = analyze_competitor_gaps(
                target_crawl,
                [comp_profile],
                excluded_domains={"comp.example.com"},
            )
            self.assertEqual(len(gap_excl.competitors), 0)
            self.assertEqual(gap_excl.competitor_only_topics, ())

            # Keyword extraction from Phase 4 crawl works deterministically
            from scripts.search.keyword_research import extract_keywords_from_crawl

            extracted_kws = extract_keywords_from_crawl(target_crawl)
            self.assertTrue(any(k.source == "crawl_title" for k in extracted_kws))

            # SSRF protection inherited by competitor crawler (metadata IP blocked)
            ssrf_prof, ssrf_crawl = crawl_competitor_public_content(
                "http://169.254.169.254/latest/meta-data/",
                http_client=SafeHTTPClient(),
                max_pages=2,
            )
            self.assertEqual(ssrf_prof.pages_crawled, 1)
            self.assertEqual(
                ssrf_crawl.pages["http://169.254.169.254/latest/meta-data/"].crawlability,
                "unreachable",
            )
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
