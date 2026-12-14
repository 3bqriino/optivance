# Optivance — DNS Timeout & Blocking Resolver Review

**Date:** 2026-12-13  
**Audited Code Paths:** `scripts/core/url_safety.py:resolve_public_addresses()`, `scripts/core/http_client.py:SafeHTTPClient.request()`

---

## 1. Exact Finding

**Can `total_timeout` interrupt a blocked `socket.getaddrinfo()` call? NO.**

In `scripts/core/url_safety.py`:
- `resolve_public_addresses()` invokes `socket.getaddrinfo(hostname, port, socket.AF_UNSPEC, socket.SOCK_STREAM)` synchronously.
- Python's standard library `socket.getaddrinfo()` wraps the OS C library resolver (`getaddrinfo(3)` / Winsock `getaddrinfo`), which accepts **no timeout parameter** and ignores `socket.setdefaulttimeout()`.
- Inside `SafeHTTPClient.request()`, `self._check_deadline(deadline)` is evaluated *before* and *after* `validate_url()` / `validate_redirect_target()` and between streaming reads, **not** asynchronously inside the blocking OS syscall.
- Consequently, if an adversarial or unreachable authoritative DNS server hangs, `socket.getaddrinfo()` will block until the operating system's resolver timeout expires (typically 5–30 seconds depending on OS/network configuration). Once `getaddrinfo()` returns, `self._check_deadline(deadline)` will immediately reject the request with `HttpClientError(reason="deadline_exceeded")` before any TCP socket is opened, **but it cannot preempt the OS call itself**.

## 2. Why Unbounded Daemon Threads Were NOT Introduced

A common workaround in Python is running `socket.getaddrinfo()` inside a `threading.Thread(daemon=True)` or `concurrent.futures.ThreadPoolExecutor` and calling `future.result(timeout=...)`.

This audit explicitly **rejects** that workaround for Tier 1 because:
1. Python cannot kill a thread blocked inside the C `getaddrinfo()` syscall.
2. Calling `future.result(timeout=...)` returns control to the caller while leaving the blocked OS thread alive until OS DNS expiry.
3. Under repeated adversarial slow-DNS URLs, this causes **unbounded thread leaks**, memory growth, and OS thread/FD exhaustion—a worse DoS hazard than bounded synchronous blocking.

## 3. Safe & Portable Mitigations

1. **Tier 1 (Zero-Dependency Library — Current Design):**
   - Keep `resolve_public_addresses()` synchronous and thread-safe with zero leaked threads.
   - Enforce `self._check_deadline(deadline)` immediately after DNS resolution so a slow DNS response that exceeds `total_timeout` never proceeds to TCP connect.
   - Rely on OS resolver configuration (e.g., `/etc/resolv.conf` `options timeout:2 attempts:2` on Linux containers/CI).
2. **Tier 2 / Process-Level Isolation (Future Optional Enhancement):**
   - Run untrusted crawl workers in a supervised subprocess with hard OS process timeout / `SIGKILL` (cleanly reclaims blocked syscalls), or use an optional async DNS resolver library (e.g., `dnspython` / `aiodns` with native UDP socket timeouts) if ever approved in Tier 2.

## 4. Honesty Verification

Phase 3 documentation does **not** claim that `total_timeout` interrupts a blocked `socket.getaddrinfo()` call. This review records the exact boundary so downstream Phase 4 crawler designs account for OS DNS timeouts explicitly.
