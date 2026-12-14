"""Adversarial unit tests for URL validation, IP classification, and SSRF defense."""

from __future__ import annotations

import socket
import unittest

from scripts.core.errors import URLValidationError
from scripts.core.url_safety import (
    classify_ip_address,
    is_same_origin,
    validate_redirect_target,
    validate_url,
    validate_url_syntax,
)


def _make_resolver(mapping: dict[str, list[tuple[int, str]]]):
    def _resolver(host: str, port: int, family: int = 0, socktype: int = 0):
        if host not in mapping:
            raise socket.gaierror(f"Name not resolved: {host}")
        results = []
        for fam, ip in mapping[host]:
            if fam == socket.AF_INET6:
                sockaddr = (ip, port, 0, 0)
            else:
                sockaddr = (ip, port)
            results.append((fam, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr))
        return results

    return _resolver


class TestURLSyntaxValidation(unittest.TestCase):
    def test_valid_http_and_https_urls_and_fragment_stripping(self) -> None:
        parsed = validate_url_syntax("HTTPS://Example.COM:443/path/page?a=1#section-2")
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.hostname, "example.com")
        self.assertEqual(parsed.port, 443)
        self.assertEqual(parsed.host_header, "example.com")
        self.assertEqual(parsed.request_target, "/path/page?a=1")
        self.assertNotIn("#section-2", parsed.normalized_url)
        self.assertNotIn("#section-2", parsed.request_target)

    def test_non_default_port_preserved_in_host_header(self) -> None:
        parsed = validate_url_syntax("https://example.com:8443/api")
        self.assertEqual(parsed.port, 8443)
        self.assertEqual(parsed.host_header, "example.com:8443")
        self.assertEqual(parsed.origin, "https://example.com:8443")

    def test_idna_hostname_normalized_safely(self) -> None:
        parsed = validate_url_syntax("https://münchen.de/über")
        self.assertEqual(parsed.hostname, "xn--mnchen-3ya.de")
        self.assertEqual(parsed.host_header, "xn--mnchen-3ya.de")

    def test_unsupported_schemes_rejected(self) -> None:
        for bad_url in (
            "file:///etc/passwd",
            "ftp://example.com/a",
            "gopher://127.0.0.1:70/",
            "javascript:alert(1)",
            "dict://127.0.0.1:11211/stat",
        ):
            with self.subTest(url=bad_url):
                with self.assertRaises(URLValidationError) as ctx:
                    validate_url_syntax(bad_url)
                self.assertEqual(ctx.exception.reason, "disallowed_scheme")

    def test_embedded_credentials_rejected(self) -> None:
        for bad_url in (
            "http://user:pass@example.com/",
            "https://token@example.com/",
            "http://@example.com/",
        ):
            with self.subTest(url=bad_url):
                with self.assertRaises(URLValidationError) as ctx:
                    validate_url_syntax(bad_url)
                self.assertEqual(ctx.exception.reason, "credentials_in_url")

    def test_malformed_ports_rejected(self) -> None:
        for bad_url in (
            "http://example.com:/",
            "http://example.com:0/",
            "http://example.com:65536/",
            "http://example.com:080/",
            "http://example.com:abc/",
            "http://example.com:+80/",
        ):
            with self.subTest(url=bad_url):
                with self.assertRaises(URLValidationError) as ctx:
                    validate_url_syntax(bad_url)
                self.assertEqual(ctx.exception.reason, "invalid_port")

    def test_ambiguous_numeric_ip_formats_rejected(self) -> None:
        for bad_url in (
            "http://2130706433/",
            "http://0177.0.0.1/",
            "http://0x7f.0.0.1/",
            "http://0x7f000001/",
            "http://127.1/",
            "http://127.0.1/",
            "http://010.0.0.1/",
            "http://999.999.999.999/",
        ):
            with self.subTest(url=bad_url):
                with self.assertRaises(URLValidationError) as ctx:
                    validate_url_syntax(bad_url)
                self.assertEqual(ctx.exception.reason, "invalid_ip_format")

    def test_control_characters_and_malformed_hostnames_rejected(self) -> None:
        for bad_url, expected_reason in (
            ("http://example.com/\r\nX-Injected: 1", "control_characters"),
            ("http://example.com/a\tb", "control_characters"),
            ("http://example.com/a b", "control_characters"),
            ("http://example.com/\x00", "control_characters"),
            ("http://evil.com\\@127.0.0.1/", "invalid_hostname"),
            ("http://.example.com/", "invalid_hostname"),
            ("http://example..com/", "invalid_hostname"),
            ("http://-example.com/", "invalid_hostname"),
            ("http://example%2ecom/", "invalid_hostname"),
            ("http://[::1%eth0]/", "invalid_hostname"),
            ("http://[::1/", "invalid_hostname"),
        ):
            with self.subTest(url=bad_url):
                with self.assertRaises(URLValidationError) as ctx:
                    validate_url_syntax(bad_url)
                self.assertEqual(ctx.exception.reason, expected_reason)


class TestIPAddressClassification(unittest.TestCase):
    def test_public_ipv4_and_ipv6_allowed(self) -> None:
        for ip_str, expected_ver in (
            ("93.184.216.34", 4),
            ("1.1.1.1", 4),
            ("2606:2800:220:1:248:1893:25c8:1946", 6),
            ("2606:4700:4700::1111", 6),
        ):
            with self.subTest(ip=ip_str):
                res = classify_ip_address(ip_str)
                self.assertTrue(res.is_public)
                self.assertEqual(res.ip_version, expected_ver)
                self.assertEqual(res.category, "public")

    def test_ipv4_special_and_non_public_ranges_blocked(self) -> None:
        cases = [
            ("127.0.0.1", "loopback"),
            ("10.0.0.1", "private"),
            ("172.16.5.4", "private"),
            ("192.168.1.10", "private"),
            ("169.254.1.1", "link_local"),
            ("169.254.169.254", "metadata"),
            ("169.254.170.2", "metadata"),
            ("100.100.100.200", "metadata"),
            ("100.64.0.1", "cgnat"),
            ("0.0.0.0", "unspecified"),
            ("224.0.0.1", "multicast"),
            ("240.0.0.1", "reserved"),
            ("255.255.255.255", "reserved"),
            ("192.0.2.1", "documentation"),
            ("198.51.100.1", "documentation"),
            ("203.0.113.1", "documentation"),
            ("198.18.0.1", "benchmarking"),
            ("192.0.0.1", "ietf_protocol"),
            ("192.88.99.1", "6to4_relay"),
        ]
        for ip_str, expected_cat in cases:
            with self.subTest(ip=ip_str):
                res = classify_ip_address(ip_str)
                self.assertFalse(res.is_public)
                self.assertEqual(res.category, expected_cat)

    def test_ipv6_special_transition_and_mapped_ranges_blocked(self) -> None:
        cases = [
            ("::1", "loopback"),
            ("::", "unspecified"),
            ("fc00::1", "private"),
            ("fd12:3456::1", "private"),
            ("fd00:ec2::254", "metadata"),
            ("fe80::1", "link_local"),
            ("ff02::1", "multicast"),
            ("2001:db8::1", "documentation"),
            ("3fff::1", "documentation"),
            ("2001:2::1", "benchmarking"),
            ("64:ff9b::93.184.216.34", "nat64"),
            ("2002:5db8:d822::1", "6to4"),
            ("2001:0000:4136:e378:8000:63bf:3fff:fdd2", "teredo"),
            ("2001:20::1", "orchid"),
            ("100::1", "discard"),
            ("::ffff:127.0.0.1", "loopback"),
            ("::ffff:10.0.0.1", "private"),
            ("::ffff:169.254.169.254", "metadata"),
            ("::127.0.0.1", "ipv4_compatible_deprecated"),
        ]
        for ip_str, expected_cat in cases:
            with self.subTest(ip=ip_str):
                res = classify_ip_address(ip_str)
                self.assertFalse(res.is_public)
                self.assertEqual(res.category, expected_cat)

    def test_ipv4_mapped_public_ipv6_normalizes_to_ipv4(self) -> None:
        res = classify_ip_address("::ffff:93.184.216.34")
        self.assertTrue(res.is_public)
        self.assertEqual(res.ip_version, 4)
        self.assertEqual(res.address, "93.184.216.34")


class TestDNSResolutionAndRedirects(unittest.TestCase):
    def test_mixed_public_and_private_dns_answers_rejected(self) -> None:
        resolver = _make_resolver(
            {
                "mixed.example.com": [
                    (socket.AF_INET, "93.184.216.34"),
                    (socket.AF_INET, "10.0.0.5"),
                ]
            }
        )
        with self.assertRaises(URLValidationError) as ctx:
            validate_url("https://mixed.example.com/", resolver=resolver)
        self.assertEqual(ctx.exception.reason, "non_public_ip")

    def test_multiple_public_dns_answers_accepted_and_pinned(self) -> None:
        resolver = _make_resolver(
            {
                "dual.example.com": [
                    (socket.AF_INET, "93.184.216.34"),
                    (socket.AF_INET6, "2606:2800:220:1:248:1893:25c8:1946"),
                ]
            }
        )
        validated = validate_url("https://dual.example.com/page", resolver=resolver)
        self.assertEqual(validated.pinned_ip, "93.184.216.34")
        self.assertEqual(
            validated.resolved_ips,
            ("93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"),
        )
        self.assertEqual(validated.ip_family, socket.AF_INET)

    def test_dns_failure_and_empty_answer_rejected(self) -> None:
        with self.assertRaises(URLValidationError) as ctx:
            validate_url("https://nonexistent.example.com/", resolver=_make_resolver({}))
        self.assertEqual(ctx.exception.reason, "dns_resolution_failed")

        empty_resolver = _make_resolver({"empty.example.com": []})
        with self.assertRaises(URLValidationError) as ctx2:
            validate_url("https://empty.example.com/", resolver=empty_resolver)
        self.assertEqual(ctx2.exception.reason, "empty_dns_result")

    def test_redirect_revalidation_and_downgrade_protection(self) -> None:
        resolver = _make_resolver(
            {
                "public.example.com": [(socket.AF_INET, "93.184.216.34")],
                "other.example.com": [(socket.AF_INET, "1.1.1.1")],
            }
        )
        start = validate_url("https://public.example.com/start", resolver=resolver)

        # Relative redirect stays on same origin
        rel = validate_redirect_target(start, "../next?x=1", resolver=resolver)
        self.assertEqual(rel.normalized_url, "https://public.example.com/next?x=1")
        self.assertTrue(is_same_origin(start, rel))

        # Cross-origin HTTPS redirect allowed
        cross = validate_redirect_target(start, "https://other.example.com/dest", resolver=resolver)
        self.assertFalse(is_same_origin(start, cross))
        self.assertEqual(cross.pinned_ip, "1.1.1.1")

        # HTTPS -> HTTP downgrade blocked by default
        with self.assertRaises(URLValidationError) as ctx:
            validate_redirect_target(start, "http://other.example.com/insecure", resolver=resolver)
        self.assertEqual(ctx.exception.reason, "https_downgrade_blocked")

        # Redirect to metadata blocked
        with self.assertRaises(URLValidationError) as ctx2:
            validate_redirect_target(start, "http://169.254.169.254/latest/meta-data/", resolver=resolver)
        self.assertEqual(ctx2.exception.reason, "metadata_blocked")

        # Redirect to IPv6 loopback blocked
        with self.assertRaises(URLValidationError) as ctx3:
            validate_redirect_target(start, "https://[::1]/secret", resolver=resolver)
        self.assertEqual(ctx3.exception.reason, "non_public_ip")

        # Malformed Location header blocked
        with self.assertRaises(URLValidationError) as ctx4:
            validate_redirect_target(start, "https://other.example.com/\r\nX-Evil: 1", resolver=resolver)
        self.assertEqual(ctx4.exception.reason, "malformed_redirect_location")


if __name__ == "__main__":
    unittest.main()
