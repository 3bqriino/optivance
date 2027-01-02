"""A URL that redirects to another crawled page is not a second copy of that page."""

from __future__ import annotations

import http.server
import threading
import unittest
from dataclasses import replace

from scripts.audits.hreflang import audit_hreflang
from scripts.audits.on_page import audit_on_page
from scripts.crawler.crawl_site import is_redirect_alias
from scripts.reporting.store_content import run_store_content_checks
from scripts.reporting.structure_links import run_structure_checks
from scripts.reporting.technical_audit import run_technical_audit


class _H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a) -> None:
        return

    def do_GET(self) -> None:
        base = f"http://127.0.0.1:{self.server.server_address[1]}"
        page = lambda title, lang, body: (  # noqa: E731
            f'<html lang="{lang}"><head><title>{title}</title><meta name="description" content="About {title}">'
            f'<link rel="canonical" href="{base}{self.path}">'
            f'<link rel="alternate" hreflang="en" href="{base}/blog/"><link rel="alternate" hreflang="ar" href="{base}/blog/ar/">'
            f"</head><body><h1>{title}</h1><p>{body}</p><a href='/blog/'>Blog</a> <a href='/blog/ar/'>AR</a></body></html>")
        pages = {"/blog/": page("Coffee brewing journal", "en", "words " * 80), "/blog/ar/": page("مجلة القهوة", "ar", "كلام " * 80)}
        raw = pages.get(self.path, "missing").encode()
        self.send_response(200 if self.path in pages else 404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class TestRedirectAlias(unittest.TestCase):
    def test_redirecting_url_is_not_a_duplicate(self) -> None:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        home = f"http://127.0.0.1:{srv.server_address[1]}/blog/"
        try:
            crawl = run_technical_audit(home, allow_local_targets=True, image_size_checks=0).crawl
        finally:
            srv.shutdown()
            srv.server_close()
        # The HTTP client refuses redirects to local hosts, so the redirecting URL is added by hand.
        alias = home.rstrip("/")
        crawl.pages[alias] = replace(crawl.pages[home], url=alias, final_url=home, redirect_chain=[home],
                                     redirect_status_codes=[301], crawlability="redirected")
        self.assertTrue(is_redirect_alias(crawl, alias))
        self.assertFalse(is_redirect_alias(crawl, home))
        structure = run_structure_checks(crawl)
        findings = (audit_on_page(crawl) + audit_hreflang(crawl) + structure["findings"]
                    + run_store_content_checks(crawl, http_client=None, image_size_checks=0)["findings"])
        text = " ".join(f["finding_title"] for f in findings).lower()
        for wrong in ("duplicate", "identical", "hreflang", "same topic"):
            self.assertNotIn(wrong, text)
        self.assertEqual(structure["crawl_budget"]["by_kind"].get("redirect"), 1)


if __name__ == "__main__":
    unittest.main()
