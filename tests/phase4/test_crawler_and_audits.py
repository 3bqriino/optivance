"""End-to-end Phase 4 technical SEO audit, performance, rendering, CLI, and contract tests."""

from __future__ import annotations

import http.server
import io
import json
import os
import socket
import threading
import unittest
from contextlib import redirect_stdout
from typing import Any
from unittest import mock

from optivance.__main__ import main as cli_main
from scripts.audits.hreflang import is_valid_hreflang_code
from scripts.core.contracts import validate_json_schema, validate_runtime_contract
from scripts.core.http_client import SafeHTTPClient
from scripts.performance.cwv_evidence import (
    PerformanceValidationError,
    normalize_cwv_record,
    rate_cwv_metric,
)
from scripts.rendering.render_page import (
    check_browser_request_allowed,
    compare_raw_and_rendered_dom,
    render_page_safe,
)
from scripts.reporting.technical_audit import render_markdown_report, run_technical_audit


class _FixtureSiteHandler(http.server.BaseHTTPRequestHandler):
    """Comprehensive synthetic SEO site exercising all Phase 4 modules."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_html(self, status: int, body: str, headers: dict[str, str] | None = None) -> None:
        raw = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        p = self.path
        if p == "/robots.txt":
            body = (
                b"User-agent: *\n"
                b"Disallow: /blocked-area/\n"
                b"Sitemap: http://fixture.example.com/sitemap.xml\n"
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif p == "/sitemap.xml":
            body = (
                b'<?xml version="1.0" encoding="UTF-8"?>\n'
                b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                b'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
                b"  <url><loc>http://fixture.example.com/</loc></url>\n"
                b"  <url><loc>http://fixture.example.com/noindex-page</loc></url>\n"
                b"  <url><loc>http://fixture.example.com/orphan-page</loc></url>\n"
                b"  <url><loc>http://fixture.example.com/blocked-area/secret</loc></url>\n"
                b"  <url><loc>http://fixture.example.com/old-redirect</loc></url>\n"
                b"</urlset>\n"
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/xml")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif p == "/":
            html = """<!doctype html>
<html lang="en">
<head>
  <title>Fixture Home Page</title>
  <meta name="description" content="Main home page description.">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="canonical" href="http://fixture.example.com/">
  <link rel="alternate" hreflang="en" href="http://fixture.example.com/">
  <link rel="alternate" hreflang="fr" href="http://fixture.example.com/fr">
  <link rel="alternate" hreflang="en-UK" href="http://fixture.example.com/uk">
  <script src="/app.js"></script>
  <link rel="stylesheet" href="/main.css">
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@graph": [
      {"@type": "Organization", "name": "Fixture Corp"},
      {"@type": "Article", "author": "Jane"}
    ]
  }
  </script>
  <script type="application/ld+json">{invalid json here</script>
</head>
<body>
  <h1>Fixture Home</h1>
  <a href="/fr">French Version</a>
  <a href="/broken-target">Broken Link</a>
  <a href="/dup-title">Duplicate Title Page</a>
  <a href="/canon-loop-a">Canonical Loop A</a>
  <a href="http://sub.fixture.example.com/out-of-scope">Subdomain Link</a>
  <img src="/hero.jpg">
</body>
</html>"""
            self._send_html(200, html, {"Cache-Control": "public, max-age=60"})
        elif p == "/fr":
            # Missing reciprocal link back to / and duplicate title on /dup-title check
            html = """<!doctype html>
<html lang="fr">
<head>
  <title>Page Accueil</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="canonical" href="http://fixture.example.com/fr">
  <link rel="alternate" hreflang="fr" href="http://fixture.example.com/fr">
</head>
<body><h1>Bonjour</h1></body>
</html>"""
            self._send_html(200, html)
        elif p == "/dup-title":
            html = """<!doctype html>
<html>
<head>
  <title>Fixture Home Page</title>
  <meta name="description" content="Main home page description.">
</head>
<body><h1>Duplicate</h1><h1>Second H1</h1><h2></h2></body>
</html>"""
            self._send_html(200, html)
        elif p == "/noindex-page":
            html = """<!doctype html>
<html lang="en">
<head>
  <title>Noindex Page</title>
  <meta name="robots" content="noindex, follow">
  <meta name="viewport" content="width=device-width, initial-scale=1">
</head>
<body><h1>Noindex</h1></body>
</html>"""
            self._send_html(200, html, {"X-Robots-Tag": "noindex"})
        elif p == "/orphan-page":
            html = """<!doctype html>
<html lang="en">
<head>
  <title>Orphan Candidate Page</title>
  <meta name="description" content="Orphan candidate.">
  <meta name="viewport" content="width=device-width, initial-scale=1">
</head>
<body><h1>Orphan</h1></body>
</html>"""
            self._send_html(200, html)
        elif p == "/canon-loop-a":
            html = """<!doctype html>
<html lang="en">
<head>
  <title>Loop A</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="canonical" href="http://fixture.example.com/canon-loop-b">
</head>
<body><h1>Loop A</h1><a href="/canon-loop-b">Loop B</a></body>
</html>"""
            self._send_html(200, html)
        elif p == "/canon-loop-b":
            html = """<!doctype html>
<html lang="en">
<head>
  <title>Loop B</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="canonical" href="http://fixture.example.com/canon-loop-a">
</head>
<body><h1>Loop B</h1></body>
</html>"""
            self._send_html(200, html)
        elif p == "/old-redirect":
            self.send_response(301)
            self.send_header("Location", "/")
            self.end_headers()
        elif p == "/ssrf-redirect":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
            self.end_headers()
        elif p == "/broken-target":
            self._send_html(404, "<html><body>Not Found</body></html>")
        else:
            self._send_html(404, "<html><body>Missing</body></html>")


class TestPhase4EndToEndTechnicalAudit(unittest.TestCase):
    def setUp(self) -> None:
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _FixtureSiteHandler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2.0)

    def test_end_to_end_fixture_audit_contracts_and_markdown_output(self) -> None:
        resolver = lambda h, p, f=0, s=0: [  # noqa: E731
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
        ]

        def routed_factory(ip: str, port: int, fam: int, timeout: float) -> socket.socket:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            sock.connect(("127.0.0.1", self.port))
            return sock

        client = SafeHTTPClient(resolver=resolver, socket_factory=routed_factory)
        report = run_technical_audit(
            "http://fixture.example.com/",
            http_client=client,
            max_pages=25,
            max_depth=3,
        )

        # 1. WebsiteProfile validates against Layer 1 & Layer 2 Draft 2020-12
        self.assertTrue(validate_runtime_contract("website_profile", report.website_profile).ok)
        js_prof = validate_json_schema("website_profile", report.website_profile)
        self.assertIn(js_prof.status, ("passed", "unavailable"))

        # 2. Every UrlInventoryRecord validates and respects ADR-004 (robots-blocked -> unknown indexability)
        self.assertGreaterEqual(len(report.url_inventory), 8)
        inv_by_url = {rec["url"]: rec for rec in report.url_inventory}
        for rec in report.url_inventory:
            self.assertTrue(
                validate_runtime_contract("url_inventory", rec).ok,
                f"Invalid UrlInventoryRecord: {rec}",
            )
            js_inv = validate_json_schema("url_inventory", rec)
            self.assertIn(js_inv.status, ("passed", "unavailable"))

        blocked_rec = inv_by_url["http://fixture.example.com/blocked-area/secret"]
        self.assertEqual(blocked_rec["crawlability"], "blocked_by_robots")
        self.assertEqual(blocked_rec["indexability"], "unknown")

        # Subdomain was NOT crawled (strict same_origin scope)
        self.assertNotIn("http://sub.fixture.example.com/out-of-scope", inv_by_url)

        # 3. Every accepted SeoFinding passes AuditGate and Draft 2020-12 validation
        self.assertEqual(len(report.rejected_findings), 0)
        self.assertGreaterEqual(len(report.findings), 10)
        titles = {f["finding_title"] for f in report.findings}
        for finding in report.findings:
            self.assertTrue(validate_runtime_contract("finding", finding).ok)
            js_f = validate_json_schema("finding", finding)
            self.assertIn(js_f.status, ("passed", "unavailable"))

        # Verify all expected audit detections fired
        self.assertIn("Noindex URL is included in XML sitemap", titles)
        self.assertIn("Redirecting URL is included in XML sitemap", titles)
        self.assertIn("Robots.txt-blocked URL is listed in XML sitemap", titles)
        self.assertIn("Canonical loop detected across crawled pages", titles)
        self.assertIn("Duplicate <title> across multiple audited pages", titles)
        self.assertIn("Images missing alt attribute", titles)
        self.assertIn("Invalid JSON syntax in application/ld+json script block", titles)
        self.assertIn("JSON-LD Article missing documented required properties", titles)
        self.assertIn("Invalid hreflang language or region code detected", titles)
        self.assertIn("Missing reciprocal hreflang return link from alternate URL", titles)
        self.assertIn("Internal link points to broken destination", titles)
        self.assertIn("Orphan page candidate (no observed inbound internal links)", titles)

        # 4. Performance evidence keeps field CWV honestly unavailable
        self.assertFalse(report.performance_evidence["field_cwv_available"])
        self.assertFalse(report.performance_evidence["lab_cwv_available"])
        self.assertGreater(len(report.performance_evidence["local_observations"]), 0)

        # Crawler SSRF redirect test: page redirecting to metadata IP is blocked fail-closed
        from scripts.crawler.crawl_site import CrawlConfig, crawl_site

        ssrf_crawl = crawl_site(
            "http://fixture.example.com/ssrf-redirect",
            http_client=client,
            config=CrawlConfig(max_pages=5, max_depth=1, respect_robots_txt=False),
        )
        ssrf_page = ssrf_crawl.pages["http://fixture.example.com/ssrf-redirect"]
        self.assertEqual(ssrf_page.crawlability, "error")
        self.assertEqual(ssrf_page.indexability, "unknown")
        self.assertEqual(ssrf_page.error_reason, "metadata_blocked")

        # 5. Markdown report renders cleanly
        md = render_markdown_report(report)
        self.assertIn("# Optivance Technical SEO Audit Report", md)
        self.assertIn("Unavailable (no CrUX/PSI provider configured)", md)

    def test_cli_dry_run_and_local_target_json_output(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["audit", "https://example.com/", "--dry-run"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["dry_run"])
        self.assertEqual(parsed["mode"], "Discovery")

        # Live CLI audit against local fixture server via OPTIVANCE_LOCAL_TARGETS
        buf2 = io.StringIO()
        with mock.patch.dict(
            os.environ, {"OPTIVANCE_LOCAL_TARGETS": f"127.0.0.1:{self.port}"}, clear=False
        ):
            with redirect_stdout(buf2):
                rc2 = cli_main(
                    [
                        "audit",
                        f"http://127.0.0.1:{self.port}/",
                        "--max-pages",
                        "5",
                        "--format",
                        "json",
                        "--allow-local-targets",
                    ]
                )
        self.assertEqual(rc2, 0)
        payload = json.loads(buf2.getvalue())
        self.assertEqual(payload["execution_mode"], "Discovery")
        self.assertGreaterEqual(payload["crawl_metadata"]["pages_processed"], 1)


class TestPerformanceEvidenceAndOptionalRendering(unittest.TestCase):
    def test_cwv_thresholds_field_vs_lab_and_malformed_rejection(self) -> None:
        self.assertEqual(rate_cwv_metric("LCP", 2.4, unit="s"), (2400.0, "ms", "good"))
        self.assertEqual(rate_cwv_metric("LCP", 3500, unit="ms"), (3500.0, "ms", "needs_improvement"))
        self.assertEqual(rate_cwv_metric("INP", 600, unit="ms"), (600.0, "ms", "poor"))
        self.assertEqual(rate_cwv_metric("CLS", 0.08, unit="score"), (0.08, "score", "good"))

        field_rec = normalize_cwv_record(
            {
                "metric": "LCP",
                "value": 2100,
                "unit": "ms",
                "measurement_type": "field",
                "measurement_source": "crux_api",
                "device": "mobile",
                "scope": "origin",
                "target": "https://example.com",
                "provider_identity": "google_crux",
                "evidence_provenance": "official_first_party_field",
                "date_range": ["2026-11-01", "2026-11-28"],
            }
        )
        self.assertEqual(field_rec.rating, "good")
        self.assertEqual(field_rec.measurement_type, "field")

        # Reject invalid measurement_type (cannot mix local observation into CWV)
        with self.assertRaises(PerformanceValidationError):
            normalize_cwv_record(
                {
                    "metric": "LCP",
                    "value": 1000,
                    "unit": "ms",
                    "measurement_type": "local_observation",
                    "measurement_source": "local",
                    "device": "mobile",
                    "target": "https://example.com",
                    "provider_identity": "local",
                    "evidence_provenance": "local",
                }
            )

        # Reject invalid date range order
        with self.assertRaises(PerformanceValidationError):
            normalize_cwv_record(
                {
                    "metric": "CLS",
                    "value": 0.05,
                    "unit": "score",
                    "measurement_type": "lab",
                    "measurement_source": "psi",
                    "device": "desktop",
                    "target": "https://example.com",
                    "provider_identity": "psi",
                    "evidence_provenance": "lab",
                    "date_range": ["2026-12-10", "2026-12-01"],
                }
            )

    def test_hreflang_code_validation(self) -> None:
        for valid in ("en", "en-US", "en-GB", "zh-Hans-CN", "x-default"):
            self.assertTrue(is_valid_hreflang_code(valid), valid)
        for invalid in ("en-UK", "123", "english", "en-US-extra-bad", ""):
            self.assertFalse(is_valid_hreflang_code(invalid), invalid)

    def test_optional_rendering_ssrf_guard_fallback_and_dom_parity(self) -> None:
        # Subresource SSRF blocked even when top-level local target is allowed
        ok_sub, reason_sub = check_browser_request_allowed(
            "http://169.254.169.254/latest/meta-data/",
            resource_type="fetch",
            allow_local_targets=True,
            local_targets_env="169.254.169.254:80",
        )
        self.assertFalse(ok_sub)
        self.assertEqual(reason_sub, "ssrf_blocked:metadata_blocked")

        ok_file, reason_file = check_browser_request_allowed("file:///etc/passwd", resource_type="document")
        self.assertFalse(ok_file)
        self.assertEqual(reason_file, "ssrf_blocked:disallowed_scheme")

        # External Playwright rendering is disabled by default even if playwright is installed
        with mock.patch("scripts.rendering.render_page.is_playwright_available", return_value=True):
            res = render_page_safe(
                "https://example.com/",
                resolver=lambda h, p, f=0, s=0: [
                    (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
                ],
            )
        self.assertEqual(res.status, "unavailable")
        self.assertEqual(res.reason, "external_browser_rendering_disabled_by_default")

        # Unsafe initial URLs are still explicitly blocked
        res_blocked = render_page_safe("http://169.254.169.254/latest/meta-data/")
        self.assertEqual(res_blocked.status, "blocked")
        self.assertEqual(res_blocked.reason, "ssrf_blocked:metadata_blocked")

        # Raw vs rendered DOM parity detection
        raw_html = "<html><head><title>Loading...</title></head><body><div id='app'></div></body></html>"
        rendered_html = (
            "<html><head><title>Real Product Title</title>"
            "<link rel='canonical' href='https://example.com/product'></head>"
            "<body><h1>Product Name</h1><a href='/buy'>Buy</a>"
            "<p>" + ("Detailed JS rendered product content. " * 20) + "</p></body></html>"
        )
        parity = compare_raw_and_rendered_dom(raw_html, rendered_html, url="https://example.com/product")
        self.assertTrue(parity.title_changed)
        self.assertTrue(parity.canonical_changed)
        self.assertIn("title_js_modified", parity.js_dependent_signals)
        self.assertIn("main_content_js_rendered", parity.js_dependent_signals)


if __name__ == "__main__":
    unittest.main()
