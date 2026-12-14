"""Deterministic tests for ExecutionBudget and SafeResponseCache."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.core.budgets import BudgetConfig, ExecutionBudget
from scripts.core.cache import SafeResponseCache, build_cache_key
from scripts.core.errors import BudgetExceededError, URLValidationError
from scripts.core.http_client import HTTPResponse


class _FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _sample_response(
    url: str = "https://example.com/page",
    *,
    status_code: int = 200,
    headers: tuple[tuple[str, str], ...] = (("Content-Type", "text/html"),),
    body: bytes = b"<html>ok</html>",
    truncated: bool = False,
) -> HTTPResponse:
    return HTTPResponse(
        requested_url=url,
        final_url=url,
        method="GET",
        status_code=status_code,
        reason="OK",
        headers=headers,
        body=body,
        redirect_history=(),
        pinned_ip="93.184.216.34",
        resolved_ips=("93.184.216.34",),
        elapsed_ms=12.5,
        truncated=truncated,
        bytes_read=len(body),
    )


class TestExecutionBudget(unittest.TestCase):
    def test_total_request_and_per_host_budgets_enforced(self) -> None:
        clock = _FakeClock()
        budget = ExecutionBudget(
            BudgetConfig(max_requests=3, max_requests_per_host=2),
            clock=clock,
            sleeper=clock.sleep,
        )
        budget.consume_request("a.example.com")
        budget.consume_request("a.example.com")
        with self.assertRaises(BudgetExceededError) as ctx:
            budget.consume_request("a.example.com")
        self.assertEqual(ctx.exception.budget_type, "requests_per_host")

        # Another host can use the 3rd total slot, then total budget is exhausted
        budget.consume_request("b.example.com")
        with self.assertRaises(BudgetExceededError) as ctx2:
            budget.consume_request("c.example.com")
        self.assertEqual(ctx2.exception.budget_type, "total_requests")

    def test_byte_redirect_time_and_pacing_budgets(self) -> None:
        clock = _FakeClock()
        budget = ExecutionBudget(
            BudgetConfig(
                max_requests=10,
                max_requests_per_host=10,
                max_redirects_per_request=2,
                max_total_bytes=100,
                max_execution_seconds=10.0,
                min_host_delay_seconds=1.5,
            ),
            clock=clock,
            sleeper=clock.sleep,
        )
        budget.consume_request("example.com")
        budget.consume_request("example.com")
        self.assertEqual(clock.sleeps, [1.5])

        budget.check_redirect_count(2)
        with self.assertRaises(BudgetExceededError) as ctx_redir:
            budget.check_redirect_count(3)
        self.assertEqual(ctx_redir.exception.budget_type, "redirects_per_request")

        budget.consume_bytes(60)
        budget.consume_bytes(40)
        with self.assertRaises(BudgetExceededError) as ctx_bytes:
            budget.consume_bytes(1)
        self.assertEqual(ctx_bytes.exception.budget_type, "total_bytes")

        clock.now += 11.0
        with self.assertRaises(BudgetExceededError) as ctx_time:
            budget.check_time_remaining()
        self.assertEqual(ctx_time.exception.budget_type, "execution_time")


class TestSafeResponseCache(unittest.TestCase):
    def test_ttl_expiration_and_lru_eviction(self) -> None:
        clock = _FakeClock()
        cache = SafeResponseCache(
            default_ttl_seconds=60.0,
            max_entries=2,
            max_total_bytes=1024,
            clock=clock,
        )
        r1 = _sample_response("https://example.com/1", body=b"one")
        r2 = _sample_response("https://example.com/2", body=b"two")
        r3 = _sample_response("https://example.com/3", body=b"three")

        self.assertTrue(cache.put("GET", "https://example.com/1", r1))
        self.assertTrue(cache.put("GET", "https://example.com/2", r2))

        # Touch /1 so /2 becomes LRU
        hit1 = cache.get("GET", "https://example.com/1")
        self.assertIsNotNone(hit1)
        assert hit1 is not None
        self.assertTrue(hit1.from_cache)

        # Adding /3 evicts /2 deterministically
        self.assertTrue(cache.put("GET", "https://example.com/3", r3))
        self.assertIsNone(cache.get("GET", "https://example.com/2"))
        self.assertIsNotNone(cache.get("GET", "https://example.com/1"))
        self.assertIsNotNone(cache.get("GET", "https://example.com/3"))

        # Advance clock past TTL -> expires
        clock.now += 61.0
        self.assertIsNone(cache.get("GET", "https://example.com/1"))

    def test_origin_isolation_and_method_separation(self) -> None:
        k1, o1 = build_cache_key("GET", "https://a.example.com/page")
        k2, o2 = build_cache_key("GET", "https://b.example.com/page")
        k3, _ = build_cache_key("HEAD", "https://a.example.com/page")
        k4, _ = build_cache_key("GET", "http://a.example.com/page")
        self.assertNotEqual(k1, k2)
        self.assertNotEqual(o1, o2)
        self.assertNotEqual(k1, k3)
        self.assertNotEqual(k1, k4)

        # Credentials in URL rejected at key derivation
        with self.assertRaises(URLValidationError) as ctx:
            build_cache_key("GET", "https://user:pass@a.example.com/page")
        self.assertEqual(ctx.exception.reason, "credentials_in_url")

    def test_credentials_and_non_cacheable_responses_excluded(self) -> None:
        cache = SafeResponseCache()
        resp = _sample_response("https://example.com/private")

        # Authenticated request headers never cached or retrieved
        self.assertFalse(
            cache.put(
                "GET",
                "https://example.com/private",
                resp,
                request_headers={"Authorization": "Bearer secret_token_123"},
            )
        )
        # Response with Set-Cookie never cached
        resp_cookie = _sample_response(
            "https://example.com/login",
            headers=(("Set-Cookie", "sid=abc123; HttpOnly"),),
        )
        self.assertFalse(cache.put("GET", "https://example.com/login", resp_cookie))

        # Cache-Control: no-store / private never cached
        resp_nostore = _sample_response(
            "https://example.com/ns",
            headers=(("Cache-Control", "no-store"),),
        )
        self.assertFalse(cache.put("GET", "https://example.com/ns", resp_nostore))

        # 5xx error responses never cached
        resp_500 = _sample_response("https://example.com/err", status_code=500)
        self.assertFalse(cache.put("GET", "https://example.com/err", resp_500))

        # Truncated responses never cached
        resp_trunc = _sample_response("https://example.com/trunc", truncated=True)
        self.assertFalse(cache.put("GET", "https://example.com/trunc", resp_trunc))

    def test_malformed_disk_cache_entries_handled_safely(self) -> None:
        cache = SafeResponseCache()
        url = "https://example.com/doc"
        resp = _sample_response(url, body=b"hello")
        self.assertTrue(cache.put("GET", url, resp))

        with tempfile.TemporaryDirectory() as tmp:
            good_file = Path(tmp) / "good.json"
            self.assertTrue(cache.save_entry_to_file("GET", url, good_file))

            # Reload into fresh cache
            cache2 = SafeResponseCache()
            loaded = cache2.load_entry_from_file("GET", url, good_file)
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded.body, b"hello")

            # Cross-origin reload attempt must fail cleanly
            self.assertIsNone(cache2.load_entry_from_file("GET", "https://other.example.com/doc", good_file))

            # Corrupted JSON / invalid base64 / tampered status handled safely as cache miss
            bad_file = Path(tmp) / "bad.json"
            bad_file.write_text("{not-valid-json", encoding="utf-8")
            self.assertIsNone(cache2.load_entry_from_file("GET", url, bad_file))

            tampered = Path(tmp) / "tampered.json"
            tampered.write_text('{"cache_format_version": "1", "key": "wrong"}', encoding="utf-8")
            self.assertIsNone(cache2.load_entry_from_file("GET", url, tampered))


if __name__ == "__main__":
    unittest.main()
