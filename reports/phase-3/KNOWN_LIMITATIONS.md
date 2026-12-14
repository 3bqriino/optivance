# Optivance — Phase 3 Known Limitations

**Date:** 2026-12-13

---

1. **Synchronous HTTP/1.1 Transport Only (Tier 1 Design Constraint — ADR-002):**
   - `SafeHTTPClient` uses stdlib `http.client` and raw TCP sockets, supporting synchronous HTTP/1.1 (`GET`, `HEAD`) only. HTTP/2 and async I/O are intentionally excluded from Tier 1.
2. **Decompression Disabled in Tier 1:**
   - `SafeHTTPClient` sends `Accept-Encoding: identity` to prevent decompression bombs and ambiguous compressed-vs-decompressed byte-budget accounting.
3. **DNS Resolution Timeout Granularity:**
   - Python's standard library `socket.getaddrinfo()` does not expose a portable native per-call timeout across all OSes without background threads. Total request deadlines (`total_timeout`) and `ExecutionBudget.max_execution_seconds` bound elapsed execution time around calls.
4. **Live X.509 Certificate Issuance / Handshake Testing in Local Environment:**
   - Python's standard library cannot mint X.509 certificates, and `openssl` is not installed on the local Windows test machine. `_PinnedHTTPSConnection` is deterministically verified to use `ssl.create_default_context()` (`check_hostname=True`, `verify_mode=ssl.CERT_REQUIRED`), pass the original hostname as `server_hostname` (SNI), reject `SSLCertVerificationError` with `reason="tls_verification_failed"`, and close raw sockets fail-closed. Live end-to-end TLS handshake tests against a dynamically generated CA certificate should be added in CI (Linux runners where `openssl` is available) or Tier 2.
5. **Minimal Cache Scope (`scripts/core/cache.py`):**
   - `SafeResponseCache` is a bounded, origin-isolated, credential-safe LRU cache with TTL and basic `Cache-Control` (`no-store`, `private`, `no-cache`, `max-age`). It does not implement full RFC 9111 `Vary` negotiation, `ETag`/`If-None-Match` conditional revalidation, or range requests.
6. **Regex-Based Secret Redaction (`scripts/core/redaction.py`):**
   - Pattern and key-name redaction is a defense-in-depth layer and cannot detect arbitrary unlabeled high-entropy secrets or custom proprietary token formats.
7. **Prompt-Injection Isolation (`scripts/core/trust_boundaries.py`):**
   - Structured `UntrustedContent` envelopes, per-envelope random boundary nonces, and advisory injection signal detection harden trust boundaries, but end-to-end immunity also depends on host LLM instruction-hierarchy adherence and architectural execution gates (`AuditGate`).
8. **Multi-Version Python & Remote CI Runner Execution:**
   - Local verification ran on Python 3.13.7 (Windows). GitHub Actions CI (`.github/workflows/ci.yml`) is configured for Python 3.11, 3.12, and 3.13 on `ubuntu-latest`, but has not been executed on GitHub runners because no remote repository was created or pushed.
9. **Local Workspace Directory Name & Git Status:**
   - The local workspace folder is `G:\SEO Skill` (non-canonical relative to skill name `optivance`) and is not initialized as a Git repository. Strict directory-name Agent Skills validation is verified via temporary staging in `tests/structure/test_license_and_structure.py`.
