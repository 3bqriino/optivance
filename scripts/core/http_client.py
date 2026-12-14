"""Bounded, DNS-pinned, proxy-isolated HTTP/1.1 client for Tier 1 (ADR-002).

Standard-library-only (Python 3.11+) implementation:
- Connects sockets strictly to the validated ``pinned_ip`` via raw ``socket.socket``
  (never performs an uncontrolled second DNS lookup).
- Preserves original hostname in HTTP ``Host`` header, TLS SNI, and X.509
  certificate hostname verification.
- Ignores ambient ``HTTP_PROXY``, ``HTTPS_PROXY``, ``ALL_PROXY``, and ``NO_PROXY``
  environment variables by default.
- Handles redirects manually hop-by-hop with full URL/DNS/IP revalidation, loop
  detection, HTTPS downgrade blocking, and cross-origin credential header stripping.
- Enforces connect timeout, read timeout, total request deadline, streaming
  response size cap (default 10 MiB), and shared ``ExecutionBudget``.
"""

from __future__ import annotations

import http.client
import socket
import ssl
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from scripts.core.budgets import ExecutionBudget
from scripts.core.errors import BudgetExceededError, HttpClientError, URLValidationError
from scripts.core.redaction import redact_text, redact_url
from scripts.core.url_safety import (
    ResolverFunc,
    ValidatedURL,
    is_same_origin,
    validate_redirect_target,
    validate_url,
)

DEFAULT_USER_AGENT = "Optivance-Audit/0.1 (+https://github.com/optivance/optivance)"
DEFAULT_CONNECT_TIMEOUT = 5.0
DEFAULT_READ_TIMEOUT = 15.0
DEFAULT_TOTAL_TIMEOUT = 30.0
DEFAULT_MAX_RESPONSE_BYTES = 10 * 1024 * 1024  # 10 MiB
DEFAULT_MAX_REDIRECTS = 10
READ_CHUNK_SIZE = 65536  # 64 KiB

ALLOWED_METHODS: frozenset[str] = frozenset({"GET", "HEAD"})
REDIRECT_STATUS_CODES: frozenset[int] = frozenset({301, 302, 303, 307, 308})

# Headers stripped automatically when following a redirect across origins.
CROSS_ORIGIN_STRIP_HEADERS: frozenset[str] = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "x-api-key",
        "x-auth-token",
    }
)

# Headers omitted or redacted from serialized response metadata.
SENSITIVE_RESPONSE_HEADERS: frozenset[str] = frozenset(
    {
        "set-cookie",
        "authorization",
        "proxy-authenticate",
        "www-authenticate",
    }
)

SocketFactory = Callable[[str, int, int, float], socket.socket]


def _default_open_pinned_socket(
    pinned_ip: str,
    port: int,
    ip_family: int,
    timeout: float,
) -> socket.socket:
    """Open a raw TCP socket directly to ``(pinned_ip, port)`` without DNS resolution."""
    sock = socket.socket(ip_family, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        if ip_family == socket.AF_INET6:
            sock.connect((pinned_ip, port, 0, 0))
        else:
            sock.connect((pinned_ip, port))
        return sock
    except BaseException:
        try:
            sock.close()
        except OSError:
            pass
        raise


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """HTTPConnection subclass that connects strictly to a pre-validated IP."""

    def __init__(
        self,
        validated: ValidatedURL,
        *,
        connect_timeout: float,
        read_timeout: float,
        socket_factory: SocketFactory = _default_open_pinned_socket,
    ) -> None:
        super().__init__(host=validated.hostname, port=validated.port, timeout=read_timeout)
        self._validated = validated
        self._connect_timeout = connect_timeout
        self._read_timeout = read_timeout
        self._socket_factory = socket_factory

    def connect(self) -> None:
        sock = self._socket_factory(
            self._validated.pinned_ip,
            self._validated.port,
            self._validated.ip_family,
            self._connect_timeout,
        )
        sock.settimeout(self._read_timeout)
        self.sock = sock


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection subclass connecting to a pinned IP with original-host SNI & X.509 validation."""

    def __init__(
        self,
        validated: ValidatedURL,
        *,
        connect_timeout: float,
        read_timeout: float,
        ssl_context: ssl.SSLContext | None = None,
        socket_factory: SocketFactory = _default_open_pinned_socket,
    ) -> None:
        ctx = ssl_context if ssl_context is not None else ssl.create_default_context()
        if ssl_context is None:
            ctx.check_hostname = True
            ctx.verify_mode = ssl.CERT_REQUIRED
        elif isinstance(ctx, ssl.SSLContext):
            if ctx.verify_mode != ssl.CERT_REQUIRED or not ctx.check_hostname:
                raise HttpClientError(
                    "Custom SSLContext must enforce verify_mode=CERT_REQUIRED and check_hostname=True.",
                    reason="insecure_ssl_context",
                )
        super().__init__(
            host=validated.hostname,
            port=validated.port,
            timeout=read_timeout,
            context=ctx,
        )
        self._validated = validated
        self._connect_timeout = connect_timeout
        self._read_timeout = read_timeout
        self._ssl_ctx = ctx
        self._socket_factory = socket_factory

    def connect(self) -> None:
        raw_sock = self._socket_factory(
            self._validated.pinned_ip,
            self._validated.port,
            self._validated.ip_family,
            self._connect_timeout,
        )
        try:
            raw_sock.settimeout(self._connect_timeout)
            tls_sock = self._ssl_ctx.wrap_socket(
                raw_sock,
                server_hostname=self._validated.hostname,
            )
            tls_sock.settimeout(self._read_timeout)
            self.sock = tls_sock
        except BaseException:
            try:
                raw_sock.close()
            except OSError:
                pass
            raise


@dataclass(frozen=True)
class RedirectHop:
    """Record of a single validated redirect hop."""

    status_code: int
    from_url: str
    to_url: str
    pinned_ip: str


@dataclass(frozen=True)
class HTTPResponse:
    """Structured response returned by ``SafeHTTPClient``."""

    requested_url: str
    final_url: str
    method: str
    status_code: int
    reason: str
    headers: tuple[tuple[str, str], ...]
    body: bytes
    redirect_history: tuple[RedirectHop, ...]
    pinned_ip: str
    resolved_ips: tuple[str, ...]
    elapsed_ms: float
    truncated: bool
    bytes_read: int
    from_cache: bool = False

    def get_header(self, name: str, default: str | None = None) -> str | None:
        target = name.lower()
        for k, v in self.headers:
            if k.lower() == target:
                return v
        return default

    def get_headers(self, name: str) -> list[str]:
        target = name.lower()
        return [v for k, v in self.headers if k.lower() == target]

    def to_safe_metadata(self) -> dict[str, Any]:
        """Return JSON-serializable response metadata with sensitive headers redacted."""
        safe_headers: list[list[str]] = []
        for k, v in self.headers:
            if k.lower() in SENSITIVE_RESPONSE_HEADERS:
                safe_headers.append([k, "[REDACTED]"])
            else:
                safe_headers.append([k, redact_text(v)])
        return {
            "requested_url": redact_url(self.requested_url),
            "final_url": redact_url(self.final_url),
            "method": self.method,
            "status_code": self.status_code,
            "reason": self.reason,
            "headers": safe_headers,
            "redirect_count": len(self.redirect_history),
            "redirect_history": [
                {
                    "status_code": hop.status_code,
                    "from_url": redact_url(hop.from_url),
                    "to_url": redact_url(hop.to_url),
                }
                for hop in self.redirect_history
            ],
            "elapsed_ms": round(self.elapsed_ms, 2),
            "truncated": self.truncated,
            "bytes_read": self.bytes_read,
            "from_cache": self.from_cache,
        }


def _sanitize_request_headers(
    headers: dict[str, str] | None,
    *,
    host_header: str,
    user_agent: str,
) -> dict[str, str]:
    """Build safe HTTP/1.1 request headers rejecting CRLF injection."""
    clean: dict[str, str] = {}
    if headers:
        for key, value in headers.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise HttpClientError(
                    "HTTP header names and values must be strings.",
                    reason="invalid_request_header",
                )
            if any(ch in key for ch in ("\r", "\n", "\x00")) or any(
                ch in value for ch in ("\r", "\n", "\x00")
            ):
                raise HttpClientError(
                    "HTTP headers must not contain CR, LF, or NUL characters.",
                    reason="invalid_request_header",
                )
            lower_key = key.lower()
            # Always control Host, Accept-Encoding, and Connection centrally
            if lower_key in {"host", "accept-encoding", "connection"}:
                continue
            clean[key] = value

    clean["Host"] = host_header
    clean["User-Agent"] = clean.get("User-Agent", user_agent)
    # Tier 1 explicitly requests identity encoding to avoid decompression bombs
    clean["Accept-Encoding"] = "identity"
    clean["Connection"] = "close"
    return clean


def _strip_cross_origin_headers(headers: dict[str, str]) -> dict[str, str]:
    return {
        k: v
        for k, v in headers.items()
        if k.lower() not in CROSS_ORIGIN_STRIP_HEADERS
    }


class SafeHTTPClient:
    """Synchronous, DNS-pinned, bounded HTTP/1.1 client for Tier 1."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        connect_timeout: float = DEFAULT_CONNECT_TIMEOUT,
        read_timeout: float = DEFAULT_READ_TIMEOUT,
        total_timeout: float = DEFAULT_TOTAL_TIMEOUT,
        max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
        max_redirects: int = DEFAULT_MAX_REDIRECTS,
        allow_https_downgrade: bool = False,
        allow_local_targets: bool = False,
        local_targets_env: str | None = None,
        truncate_on_limit: bool = False,
        budget: ExecutionBudget | None = None,
        ssl_context: ssl.SSLContext | None = None,
        resolver: ResolverFunc | None = None,
        socket_factory: SocketFactory = _default_open_pinned_socket,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if connect_timeout <= 0 or read_timeout <= 0 or total_timeout <= 0:
            raise ValueError("Timeouts must be positive numbers.")
        if max_response_bytes < 1:
            raise ValueError("max_response_bytes must be >= 1.")
        if max_redirects < 0:
            raise ValueError("max_redirects must be >= 0.")

        self.user_agent = user_agent
        self.connect_timeout = connect_timeout
        self.read_timeout = read_timeout
        self.total_timeout = total_timeout
        self.max_response_bytes = max_response_bytes
        self.max_redirects = max_redirects
        self.allow_https_downgrade = allow_https_downgrade
        self.allow_local_targets = allow_local_targets
        self.local_targets_env = local_targets_env
        self.truncate_on_limit = truncate_on_limit
        self.budget = budget
        self._ssl_context = ssl_context
        self._resolver = resolver
        self._socket_factory = socket_factory
        self._clock = clock

    def get(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        follow_redirects: bool = True,
    ) -> HTTPResponse:
        """Perform a safe, bounded HTTP/1.1 GET request."""
        return self.request("GET", url, headers=headers, follow_redirects=follow_redirects)

    def head(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        follow_redirects: bool = True,
    ) -> HTTPResponse:
        """Perform a safe, bounded HTTP/1.1 HEAD request."""
        return self.request("HEAD", url, headers=headers, follow_redirects=follow_redirects)

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        follow_redirects: bool = True,
    ) -> HTTPResponse:
        """Execute a GET or HEAD request with SSRF validation, DNS pinning, and budgets."""
        upper_method = method.upper()
        if upper_method not in ALLOWED_METHODS:
            raise HttpClientError(
                f"HTTP method {method!r} is not permitted in Tier 1 (allowed: GET, HEAD).",
                reason="disallowed_method",
            )

        start_ts = self._clock()
        deadline = start_ts + self.total_timeout

        current = validate_url(
            url,
            resolver=self._resolver,
            is_redirect=False,
            allow_local_targets=self.allow_local_targets,
            local_targets_env=self.local_targets_env,
        )

        active_headers = dict(headers) if headers else {}
        visited_urls: set[str] = {current.normalized_url}
        redirect_history: list[RedirectHop] = []

        effective_max_redirects = self.max_redirects
        if self.budget is not None:
            effective_max_redirects = min(
                effective_max_redirects,
                self.budget.config.max_redirects_per_request,
            )

        while True:
            remaining_total = self._check_deadline(deadline)
            if self.budget is not None:
                budget_remaining = self.budget.check_time_remaining()
                remaining_total = min(remaining_total, budget_remaining)
                self.budget.consume_request(current.hostname)

            status_code, reason, resp_headers, body, truncated = self._execute_single_hop(
                upper_method,
                current,
                active_headers,
                deadline=min(deadline, self._clock() + remaining_total),
            )

            if follow_redirects and status_code in REDIRECT_STATUS_CODES:
                location = _first_header(resp_headers, "location")
                if location is None:
                    raise HttpClientError(
                        f"HTTP {status_code} redirect response is missing a Location header.",
                        reason="missing_redirect_location",
                    )

                next_redirect_count = len(redirect_history) + 1
                if self.budget is not None:
                    self.budget.check_redirect_count(next_redirect_count)
                if next_redirect_count > effective_max_redirects:
                    raise HttpClientError(
                        f"Maximum redirect limit ({effective_max_redirects}) exceeded.",
                        reason="max_redirects_exceeded",
                    )

                next_target = validate_redirect_target(
                    current,
                    location,
                    resolver=self._resolver,
                    allow_https_downgrade=self.allow_https_downgrade,
                )

                if next_target.normalized_url in visited_urls:
                    raise HttpClientError(
                        "Redirect loop detected.",
                        reason="redirect_loop",
                        details={"loop_url": next_target.normalized_url},
                    )

                if not is_same_origin(current, next_target):
                    active_headers = _strip_cross_origin_headers(active_headers)

                redirect_history.append(
                    RedirectHop(
                        status_code=status_code,
                        from_url=current.normalized_url,
                        to_url=next_target.normalized_url,
                        pinned_ip=next_target.pinned_ip,
                    )
                )
                visited_urls.add(next_target.normalized_url)
                current = next_target
                continue

            elapsed_ms = max(0.0, (self._clock() - start_ts) * 1000.0)
            return HTTPResponse(
                requested_url=url,
                final_url=current.normalized_url,
                method=upper_method,
                status_code=status_code,
                reason=reason,
                headers=resp_headers,
                body=body,
                redirect_history=tuple(redirect_history),
                pinned_ip=current.pinned_ip,
                resolved_ips=current.resolved_ips,
                elapsed_ms=elapsed_ms,
                truncated=truncated,
                bytes_read=len(body),
                from_cache=False,
            )

    def _check_deadline(self, deadline: float) -> float:
        remaining = deadline - self._clock()
        if remaining <= 0:
            raise HttpClientError(
                f"Total request deadline ({self.total_timeout:.2f}s) exceeded.",
                reason="deadline_exceeded",
            )
        return remaining

    def _execute_single_hop(
        self,
        method: str,
        validated: ValidatedURL,
        headers: dict[str, str],
        *,
        deadline: float,
    ) -> tuple[int, str, tuple[tuple[str, str], ...], bytes, bool]:
        remaining = self._check_deadline(deadline)
        hop_connect_timeout = min(self.connect_timeout, remaining)
        hop_read_timeout = min(self.read_timeout, remaining)

        if validated.scheme == "https":
            conn: http.client.HTTPConnection = _PinnedHTTPSConnection(
                validated,
                connect_timeout=hop_connect_timeout,
                read_timeout=hop_read_timeout,
                ssl_context=self._ssl_context,
                socket_factory=self._socket_factory,
            )
        else:
            conn = _PinnedHTTPConnection(
                validated,
                connect_timeout=hop_connect_timeout,
                read_timeout=hop_read_timeout,
                socket_factory=self._socket_factory,
            )

        sanitized_headers = _sanitize_request_headers(
            headers,
            host_header=validated.host_header,
            user_agent=self.user_agent,
        )

        max_bytes = self.max_response_bytes
        if self.budget is not None:
            max_bytes = self.budget.effective_response_limit(max_bytes)

        try:
            conn.putrequest(
                method,
                validated.request_target,
                skip_host=True,
                skip_accept_encoding=True,
            )
            for h_name, h_val in sanitized_headers.items():
                conn.putheader(h_name, h_val)
            conn.endheaders()

            resp = conn.getresponse()
            resp_headers = tuple((k, v) for k, v in resp.getheaders())
            status_code = resp.status
            reason = resp.reason or ""

            # HEAD requests and 204/304 responses have no body
            if method == "HEAD" or status_code in (204, 304) or (100 <= status_code < 200):
                return status_code, reason, resp_headers, b"", False

            # For redirects we don't need to buffer a large body; discard safely
            if status_code in REDIRECT_STATUS_CODES:
                return status_code, reason, resp_headers, b"", False

            # Validate Content-Length if present (reject conflicting multi-headers; fail fast if oversized)
            declared_len: int | None = None
            te_values = [v.lower() for k, v in resp_headers if k.lower() == "transfer-encoding"]
            is_chunked = any("chunked" in v for v in te_values)
            cl_values = [v.strip() for k, v in resp_headers if k.lower() == "content-length"]
            if cl_values and not is_chunked:
                if len(set(cl_values)) > 1:
                    raise HttpClientError(
                        "Response contained conflicting Content-Length headers.",
                        reason="malformed_headers",
                    )
                try:
                    declared_len = int(cl_values[0])
                    if declared_len < 0:
                        raise ValueError("negative")
                except ValueError as exc:
                    raise HttpClientError(
                        "Response contained a malformed Content-Length header.",
                        reason="malformed_headers",
                    ) from exc
                if declared_len > max_bytes and not self.truncate_on_limit:
                    raise HttpClientError(
                        f"Declared Content-Length ({declared_len} bytes) exceeds maximum limit ({max_bytes} bytes).",
                        reason="response_too_large",
                        details={"declared_bytes": declared_len, "limit_bytes": max_bytes},
                    )

            chunks: list[bytes] = []
            total_read = 0
            truncated = False

            while True:
                rem = self._check_deadline(deadline)
                if conn.sock is not None:
                    conn.sock.settimeout(min(self.read_timeout, rem))

                # Read at most (remaining allowed + 1) to detect overflow without buffering unbounded bytes
                allowed_remaining = max_bytes - total_read
                to_read = min(READ_CHUNK_SIZE, allowed_remaining + 1)
                chunk = resp.read(to_read)
                if not chunk:
                    break

                if total_read + len(chunk) > max_bytes:
                    if self.truncate_on_limit:
                        keep = chunk[: max_bytes - total_read]
                        if keep:
                            if self.budget is not None:
                                self.budget.consume_bytes(len(keep))
                            chunks.append(keep)
                            total_read += len(keep)
                        truncated = True
                        break
                    raise HttpClientError(
                        f"Response body exceeded maximum size limit ({max_bytes} bytes).",
                        reason="response_too_large",
                        details={"limit_bytes": max_bytes},
                    )

                if self.budget is not None:
                    self.budget.consume_bytes(len(chunk))
                chunks.append(chunk)
                total_read += len(chunk)

            if not truncated and declared_len is not None and total_read < declared_len:
                raise HttpClientError(
                    f"Incomplete response body: expected {declared_len} bytes, received {total_read} bytes.",
                    reason="incomplete_read",
                    details={"expected_bytes": declared_len, "received_bytes": total_read},
                )

            return status_code, reason, resp_headers, b"".join(chunks), truncated

        except (URLValidationError, HttpClientError, BudgetExceededError):
            raise
        except ssl.SSLCertVerificationError as exc:
            raise HttpClientError(
                "TLS certificate or hostname verification failed.",
                reason="tls_verification_failed",
            ) from exc
        except ssl.SSLError as exc:
            raise HttpClientError(
                "TLS handshake or transport error occurred.",
                reason="tls_error",
            ) from exc
        except TimeoutError as exc:
            raise HttpClientError(
                "HTTP connection or read timed out.",
                reason="timeout",
            ) from exc
        except http.client.IncompleteRead as exc:
            raise HttpClientError(
                "Remote server closed connection before completing response.",
                reason="incomplete_read",
            ) from exc
        except http.client.RemoteDisconnected as exc:
            raise HttpClientError(
                "Remote server closed the connection unexpectedly.",
                reason="connection_closed",
            ) from exc
        except http.client.HTTPException as exc:
            raise HttpClientError(
                "Malformed HTTP response or headers received from server.",
                reason="malformed_response",
            ) from exc
        except OSError as exc:
            raise HttpClientError(
                "Network connection to pinned destination failed.",
                reason="connection_error",
            ) from exc
        finally:
            try:
                conn.close()
            except OSError:
                pass


def _first_header(headers: tuple[tuple[str, str], ...], name: str) -> str | None:
    target = name.lower()
    for k, v in headers:
        if k.lower() == target:
            return v
    return None
