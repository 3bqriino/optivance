"""Adversarial socket-level tests for SafeHTTPClient, DNS pinning, proxy isolation, and redirects."""

from __future__ import annotations

import http.server
import os
import socket
import ssl
import threading
import time
import unittest
from typing import Any
from unittest import mock

from scripts.core.budgets import BudgetConfig, ExecutionBudget
from scripts.core.errors import BudgetExceededError, HttpClientError, URLValidationError
from scripts.core.http_client import SafeHTTPClient, _PinnedHTTPSConnection
from scripts.core.url_safety import validate_url


class _LocalTestServer:
    """Ephemeral local TCP HTTP/1.1 test server with programmable route behavior."""

    def __init__(self, handler_cls: type[http.server.BaseHTTPRequestHandler]) -> None:
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self.httpd.daemon_threads = True
        self.port: int = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2.0)


class _RawTCPServer:
    """Ephemeral raw TCP server for malformed HTTP, lying Content-Length, truncation, and timeouts."""

    def __init__(self, responder: Any) -> None:
        self._responder = responder
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self.port: int = self._sock.getsockname()[1]
        self._sock.listen(5)
        self._sock.settimeout(0.2)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                conn.settimeout(1.0)
                try:
                    conn.recv(4096)
                except OSError:
                    pass
                self._responder(conn)
            except OSError:
                pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass

    def close(self) -> None:
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass
        self._thread.join(timeout=2.0)


def _make_routed_socket_factory(
    expected_routes: dict[tuple[str, int], int],
    recorded_connections: list[tuple[str, int, int]],
    created_sockets: list[socket.socket] | None = None,
):
    """Verify exact pinned_ip passed by _PinnedHTTPConnection, then connect to local test port."""

    def _factory(pinned_ip: str, port: int, ip_family: int, timeout: float) -> socket.socket:
        recorded_connections.append((pinned_ip, port, ip_family))
        if (pinned_ip, port) not in expected_routes:
            raise AssertionError(f"Unexpected pinned connection target: {(pinned_ip, port)}")
        local_port = expected_routes[(pinned_ip, port)]
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        sock.connect(("127.0.0.1", local_port))
        if created_sockets is not None:
            created_sockets.append(sock)
        return sock

    return _factory


class _MultiRouteHandler(http.server.BaseHTTPRequestHandler):
    observed_requests: list[dict[str, Any]] = []

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _record(self) -> None:
        self.__class__.observed_requests.append(
            {
                "method": self.command,
                "path": self.path,
                "host": self.headers.get("Host"),
                "authorization": self.headers.get("Authorization"),
                "cookie": self.headers.get("Cookie"),
                "accept_encoding": self.headers.get("Accept-Encoding"),
            }
        )

    def do_HEAD(self) -> None:  # noqa: N802
        self._record()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", "11")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        self._record()
        if self.path == "/ok":
            body = b"hello world"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Set-Cookie", "sid=secret_cookie_val")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/not-found":
            body = b"missing"
            self.send_response(404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/server-error":
            body = b"boom"
            self.send_response(503)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/redir-relative":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
        elif self.path == "/redir-cross-origin":
            self.send_response(301)
            self.send_header("Location", "http://other.example.com/ok")
            self.end_headers()
        elif self.path == "/redir-metadata":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
            self.end_headers()
        elif self.path == "/redir-private":
            self.send_response(302)
            self.send_header("Location", "http://10.0.0.5/internal")
            self.end_headers()
        elif self.path == "/redir-ipv6-loopback":
            self.send_response(302)
            self.send_header("Location", "http://[::1]/admin")
            self.end_headers()
        elif self.path == "/redir-loop-a":
            self.send_response(302)
            self.send_header("Location", "/redir-loop-b")
            self.end_headers()
        elif self.path == "/redir-loop-b":
            self.send_response(302)
            self.send_header("Location", "/redir-loop-a")
            self.end_headers()
        elif self.path.startswith("/hop/"):
            idx = int(self.path.split("/")[-1])
            self.send_response(302)
            self.send_header("Location", f"/hop/{idx + 1}")
            self.end_headers()
        elif self.path == "/redir-missing-location":
            self.send_response(302)
            self.end_headers()
        elif self.path == "/large":
            body = b"A" * 2048
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/slow":
            time.sleep(0.4)
            body = b"slow"
            try:
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass
        else:
            self.send_response(404)
            self.end_headers()


class TestSafeHTTPClientAndSSRFDefense(unittest.TestCase):
    def setUp(self) -> None:
        _MultiRouteHandler.observed_requests = []
        self.server = _LocalTestServer(_MultiRouteHandler)

    def tearDown(self) -> None:
        self.server.close()

    def test_dns_rebinding_defeated_by_socket_level_pinning(self) -> None:
        """REBIND-001: Resolver returns public IP first, metadata IP second.
        Verify socket connects strictly to 93.184.216.34, Host header is rebind.test.invalid,
        and socket.getaddrinfo is NEVER called during connection establishment.
        """
        call_count = 0

        def rebinding_resolver(host: str, port: int, family: int = 0, socktype: int = 0):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", port))]
            return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("169.254.169.254", port))]

        recorded: list[tuple[str, int, int]] = []
        created_socks: list[socket.socket] = []
        client = SafeHTTPClient(
            resolver=rebinding_resolver,
            socket_factory=_make_routed_socket_factory(
                {("93.184.216.34", 80): self.server.port},
                recorded,
                created_socks,
            ),
        )

        # Patch global socket.getaddrinfo to fail immediately if ANY unpinned lookup happens
        with mock.patch("socket.getaddrinfo", side_effect=AssertionError("Uncontrolled DNS lookup!")):
            resp = client.get("http://rebind.test.invalid/ok")

        self.assertEqual(call_count, 1, "DNS resolver must only be called once per hop")
        self.assertEqual(recorded, [("93.184.216.34", 80, socket.AF_INET)])
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.body, b"hello world")
        self.assertEqual(resp.pinned_ip, "93.184.216.34")
        self.assertEqual(_MultiRouteHandler.observed_requests[-1]["host"], "rebind.test.invalid")
        self.assertEqual(_MultiRouteHandler.observed_requests[-1]["accept_encoding"], "identity")

        # Sensitive response header redacted in safe metadata
        meta = resp.to_safe_metadata()
        self.assertIn(["Set-Cookie", "[REDACTED]"], meta["headers"])

        # Socket cleaned up deterministically
        self.assertEqual(len(created_socks), 1)
        self.assertEqual(created_socks[0].fileno(), -1)

    def test_proxy_environment_variables_completely_ignored(self) -> None:
        """Ambient HTTP_PROXY/HTTPS_PROXY/ALL_PROXY/NO_PROXY (upper & lower) must not redirect traffic."""
        proxy_env = {
            "HTTP_PROXY": "http://127.0.0.1:1",
            "HTTPS_PROXY": "http://127.0.0.1:1",
            "ALL_PROXY": "http://10.0.0.1:8080",
            "NO_PROXY": "",
            "http_proxy": "http://127.0.0.1:1",
            "https_proxy": "http://127.0.0.1:1",
            "all_proxy": "http://192.168.1.1:8080",
            "no_proxy": "",
        }
        recorded: list[tuple[str, int, int]] = []
        resolver = lambda h, p, f=0, s=0: [  # noqa: E731
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
        ]
        client = SafeHTTPClient(
            resolver=resolver,
            socket_factory=_make_routed_socket_factory(
                {("93.184.216.34", 80): self.server.port},
                recorded,
            ),
        )
        with mock.patch.dict(os.environ, proxy_env, clear=False):
            resp = client.get("http://public.example.com/ok")

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(recorded, [("93.184.216.34", 80, socket.AF_INET)])

    def test_local_targets_real_socket_and_never_applies_to_redirects(self) -> None:
        """Use the real _default_open_pinned_socket with OPTIVANCE_LOCAL_TARGETS;
        verify top-level succeeds and redirect to loopback/metadata is blocked.
        """
        client = SafeHTTPClient(
            allow_local_targets=True,
            local_targets_env=f"127.0.0.1:{self.server.port}",
        )
        resp = client.get(f"http://127.0.0.1:{self.server.port}/ok")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.body, b"hello world")

        # HEAD request works cleanly
        head_resp = client.head(f"http://127.0.0.1:{self.server.port}/ok")
        self.assertEqual(head_resp.status_code, 200)
        self.assertEqual(head_resp.body, b"")

        # 4xx and 5xx responses returned cleanly
        self.assertEqual(client.get(f"http://127.0.0.1:{self.server.port}/not-found").status_code, 404)
        self.assertEqual(client.get(f"http://127.0.0.1:{self.server.port}/server-error").status_code, 503)

        # Redirect from local target to same local target MUST be blocked (local override never applies to redirects)
        with self.assertRaises(URLValidationError) as ctx:
            client.get(f"http://127.0.0.1:{self.server.port}/redir-relative")
        self.assertEqual(ctx.exception.reason, "non_public_ip")

        # Disallowed HTTP method rejected
        with self.assertRaises(HttpClientError) as ctx_m:
            client.request("POST", f"http://127.0.0.1:{self.server.port}/ok")
        self.assertEqual(ctx_m.exception.reason, "disallowed_method")

    def test_redirects_cross_origin_credential_stripping_ssrf_and_loops(self) -> None:
        mapping = {
            "public.example.com": "93.184.216.34",
            "other.example.com": "1.1.1.1",
        }

        def resolver(host: str, port: int, family: int = 0, socktype: int = 0):
            return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (mapping[host], port))]

        recorded: list[tuple[str, int, int]] = []
        client = SafeHTTPClient(
            max_redirects=3,
            resolver=resolver,
            socket_factory=_make_routed_socket_factory(
                {
                    ("93.184.216.34", 80): self.server.port,
                    ("1.1.1.1", 80): self.server.port,
                },
                recorded,
            ),
        )

        # Cross-origin redirect strips Authorization and Cookie
        resp = client.get(
            "http://public.example.com/redir-cross-origin",
            headers={"Authorization": "Bearer secret_123", "Cookie": "sid=abc"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.final_url, "http://other.example.com/ok")
        self.assertEqual(len(resp.redirect_history), 1)
        self.assertEqual(_MultiRouteHandler.observed_requests[0]["authorization"], "Bearer secret_123")
        self.assertIsNone(_MultiRouteHandler.observed_requests[1]["authorization"])
        self.assertIsNone(_MultiRouteHandler.observed_requests[1]["cookie"])

        # Redirect to metadata blocked before second socket connection
        before_count = len(recorded)
        with self.assertRaises(URLValidationError) as ctx_meta:
            client.get("http://public.example.com/redir-metadata")
        self.assertEqual(ctx_meta.exception.reason, "metadata_blocked")
        self.assertEqual(len(recorded), before_count + 1)

        # Redirect to private IPv4 blocked
        with self.assertRaises(URLValidationError) as ctx_priv:
            client.get("http://public.example.com/redir-private")
        self.assertEqual(ctx_priv.exception.reason, "non_public_ip")

        # Redirect to IPv6 loopback blocked
        with self.assertRaises(URLValidationError) as ctx_v6:
            client.get("http://public.example.com/redir-ipv6-loopback")
        self.assertEqual(ctx_v6.exception.reason, "non_public_ip")

        # Redirect loop terminated deterministically
        with self.assertRaises(HttpClientError) as ctx_loop:
            client.get("http://public.example.com/redir-loop-a")
        self.assertEqual(ctx_loop.exception.reason, "redirect_loop")

        # Max redirect count enforced
        with self.assertRaises(HttpClientError) as ctx_max:
            client.get("http://public.example.com/hop/1")
        self.assertEqual(ctx_max.exception.reason, "max_redirects_exceeded")

        # Missing Location header rejected
        with self.assertRaises(HttpClientError) as ctx_loc:
            client.get("http://public.example.com/redir-missing-location")
        self.assertEqual(ctx_loc.exception.reason, "missing_redirect_location")

    def test_tls_sni_certificate_verification_and_fail_closed_cleanup(self) -> None:
        """Verify _PinnedHTTPSConnection preserves original hostname SNI, requires cert verification,
        and closes sockets cleanly on invalid cert / hostname mismatch without fallback.
        """
        resolver = lambda h, p, f=0, s=0: [  # noqa: E731
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
        ]
        validated = validate_url("https://secure.example.com/page", resolver=resolver)

        # Default SSL context must enforce check_hostname and CERT_REQUIRED
        default_conn = _PinnedHTTPSConnection(validated, connect_timeout=1.0, read_timeout=1.0)
        self.assertTrue(default_conn._ssl_ctx.check_hostname)
        self.assertEqual(default_conn._ssl_ctx.verify_mode, ssl.CERT_REQUIRED)

        # Verify server_hostname passed to wrap_socket is 'secure.example.com' (NOT pinned IP),
        # and hostname mismatch / invalid cert raises tls_verification_failed & closes raw socket.
        seen_sni: list[str] = []
        created_socks: list[socket.socket] = []

        class _RejectingSSLContext:
            check_hostname = True
            verify_mode = ssl.CERT_REQUIRED

            def wrap_socket(self, sock: socket.socket, *, server_hostname: str):
                seen_sni.append(server_hostname)
                raise ssl.SSLCertVerificationError("hostname mismatch / untrusted cert")

        client = SafeHTTPClient(
            resolver=resolver,
            ssl_context=_RejectingSSLContext(),  # type: ignore[arg-type]
            socket_factory=_make_routed_socket_factory(
                {("93.184.216.34", 443): self.server.port},
                [],
                created_socks,
            ),
        )
        with self.assertRaises(HttpClientError) as ctx:
            client.get("https://secure.example.com/ok")
        self.assertEqual(ctx.exception.reason, "tls_verification_failed")
        self.assertEqual(seen_sni, ["secure.example.com"])
        self.assertEqual(len(created_socks), 1)
        self.assertEqual(created_socks[0].fileno(), -1, "Raw socket must close on TLS failure")

    def test_response_limits_truncation_timeouts_and_shared_budgets(self) -> None:
        resolver = lambda h, p, f=0, s=0: [  # noqa: E731
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
        ]
        factory = _make_routed_socket_factory({("93.184.216.34", 80): self.server.port}, [])

        # Oversized response rejected by default
        c_strict = SafeHTTPClient(max_response_bytes=512, resolver=resolver, socket_factory=factory)
        with self.assertRaises(HttpClientError) as ctx_big:
            c_strict.get("http://public.example.com/large")
        self.assertEqual(ctx_big.exception.reason, "response_too_large")

        # Truncation mode reads strictly up to limit and sets truncated=True
        c_trunc = SafeHTTPClient(
            max_response_bytes=512,
            truncate_on_limit=True,
            resolver=resolver,
            socket_factory=factory,
        )
        resp_trunc = c_trunc.get("http://public.example.com/large")
        self.assertTrue(resp_trunc.truncated)
        self.assertEqual(len(resp_trunc.body), 512)

        # Read timeout enforced on slow server
        c_timeout = SafeHTTPClient(
            connect_timeout=1.0,
            read_timeout=0.1,
            total_timeout=1.0,
            resolver=resolver,
            socket_factory=factory,
        )
        with self.assertRaises(HttpClientError) as ctx_to:
            c_timeout.get("http://public.example.com/slow")
        self.assertEqual(ctx_to.exception.reason, "timeout")

        # Shared budget cannot be bypassed across multiple client instances or redirects
        shared_budget = ExecutionBudget(BudgetConfig(max_requests=2, max_requests_per_host=2))
        c1 = SafeHTTPClient(budget=shared_budget, resolver=resolver, socket_factory=factory)
        c2 = SafeHTTPClient(budget=shared_budget, resolver=resolver, socket_factory=factory)
        # /redir-relative consumes 2 requests (initial + 1 redirect hop)
        resp_redir = c1.get("http://public.example.com/redir-relative")
        self.assertEqual(resp_redir.status_code, 200)
        # Second client sharing same budget is now immediately blocked
        with self.assertRaises(BudgetExceededError) as ctx_b:
            c2.get("http://public.example.com/ok")
        self.assertEqual(ctx_b.exception.budget_type, "total_requests")

    def test_raw_tcp_edge_cases_chunked_missing_cl_lying_cl_malformed_and_close(self) -> None:
        """Test chunked encoding, missing Content-Length, lying Content-Length, malformed headers,
        and unexpected connection closure against raw TCP servers.
        """
        # 1. Chunked response exceeding max_response_bytes (no Content-Length)
        def send_chunked_large(conn: socket.socket) -> None:
            chunk = b"B" * 300
            payload = (
                b"HTTP/1.1 200 OK\r\n"
                b"Transfer-Encoding: chunked\r\n\r\n"
                + f"{len(chunk):x}\r\n".encode("ascii")
                + chunk
                + b"\r\n0\r\n\r\n"
            )
            conn.sendall(payload)

        srv_chunk = _RawTCPServer(send_chunked_large)
        try:
            c_ok = SafeHTTPClient(
                max_response_bytes=1024,
                allow_local_targets=True,
                local_targets_env=f"127.0.0.1:{srv_chunk.port}",
            )
            self.assertEqual(len(c_ok.get(f"http://127.0.0.1:{srv_chunk.port}/").body), 300)

            c_small = SafeHTTPClient(
                max_response_bytes=100,
                allow_local_targets=True,
                local_targets_env=f"127.0.0.1:{srv_chunk.port}",
            )
            with self.assertRaises(HttpClientError) as ctx:
                c_small.get(f"http://127.0.0.1:{srv_chunk.port}/")
            self.assertEqual(ctx.exception.reason, "response_too_large")
        finally:
            srv_chunk.close()

        # 2. Missing Content-Length (EOF-delimited)
        def send_no_cl(conn: socket.socket) -> None:
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\neof-body")

        srv_nocl = _RawTCPServer(send_no_cl)
        try:
            c = SafeHTTPClient(
                allow_local_targets=True,
                local_targets_env=f"127.0.0.1:{srv_nocl.port}",
            )
            self.assertEqual(c.get(f"http://127.0.0.1:{srv_nocl.port}/").body, b"eof-body")
        finally:
            srv_nocl.close()

        # 3. Malformed Content-Length header
        def send_bad_cl(conn: socket.socket) -> None:
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: not-a-number\r\n\r\nhi")

        srv_badcl = _RawTCPServer(send_bad_cl)
        try:
            c = SafeHTTPClient(
                allow_local_targets=True,
                local_targets_env=f"127.0.0.1:{srv_badcl.port}",
            )
            with self.assertRaises(HttpClientError) as ctx:
                c.get(f"http://127.0.0.1:{srv_badcl.port}/")
            self.assertIn(ctx.exception.reason, ("malformed_headers", "malformed_response"))
        finally:
            srv_badcl.close()

        # 4. Unexpected immediate connection closure
        def close_immediately(conn: socket.socket) -> None:
            return

        srv_close = _RawTCPServer(close_immediately)
        try:
            c = SafeHTTPClient(
                allow_local_targets=True,
                local_targets_env=f"127.0.0.1:{srv_close.port}",
            )
            with self.assertRaises(HttpClientError) as ctx:
                c.get(f"http://127.0.0.1:{srv_close.port}/")
            self.assertEqual(ctx.exception.reason, "connection_closed")
        finally:
            srv_close.close()

        # 5. Malformed HTTP status line
        def send_garbage(conn: socket.socket) -> None:
            conn.sendall(b"NOT_HTTP_AT_ALL\r\n\r\n")

        srv_garbage = _RawTCPServer(send_garbage)
        try:
            c = SafeHTTPClient(
                allow_local_targets=True,
                local_targets_env=f"127.0.0.1:{srv_garbage.port}",
            )
            with self.assertRaises(HttpClientError) as ctx:
                c.get(f"http://127.0.0.1:{srv_garbage.port}/")
            self.assertEqual(ctx.exception.reason, "malformed_response")
        finally:
            srv_garbage.close()

        # 6. Incorrect Content-Length (server declares 100 bytes but closes after 5 bytes)
        def send_short_body(conn: socket.socket) -> None:
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nshort")

        srv_short = _RawTCPServer(send_short_body)
        try:
            c = SafeHTTPClient(
                allow_local_targets=True,
                local_targets_env=f"127.0.0.1:{srv_short.port}",
            )
            with self.assertRaises(HttpClientError) as ctx:
                c.get(f"http://127.0.0.1:{srv_short.port}/")
            self.assertEqual(ctx.exception.reason, "incomplete_read")
        finally:
            srv_short.close()

    def test_connect_timeout_and_total_deadline_and_ipv6_socket_tuple(self) -> None:
        resolver_v4 = lambda h, p, f=0, s=0: [  # noqa: E731
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
        ]

        # Connect timeout -> HttpClientError(reason="timeout")
        def timing_out_factory(ip: str, port: int, fam: int, timeout: float) -> socket.socket:
            raise TimeoutError("connect timed out")

        c_conn_to = SafeHTTPClient(
            connect_timeout=0.5,
            resolver=resolver_v4,
            socket_factory=timing_out_factory,
        )
        with self.assertRaises(HttpClientError) as ctx_to:
            c_conn_to.get("http://public.example.com/ok")
        self.assertEqual(ctx_to.exception.reason, "timeout")

        # Total deadline exceeded before hop execution
        ticks = iter([100.0, 105.0, 106.0])
        c_dead = SafeHTTPClient(
            total_timeout=2.0,
            resolver=resolver_v4,
            clock=lambda: next(ticks),
        )
        with self.assertRaises(HttpClientError) as ctx_dead:
            c_dead.get("http://public.example.com/ok")
        self.assertEqual(ctx_dead.exception.reason, "deadline_exceeded")

        # Verify IPv6 family and 4-tuple handling in _default_open_pinned_socket
        resolver_v6 = lambda h, p, f=0, s=0: [  # noqa: E731
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("2606:2800:220:1:248:1893:25c8:1946", p, 0, 0),
            )
        ]
        captured_v6: list[tuple[str, int, int]] = []

        def inspect_v6_factory(ip: str, port: int, fam: int, timeout: float) -> socket.socket:
            captured_v6.append((ip, port, fam))
            raise OSError("intentional test abort after inspecting IPv6 pin")

        c_v6 = SafeHTTPClient(resolver=resolver_v6, socket_factory=inspect_v6_factory)
        with self.assertRaises(HttpClientError) as ctx_v6:
            c_v6.get("http://ipv6.example.com/ok")
        self.assertEqual(ctx_v6.exception.reason, "connection_error")
        self.assertEqual(
            captured_v6,
            [("2606:2800:220:1:248:1893:25c8:1946", 80, socket.AF_INET6)],
        )


if __name__ == "__main__":
    unittest.main()
