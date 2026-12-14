# Optivance — Phase 3 Changelog

**Phase:** Phase 3 — Security & Execution Core (Production Foundation)  
**Date:** 2026-12-13  
**Architecture Baseline:** `research/phase-2/ARCHITECTURE_SPECIFICATION_V1.2.md`

---

## Added

### Core Security & Execution Modules (`scripts/core/`)
- `scripts/core/url_safety.py`: Strict HTTP/HTTPS URL syntax validation, IDNA normalization, ambiguous numeric IP rejection, explicit IPv4/IPv6 special-purpose & cloud-metadata IP classification, full `A`/`AAAA` DNS validation, and redirect target revalidation with HTTPS downgrade protection.
- `scripts/core/http_client.py`: Synchronous, stdlib-only, DNS-pinned HTTP/1.1 client (`SafeHTTPClient`) with `_PinnedHTTPConnection` / `_PinnedHTTPSConnection`, TLS SNI & X.509 hostname verification, ambient proxy environment isolation, streaming response size limits (default 10 MiB), manual hop-by-hop redirects with loop detection and cross-origin credential stripping, and deterministic socket cleanup.
- `scripts/core/budgets.py`: Thread-safe, non-resetting `ExecutionBudget` and `BudgetConfig` enforcing total request, per-host request, redirect, cumulative byte, per-response byte, execution time, and optional per-host pacing limits.
- `scripts/core/cache.py`: Bounded, origin-isolated, credential-safe LRU `SafeResponseCache` with TTL enforcement and fail-safe handling of malformed disk entries.
- `scripts/core/redaction.py`: Reusable secret and credential redaction utilities (`redact_text`, `redact_url`, `redact_headers`, `redact_data`, `RedactingLogFilter`).
- `scripts/core/trust_boundaries.py`: Explicit `TrustLevel` classification, `UntrustedContent` envelopes with per-envelope random nonce boundaries, automatic redaction, and advisory prompt-injection signal detection.
- `scripts/core/verify_findings.py`: Deterministic finding verification enforcing Architecture v1.2 / ADR-005 epistemic confidence ceilings, evidence completeness, missing-provider limitations, and suppression rules.
- `scripts/core/audit_gate.py`: Independent `AuditGate` and 4-mode `ExecutionMode` safety state machine (`Discovery`, `Strategy`, `Controlled Execution`, `Continuous Monitoring`) enforcing contract validity, high-risk approval requirements, backup references, and concrete rollback instructions.

### Adversarial Security Test Suite (`tests/security/`)
- `tests/security/test_url_safety.py`
- `tests/security/test_http_client.py`
- `tests/security/test_budgets_and_cache.py`
- `tests/security/test_trust_and_redaction.py`
- `tests/security/test_audit_gate.py`
- Updated `tests/security/fixtures.json` and `tests/security/test_security_fixtures.py` to actively execute all security fixtures.

### Documentation & Reports
- `docs/SECURITY_MODEL.md`, `docs/HTTP_CLIENT.md`, `docs/EXECUTION_SAFETY.md`, `docs/TRUST_BOUNDARIES.md`, `docs/PHASE_3_CHANGELOG.md`
- `reports/phase-3/` engineering and verification reports.

## Changed
- `scripts/core/errors.py`: Added typed exceptions (`SecurityError`, `URLValidationError`, `HttpClientError`, `BudgetExceededError`, `AuditGateError`).
- `scripts/core/__init__.py`: Exported Phase 3 core public APIs.
- `.github/workflows/ci.yml`: Extended CI with explicit security regression test step and zero-dependency `-W error` validation.
- `README.md`, `docs/security.md`, `CHANGELOG.md`, `SKILL.md`, `pyproject.toml`: Updated status and references for Phase 3 while preserving zero mandatory dependencies and Phase 4+ scope boundaries.

## Unchanged / Deferred
- Zero mandatory third-party dependencies (`pyproject.toml` `dependencies = []`).
- All five JSON Schema Draft 2020-12 contracts unchanged and valid.
- Clean-room RFC 9309 `robots.txt` parser and all production SEO modules remain deferred to Phases 4–8.
