"""Comprehensive regression tests for OPT-01..OPT-06, F1..F3, Phase D orphan aggregation, and Phase E version sync."""

from __future__ import annotations

import io
import json
import os
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evals.benchmark_runner import _LocalFixtureServer
from optivance import PEP440_VERSION, __version__
from optivance.__main__ import main as cli_main
from scripts.ai_visibility.entity_consistency import check_entity_consistency
from scripts.ai_visibility.geo_analysis import analyze_geo_readiness
from scripts.content.content_audit import build_content_inventory
from scripts.core.http_client import SafeHTTPClient
from scripts.crawler.crawl_site import CrawlConfig, crawl_site
from scripts.crawler.html_extract import extract_html_signals
from scripts.reporting.render_report import render_markdown_unified_report, render_standalone_html_report
from scripts.reporting.technical_audit import render_markdown_report, run_technical_audit

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestOPT01FullPageWordCount(unittest.TestCase):
    def test_12000_word_page_streaming_count_and_bounded_sample(self) -> None:
        words_body = " ".join(f"word{i}" for i in range(12000))
        html = (
            "<!doctype html><html lang='en'><head><title>Long Page</title>"
            "<script>var ignored = 'one two three four five';</script>"
            "<style>.hidden { color: red; }</style></head>"
            f"<body><h1>Long Article</h1><p>{words_body}</p>"
            "<div hidden>hidden secret words should not count</div></body></html>"
        )
        ext = extract_html_signals(html, base_url="https://example.com/")
        # 12000 body words + 2 H1 words = 12002 (within 2% of 12000)
        self.assertGreaterEqual(ext.visible_text_word_count, 11760)
        self.assertLessEqual(ext.visible_text_word_count, 12240)
        # Sample MUST remain bounded at <= 4000 chars
        self.assertLessEqual(len(ext.visible_text_sample), 4000)

    def test_arabic_mixed_split_nodes_and_empty_page(self) -> None:
        html = (
            "<html lang='ar'><body>"
            "<p>مرحبا بكم في اختبار تحليل المحتوى العربي</p>"
            "<p>hel<b>lo</b> world — SEO &amp; GEO</p>"
            "<script>console.log('ignored script text')</script>"
            "</body></html>"
        )
        ext = extract_html_signals(html, base_url="https://example.com/ar")
        # 7 Arabic words + "hello", "world", "SEO", "GEO" = 11 words
        self.assertEqual(ext.visible_text_word_count, 11)

        empty = extract_html_signals("<html><head><title>Empty</title></head><body></body></html>", base_url="https://example.com/")
        self.assertEqual(empty.visible_text_word_count, 0)

    def test_content_inventory_uses_full_page_word_count(self) -> None:
        big_text = " ".join(["keyword"] * 2500)
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": f"<html lang='en'><head><title>Big</title></head><body><h1>Big</h1><p>{big_text}</p></body></html>"},
        }
        with _LocalFixtureServer(routes) as srv:
            crawl = crawl_site(
                srv.base_url + "/",
                http_client=SafeHTTPClient(allow_local_targets=True, local_targets_env=f"127.0.0.1:{srv.port}"),
                config=CrawlConfig(max_pages=5, max_depth=1),
            )
            inv = build_content_inventory(crawl)
            self.assertEqual(len(inv), 1)
            self.assertGreaterEqual(inv[0].word_count_estimate, 2500)
            self.assertEqual(inv[0].to_dict()["visible_text_word_count"], inv[0].word_count_estimate)


class TestOPT02And03And04AndF1F2F3(unittest.TestCase):
    def test_opt02_decoded_html_bytes_and_compression_metadata(self) -> None:
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>T</title><link rel='canonical' href='{base_url}/'></head><body><h1>H</h1></body></html>"},
        }
        with _LocalFixtureServer(routes) as srv:
            report = run_technical_audit(srv.base_url + "/", allow_local_targets=True)
            obs = report.performance_evidence["local_observations"][0]
            self.assertIn("decoded_html_bytes", obs)
            self.assertNotIn("html_transfer_bytes", obs)
            self.assertFalse(obs["compression_negotiated"])
            self.assertEqual(obs["requested_encoding"], "identity")
            self.assertIn("identity", obs["transfer_size_note"].lower())

    def test_opt03_seed_primary_language_and_f1_missing_hreflang(self) -> None:
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/en/": {
                "status": 200,
                "headers": {"Content-Type": "text/html; charset=utf-8"},
                "body": "<html lang='en'><head><title>English Home</title><link rel='canonical' href='{base_url}/en/'></head><body><h1>Welcome</h1><a href='/ar/'>Arabic</a></body></html>",
            },
            "/ar/": {
                "status": 200,
                "headers": {"Content-Type": "text/html; charset=utf-8"},
                "body": "<html lang='ar'><head><title>الصفحة الرئيسية</title><link rel='canonical' href='{base_url}/ar/'></head><body><h1>أهلاً</h1><a href='/en/'>English</a></body></html>",
            },
        }
        with _LocalFixtureServer(routes) as srv:
            # English seed + Arabic alternate -> primary MUST be 'en', NOT 'ar'
            rep_en = run_technical_audit(srv.base_url + "/en/", allow_local_targets=True)
            self.assertEqual(rep_en.website_profile["primary_language"], "en")
            self.assertEqual(rep_en.website_profile.get("additional_languages"), ["ar"])
            # F1: Multilingual /en/ <-> /ar/ without hreflang triggers 1 Medium/Medium finding
            f1_findings = [
                f for f in rep_en.findings
                if f["category"] == "international" and "without reciprocal hreflang" in f["finding_title"].lower()
            ]
            self.assertEqual(len(f1_findings), 1)
            self.assertEqual(f1_findings[0]["severity"], "Medium")
            self.assertEqual(f1_findings[0]["confidence"], "Medium")

            # Arabic seed + English alternate -> primary MUST be 'ar'
            rep_ar = run_technical_audit(srv.base_url + "/ar/", allow_local_targets=True)
            self.assertEqual(rep_ar.website_profile["primary_language"], "ar")

    def test_opt04_sitemap_fallback_default_path_and_none(self) -> None:
        # Case A: robots.txt 404, /sitemap.xml exists -> discovery_source='default_path'
        routes_with_sm = {
            "/sitemap.xml": {
                "status": 200,
                "headers": {"Content-Type": "application/xml"},
                "body": "<?xml version='1.0' encoding='UTF-8'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'><url><loc>{base_url}/</loc></url></urlset>",
            },
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>Home</title><link rel='canonical' href='{base_url}/'></head><body><h1>Home</h1></body></html>"},
        }
        with _LocalFixtureServer(routes_with_sm) as srv:
            rep = run_technical_audit(srv.base_url + "/", allow_local_targets=True)
            self.assertEqual(rep.sitemap_summary["discovery_source"], "default_path")
            self.assertEqual(rep.sitemap_summary["discovered_url_count"], 1)
            self.assertTrue(any(a["outcome"] == "fetched" for a in rep.sitemap_summary["attempted"]))

        # Case B: robots.txt has no Sitemap and both default paths 404 -> discovery_source='none' + 1 Informational finding
        routes_no_sm = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>Home</title><link rel='canonical' href='{base_url}/'></head><body><h1>Home</h1></body></html>"},
        }
        with _LocalFixtureServer(routes_no_sm) as srv:
            rep = run_technical_audit(srv.base_url + "/", allow_local_targets=True)
            self.assertEqual(rep.sitemap_summary["discovery_source"], "none")
            self.assertEqual(len(rep.sitemap_summary["attempted"]), 2)
            sm_findings = [f for f in rep.findings if "no xml sitemap" in f["finding_title"].lower()]
            self.assertEqual(len(sm_findings), 1)
            self.assertEqual(sm_findings[0]["severity"], "Informational")

    def test_f2_missing_canonical_aggregated_and_excludes_noindex(self) -> None:
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>A</title></head><body><h1>A</h1><a href='/b'>B</a><a href='/no'>No</a></body></html>"},
            "/b": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>B</title></head><body><h1>B</h1></body></html>"},
            "/no": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><meta name='robots' content='noindex'><title>No</title></head><body><h1>No</h1></body></html>"},
        }
        with _LocalFixtureServer(routes) as srv:
            rep = run_technical_audit(srv.base_url + "/", allow_local_targets=True)
            canon_findings = [f for f in rep.findings if "missing self-referencing canonical" in f["finding_title"].lower()]
            self.assertEqual(len(canon_findings), 1)
            self.assertEqual(canon_findings[0]["affected_url"], "sitewide")
            # Only / and /b (2 indexable pages), /no excluded!
            self.assertEqual(canon_findings[0]["affected_url_count"], 2)

    def test_f3_date_context_and_structured_data_in_json_md_html(self) -> None:
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/": {
                "status": 200,
                "headers": {"Content-Type": "text/html; charset=utf-8"},
                "body": "<html lang='en'><head><title>Dated Page</title><link rel='canonical' href='{base_url}/'><script type='application/ld+json'>{\"@context\":\"https://schema.org\",\"@type\":\"Organization\",\"name\":\"Acme\"}</script></head><body><h1>Updated 2026-03-15</h1><p>Published 2026-03-15.</p></body></html>",
            },
        }
        with _LocalFixtureServer(routes) as srv:
            rep = run_technical_audit(srv.base_url + "/", allow_local_targets=True)
            d = rep.to_dict()
            self.assertEqual(d["content_signals_summary"]["date_context"]["pages_with_explicit_date_context"], 1)
            self.assertEqual(d["content_signals_summary"]["structured_data"]["valid_jsonld_entities"], 1)
            md = render_markdown_report(rep)
            self.assertIn("Date Context Signals", md)
            md_uni = render_markdown_unified_report(d)
            self.assertIn("Date Context & Structured Data Signals", md_uni)
            html = render_standalone_html_report(d)
            self.assertIn("Date Context &amp; Structured Data Signals", html)


class TestOPT05LocalTargetsAndOPT06EntityConsistencyAndPhaseDAndE(unittest.TestCase):
    def test_opt05_allow_local_targets_works_without_env_and_blocks_without_flag(self) -> None:
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>Local</title><link rel='canonical' href='{base_url}/'></head><body><h1>Local</h1></body></html>"},
        }
        prev = os.environ.pop("OPTIVANCE_LOCAL_TARGETS", None)
        try:
            with _LocalFixtureServer(routes) as srv:
                # 1. With --allow-local-targets alone (NO env var) -> succeeds!
                buf_ok = io.StringIO()
                with redirect_stdout(buf_ok):
                    rc_ok = cli_main(["audit", srv.base_url + "/", "--allow-local-targets", "--format", "json"])
                self.assertEqual(rc_ok, 0)
                self.assertEqual(json.loads(buf_ok.getvalue())["crawl_metadata"]["pages_processed"], 1)

                # 2. Without --allow-local-targets -> policy blocked -> non-zero exit code!
                buf_out, buf_err = io.StringIO(), io.StringIO()
                with redirect_stdout(buf_out), redirect_stderr(buf_err):
                    rc_blocked = cli_main(["audit", srv.base_url + "/", "--format", "json"])
                self.assertNotEqual(rc_blocked, 0)
                self.assertTrue(json.loads(buf_out.getvalue())["crawl_metadata"]["seed_policy_blocked"])
        finally:
            if prev is not None:
                os.environ["OPTIVANCE_LOCAL_TARGETS"] = prev

    def test_opt06_entity_consistency_not_evaluated_and_dynamic_geo_denominator(self) -> None:
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>Plain Page</title></head><body><h1>Plain</h1><h2>Section</h2><p>Plain content with no brand or org metadata.</p></body></html>"},
        }
        with _LocalFixtureServer(routes) as srv:
            crawl = crawl_site(
                srv.base_url + "/",
                http_client=SafeHTTPClient(allow_local_targets=True, local_targets_env=f"127.0.0.1:{srv.port}"),
                config=CrawlConfig(max_pages=5, max_depth=1),
            )
            ec = check_entity_consistency(crawl)
            self.assertIsNone(ec.consistent)
            self.assertEqual(ec.status, "not_evaluated")
            self.assertEqual(ec.reason, "insufficient_entities")

            geo = analyze_geo_readiness(crawl)
            self.assertEqual(geo.evaluated_max_points, 80.0)
            self.assertIsNone(geo.score_components["entity_consistency_max_20"])
            self.assertIn("entity_consistency", geo.not_evaluated_components)

    def test_phase_d_orphan_aggregation_on_bounded_partial_crawl(self) -> None:
        sm_entries = "".join(f"<url><loc>{{base_url}}/post-{i}</loc></url>" for i in range(1, 15))
        routes = {
            "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\nSitemap: {base_url}/sitemap.xml\n"},
            "/sitemap.xml": {"status": 200, "headers": {"Content-Type": "application/xml"}, "body": f"<?xml version='1.0' encoding='UTF-8'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'><url><loc>{{base_url}}/</loc></url>{sm_entries}</urlset>"},
            "/": {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": "<html lang='en'><head><title>Blog</title><link rel='canonical' href='{base_url}/'></head><body><h1>Blog</h1></body></html>"},
        }
        for i in range(1, 15):
            routes[f"/post-{i}"] = {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": f"<html lang='en'><head><title>Post {i}</title><link rel='canonical' href='{{base_url}}/post-{i}'></head><body><h1>Post {i}</h1></body></html>"}

        with _LocalFixtureServer(routes) as srv:
            rep = run_technical_audit(srv.base_url + "/", max_pages=3, max_depth=2, allow_local_targets=True)
            orphan_findings = [f for f in rep.findings if "orphan" in f["finding_title"].lower()]
            # Must be aggregated into ONE single summary finding (not 14 individual findings!)
            self.assertEqual(len(orphan_findings), 1)
            self.assertEqual(orphan_findings[0]["affected_url"], "sitewide")
            self.assertEqual(orphan_findings[0]["severity"], "Informational")
            self.assertGreaterEqual(orphan_findings[0]["affected_url_count"], 10)

    def test_phase_e_version_consistency_1_0_0_rc_2(self) -> None:
        self.assertEqual(__version__, "1.0.0-rc.2")
        self.assertEqual(PEP440_VERSION, "1.0.0rc2")
        pyproj = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(pyproj["project"]["version"], "1.0.0rc2")
        skill = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('version: "1.0.0-rc.2"', skill)
        buf = io.StringIO()
        with self.assertRaises(SystemExit) as cm:
            with redirect_stdout(buf):
                cli_main(["--version"])
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("1.0.0-rc.2", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
