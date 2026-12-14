"""Comprehensive RFC 9309 robots.txt conformance and security tests."""

from __future__ import annotations

import http.server
import socket
import threading
import unittest
from typing import Any

from scripts.core.http_client import SafeHTTPClient
from scripts.discovery.robots_parser import fetch_and_parse_robots, parse_robots_txt


class TestRFC9309RobotsParser(unittest.TestCase):
    def test_longest_match_precedence_and_equal_length_allow_wins(self) -> None:
        # Classic counterexample where stdlib urllib.robotparser fails (uses first-match):
        robots = (
            "User-agent: *\n"
            "Disallow: /blog/\n"
            "Allow: /blog/public/\n"
            "Disallow: /exact\n"
            "Allow: /exact\n"
        )
        parser = parse_robots_txt(robots)
        self.assertFalse(parser.can_fetch("/blog/private").allowed)
        self.assertEqual(parser.can_fetch("/blog/private").crawlability, "blocked_by_robots")
        # Longer Allow rule MUST win over earlier shorter Disallow rule
        self.assertTrue(parser.can_fetch("/blog/public/post-1").allowed)
        # Equal-length Allow MUST win over Disallow (RFC 9309 §2.2.2)
        self.assertTrue(parser.can_fetch("/exact").allowed)

    def test_specific_group_precedence_adjacent_user_agents_and_wildcard_fallback(self) -> None:
        robots = (
            "User-agent: *\n"
            "Disallow: /all-blocked\n"
            "\n"
            "User-agent: Optivance-Audit\n"
            "User-agent: OtherBot\n"
            "Disallow: /bot-only\n"
            "Allow: /all-blocked\n"
        )
        parser = parse_robots_txt(robots)
        # Optivance-Audit/0.1 matches specific group (ignores * group)
        self.assertTrue(parser.can_fetch("/all-blocked", user_agent="Optivance-Audit/0.1").allowed)
        self.assertFalse(parser.can_fetch("/bot-only", user_agent="Optivance-Audit/0.1").allowed)
        # Adjacent User-agent shares rules
        self.assertFalse(parser.can_fetch("/bot-only", user_agent="otherbot/2.0").allowed)
        # Unlisted bot falls back to *
        self.assertFalse(parser.can_fetch("/all-blocked", user_agent="RandomBot/1.0").allowed)
        self.assertTrue(parser.can_fetch("/bot-only", user_agent="RandomBot/1.0").allowed)

    def test_wildcards_end_anchors_and_percent_encoding(self) -> None:
        robots = (
            "User-agent: *\n"
            "Disallow: /*.pdf$\n"
            "Disallow: /search*sort=\n"
            "Disallow: /a%7Eb\n"
            "Disallow: /dir%2Fsub\n"
            "Allow: /docs/guide.pdf?download=1\n"
        )
        parser = parse_robots_txt(robots)
        self.assertFalse(parser.can_fetch("/docs/guide.pdf").allowed)
        self.assertTrue(parser.can_fetch("/docs/guide.pdf?download=1").allowed)
        self.assertFalse(parser.can_fetch("/search?q=seo&sort=asc").allowed)
        # Unreserved %7E normalizes to ~
        self.assertFalse(parser.can_fetch("/a~b/page").allowed)
        # Reserved %2F stays distinct from literal /
        self.assertFalse(parser.can_fetch("/dir%2fsub").allowed)
        self.assertTrue(parser.can_fetch("/dir/sub").allowed)

    def test_global_sitemaps_bom_malformed_lines_crawl_delay_and_truncation(self) -> None:
        raw = (
            b"\xef\xbb\xbf"
            b"# Leading comment\n"
            b"Sitemap: https://example.com/sitemap-top.xml\n"
            b"MalformedLineWithoutColon\n"
            b"User-agent: *\n"
            b"Crawl-delay: 2.5\n"
            b"Noindex: /ignored-nonstandard\n"
            b"Disallow: /admin/\n"
            b"Sitemap: https://example.com/sitemap-in-group.xml\n"
        )
        parser = parse_robots_txt(raw)
        self.assertEqual(
            parser.sitemaps,
            ("https://example.com/sitemap-top.xml", "https://example.com/sitemap-in-group.xml"),
        )
        self.assertGreaterEqual(parser.malformed_lines, 1)
        ev = parser.can_fetch("/admin/panel")
        self.assertFalse(ev.allowed)
        self.assertEqual(ev.crawl_delay, 2.5)

        # Empty file allows all
        self.assertTrue(parse_robots_txt(b"").can_fetch("/anything").allowed)

        # 500 KiB truncation cap enforced cleanly
        huge = b"User-agent: *\nDisallow: /a\n" + (b"# padding\n" * 60000)
        p_trunc = parse_robots_txt(huge, max_bytes=1024)
        self.assertTrue(p_trunc.truncated)
        self.assertFalse(p_trunc.can_fetch("/a").allowed)

    def test_http_4xx_5xx_redirects_loops_and_ssrf_fail_closed(self) -> None:
        mode = {"behavior": "404"}

        class _RobotsHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                b = mode["behavior"]
                if b == "404":
                    self.send_response(404)
                    self.end_headers()
                elif b == "503":
                    self.send_response(503)
                    self.end_headers()
                elif b == "redir_ok":
                    if self.path == "/robots.txt":
                        self.send_response(302)
                        self.send_header("Location", "/real-robots.txt")
                        self.end_headers()
                    else:
                        body = b"User-agent: *\nDisallow: /secret\n"
                        self.send_response(200)
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                elif b == "redir_ssrf":
                    self.send_response(302)
                    self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                    self.end_headers()
                elif b == "redir_loop":
                    self.send_response(302)
                    self.send_header("Location", "/robots.txt")
                    self.end_headers()
                elif b == "redir_too_many":
                    step = 0 if self.path == "/robots.txt" else int(self.path.split("/")[-1])
                    self.send_response(302)
                    self.send_header("Location", f"/hop/{step + 1}")
                    self.end_headers()

        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _RobotsHandler)
        httpd.daemon_threads = True
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            resolver = lambda h, p, f=0, s=0: [  # noqa: E731
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
            ]

            def routed_factory(ip: str, p: int, fam: int, timeout: float) -> socket.socket:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(timeout)
                sock.connect(("127.0.0.1", port))
                return sock

            client = SafeHTTPClient(resolver=resolver, socket_factory=routed_factory)

            # 404 -> allow all per RFC 9309 §2.3.1.3
            mode["behavior"] = "404"
            r404 = fetch_and_parse_robots("http://example.com/", http_client=client)
            self.assertEqual(r404.parser.fetch_status, "allow_all_4xx")
            self.assertTrue(r404.parser.can_fetch("/any").allowed)

            # 503 -> fail closed per RFC 9309 §2.3.1.4
            mode["behavior"] = "503"
            r503 = fetch_and_parse_robots("http://example.com/", http_client=client)
            self.assertEqual(r503.parser.fetch_status, "fail_closed_5xx")
            ev503 = r503.parser.can_fetch("/any")
            self.assertFalse(ev503.allowed)
            self.assertEqual(ev503.crawlability, "unreachable")

            # Valid redirect -> parsed
            mode["behavior"] = "redir_ok"
            rok = fetch_and_parse_robots("http://example.com/", http_client=client)
            self.assertEqual(rok.redirect_count, 1)
            self.assertFalse(rok.parser.can_fetch("/secret").allowed)

            # SSRF redirect to metadata -> fail closed
            mode["behavior"] = "redir_ssrf"
            rssrf = fetch_and_parse_robots("http://example.com/", http_client=client)
            self.assertEqual(rssrf.parser.fetch_status, "fail_closed_network")
            self.assertFalse(rssrf.parser.can_fetch("/").allowed)

            # Redirect loop -> fail closed
            mode["behavior"] = "redir_loop"
            rloop = fetch_and_parse_robots("http://example.com/", http_client=client)
            self.assertEqual(rloop.parser.fetch_status, "fail_closed_network")
            self.assertFalse(rloop.parser.can_fetch("/").allowed)

            # >5 redirect hops -> fail closed
            mode["behavior"] = "redir_too_many"
            rmany = fetch_and_parse_robots("http://example.com/", http_client=client)
            self.assertEqual(rmany.parser.fetch_status, "fail_closed_network")
            self.assertFalse(rmany.parser.can_fetch("/").allowed)
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
