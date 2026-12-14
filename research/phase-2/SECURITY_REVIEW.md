# Optivance — Phase 2.2 Security Review

**Date:** 2026-12-13  
**Scope:** Architecture v1.2 Security Hardening & Phase 2.2 Foundation Controls

---

## 1. Verified Controls (Implemented & Tested in Phase 2.2)

1. **High-Risk ActionPlan Approval Enforcement (`scripts/core/contracts.py`):**
   - Verified via unit tests that any `ActionPlanItem` with `risk == "High"` and `approval_required == False` is rejected deterministically.
2. **Epistemic & Anti-Hallucination Contract Invariants (`scripts/core/contracts.py`):**
   - Verified that `model_inference` findings cannot claim `Confirmed` or `High` confidence, `commercial_provider` findings cannot claim `Confirmed`, and `blocked_by_robots` URLs cannot claim `noindex`/`indexable` without out-of-band `gsc_index_verdict`.
3. **Strict JSON Parsing & Serialization (`scripts/core/serialization.py`):**
   - Rejects non-standard `NaN`/`Infinity` tokens on both parse and serialize (`allow_nan=False`, `parse_constant`), preventing silent JSON corruption.
4. **Dependency Supply-Chain Guardrail (`scripts/core/license_guard.py`):**
   - Enforces `dependencies = []` in `pyproject.toml` (zero mandatory third-party attack surface in Tier 1) and fails CI if any unapproved optional package is added.
5. **Basic Secret Scanning (`scripts/core/license_guard.py`):**
   - Scans repository files for AWS keys, private key blocks, GitHub classic PATs, and Google API keys; verified with synthetic negative test in `tests/security/test_security_fixtures.py`.
6. **Least-Privilege CI Permissions (`.github/workflows/ci.yml`):**
   - Workflow explicitly declares `permissions: contents: read`.

---

## 2. Hardened Designs Ready for Phase 3–4 (NOT Yet Implemented)

1. **Socket-Level DNS-Pinned SSRF Protection (ADR-002 — Scheduled Phase 3):**
   - Custom `http.client.HTTPConnection`/`HTTPSConnection` subclasses connecting directly to validated `(pinned_ip, port)` with `ssl_context.wrap_socket(..., server_hostname=original_host)`, explicit `Host` header, ambient proxy env isolation, manual hop-by-hop redirect revalidation, loop protection, and hard-blocked cloud metadata endpoints.
   - Test vectors documented in `tests/security/fixtures.json`.
2. **Clean-Room RFC 9309 `robots.txt` Parser (ADR-003 — Scheduled Phase 4):**
   - Replaces `urllib.robotparser` to avoid SSRF bypass via `urllib.request` and enforce longest-match precedence, 500 KiB cap, and fail-closed `5xx` handling.
3. **Prompt-Injection Isolation & Credential Redaction (Scheduled Phase 3):**
   - Test payloads documented in `tests/security/fixtures.json`; runtime redaction and untrusted-content wrappers will be implemented in Phase 3.

---

## 3. Remaining Risks & Mitigations

| Risk | Current Status | Mitigation Plan |
|---|---|---|
| No live SSRF enforcement yet | Expected (no HTTP client exists in Phase 2.2) | Implement `url_safety.py` + `http_client.py` in Phase 3 and execute all `fixtures.json` vectors as mandatory tests. |
| Regex secret scanner is basic | Early-warning layer only | Consider adding dedicated secret-scanning CI action (e.g., Gitleaks) when repository is hosted. |
| Tier 1 `http.client` is synchronous HTTP/1.1 | Documented limitation (ADR-002) | Any future Tier 2 async/HTTP2 client must prove equivalent socket-level IP pinning before adoption. |
