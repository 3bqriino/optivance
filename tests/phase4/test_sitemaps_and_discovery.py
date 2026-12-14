"""Tests for XML sitemap security (XXE, gzip bombs, limits), sitemap indexes, and URL discovery."""

from __future__ import annotations

import gzip
import unittest

from scripts.discovery.sitemap_parser import (
    SitemapSecurityError,
    parse_sitemap_bytes,
)
from scripts.discovery.url_discovery import URLInventoryBuilder, normalize_url


class TestSitemapSecurityAndParsing(unittest.TestCase):
    def test_standard_xml_sitemap_with_hreflang_and_lastmod(self) -> None:
        xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>\n'
            b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            b'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
            b"  <url>\n"
            b"    <loc>https://example.com/en/</loc>\n"
            b"    <lastmod>2026-12-01</lastmod>\n"
            b'    <xhtml:link rel="alternate" hreflang="en" href="https://example.com/en/"/>\n'
            b'    <xhtml:link rel="alternate" hreflang="fr" href="https://example.com/fr/"/>\n'
            b"  </url>\n"
            b"  <url><loc>file:///etc/passwd</loc></url>\n"
            b"</urlset>\n"
        )
        res = parse_sitemap_bytes(xml)
        self.assertEqual(res.kind, "urlset")
        self.assertEqual(len(res.urls), 1)
        self.assertEqual(res.urls[0].loc, "https://example.com/en/")
        self.assertEqual(res.urls[0].lastmod, "2026-12-01")
        self.assertEqual(len(res.urls[0].hreflang_alternates), 2)
        self.assertIn("file:///etc/passwd", res.invalid_urls)

    def test_sitemap_index_and_url_limit_truncation(self) -> None:
        idx_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            b"<sitemap><loc>https://example.com/sm-1.xml</loc><lastmod>2026-12-01</lastmod></sitemap>"
            b"<sitemap><loc>https://example.com/sm-2.xml</loc></sitemap>"
            b"</sitemapindex>"
        )
        res = parse_sitemap_bytes(idx_xml, max_urls=1)
        self.assertEqual(res.kind, "sitemapindex")
        self.assertEqual(len(res.child_sitemaps), 1)
        self.assertTrue(res.truncated_url_limit)

    def test_xxe_and_billion_laughs_entity_expansion_rejected(self) -> None:
        xxe = (
            b'<?xml version="1.0"?>'
            b'<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
            b"<urlset><url><loc>https://example.com/&xxe;</loc></url></urlset>"
        )
        with self.assertRaises(SitemapSecurityError) as ctx:
            parse_sitemap_bytes(xxe)
        self.assertEqual(ctx.exception.reason, "xml_doctype_or_entity_forbidden")

        billion_laughs = (
            b'<?xml version="1.0"?>'
            b'<!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;">]>'
            b"<urlset><url><loc>https://example.com/&lol2;</loc></url></urlset>"
        )
        with self.assertRaises(SitemapSecurityError) as ctx2:
            parse_sitemap_bytes(billion_laughs)
        self.assertEqual(ctx2.exception.reason, "xml_doctype_or_entity_forbidden")

        # UTF-16 encoded XXE attempt must also be rejected
        utf16_xxe = (
            '<?xml version="1.0" encoding="UTF-16"?>'
            '<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
            "<urlset><url><loc>https://example.com/&xxe;</loc></url></urlset>"
        ).encode("utf-16")
        with self.assertRaises(SitemapSecurityError) as ctx3:
            parse_sitemap_bytes(utf16_xxe)
        self.assertEqual(ctx3.exception.reason, "xml_doctype_or_entity_forbidden")

    def test_safe_gzip_sitemap_and_gzip_bomb_blocked(self) -> None:
        valid_xml = (
            b'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            b"<url><loc>https://example.com/gz-page</loc></url></urlset>"
        )
        gz_valid = gzip.compress(valid_xml)
        res = parse_sitemap_bytes(gz_valid, max_bytes=10_000)
        self.assertEqual(res.kind, "urlset")
        self.assertEqual(res.urls[0].loc, "https://example.com/gz-page")

        # Synthetic gzip bomb (highly compressible zeros exceeding max_bytes=2048)
        gz_bomb = gzip.compress(b"0" * 200_000)
        self.assertLess(len(gz_bomb), 2048)
        with self.assertRaises(SitemapSecurityError) as ctx:
            parse_sitemap_bytes(gz_bomb, max_bytes=2048)
        self.assertEqual(ctx.exception.reason, "gzip_bomb_or_oversized")

    def test_malformed_xml_and_oversized_input(self) -> None:
        res = parse_sitemap_bytes(b"<urlset><unclosed>")
        self.assertEqual(res.kind, "invalid")
        self.assertIsNotNone(res.error)

        with self.assertRaises(SitemapSecurityError) as ctx:
            parse_sitemap_bytes(b"A" * 5000, max_bytes=1024)
        self.assertEqual(ctx.exception.reason, "sitemap_too_large")


class TestURLNormalizationAndDeduplication(unittest.TestCase):
    def test_preserves_page_identity_params_strips_tracking_and_deduplicates(self) -> None:
        u1 = normalize_url("HTTPS://Example.COM:443/products?b=2&utm_source=email&id=42#top")
        u2 = normalize_url("https://example.com/products?id=42&b=2&fbclid=xyz")
        self.assertEqual(u1, "https://example.com/products?b=2&id=42")
        self.assertEqual(u1, u2)

        builder = URLInventoryBuilder()
        builder.add(u1, source="seed")
        builder.add(u2, source="sitemap")
        self.assertEqual(len(builder), 1)
        item = builder.get(u1)
        self.assertIsNotNone(item)
        assert item is not None
        self.assertEqual(item.discovery_sources, ["seed", "sitemap"])


if __name__ == "__main__":
    unittest.main()
