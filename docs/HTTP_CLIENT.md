# Optivance Tier 1 Secure HTTP Client

**Module:** `scripts/core/http_client.py` (with `scripts/core/url_safety.py`, `scripts/core/budgets.py`, `scripts/core/cache.py`)  
**Status:** Implemented & Tested (Zero Third-Party Dependencies)

---

## 1. Design Goals

`SafeHTTPClient` is a synchronous, bounded, standard-library-only HTTP/1.1 client designed for Tier 1 deterministic fetching. It enforces ADR-002 socket-level DNS pinning, proxy isolation, streaming response limits, manual redirect revalidation, and shared execution budgets.

## 2. Public API Summary

- `SafeHTTPClient(...)`:
  - `get(url, *, headers=None, follow_redirects=True) -> HTTPResponse`
  - `head(url, *, headers=None, follow_redirects=True) -> HTTPResponse`
  - `request(method, url, *, headers=None, follow_redirects=True) -> HTTPResponse` (only `GET` and `HEAD` permitted)
- `HTTPResponse` (frozen dataclass):
  - `requested_url`, `final_url`, `method`, `status_code`, `reason`, `headers`, `body`, `redirect_history`, `pinned_ip`, `resolved_ips`, `elapsed_ms`, `truncated`, `bytes_read`, `from_cache`
  - `get_header(name)`, `get_headers(name)`, `to_safe_metadata()` (redacts sensitive headers such as `Set-Cookie` and `Authorization`)
- `ExecutionBudget` & `BudgetConfig` (`scripts/core/budgets.py`):
  - Enforces `max_requests` (default `50`), `max_requests_per_host` (default `20`), `max_redirects_per_request` (default `10`), `max_total_bytes` (default `50 MiB`), `max_response_bytes` (default `10 MiB`), `max_execution_seconds` (default `120s`), and optional `min_host_delay_seconds`.
- `SafeResponseCache` (`scripts/core/cache.py`):
  - Bounded LRU cache keyed by `SHA-256(origin | method | normalized_url)` with TTL, origin isolation, credential exclusion, and fail-safe handling of malformed disk entries.

## 3. Transport Safeguards

1. **Socket-Level DNS Pinning:** `_PinnedHTTPConnection` and `_PinnedHTTPSConnection` open raw `socket.socket(ip_family, socket.SOCK_STREAM)` connections directly to `(pinned_ip, port)` (4-tuple for IPv6). No second DNS resolution occurs.
2. **TLS Verification:** Default `ssl.create_default_context()` with `check_hostname=True`, `verify_mode=ssl.CERT_REQUIRED`, and `server_hostname=validated.hostname`.
3. **Proxy Isolation:** Ambient `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, and `NO_PROXY` environment variables are ignored.
4. **Streaming Size Enforcement:** Requests `Accept-Encoding: identity` to prevent decompression bombs and reads in 64 KiB chunks enforcing `max_response_bytes` (default 10 MiB) incrementally while streaming.
5. **Deterministic Cleanup:** Sockets and connections are closed in `finally` blocks on success, timeout, TLS failure, malformed response, and size-limit errors.

## 4. Known Limitations

- Synchronous HTTP/1.1 only (no HTTP/2 or async I/O in Tier 1).
- `SafeResponseCache` is a minimal deterministic cache (no `Vary` negotiation, `ETag` conditional requests, or byte-range caching).
- Decompression (`gzip`/`br`) is intentionally disabled in Tier 1 (`Accept-Encoding: identity`) to avoid decompression bombs and ambiguous byte-budget accounting.
