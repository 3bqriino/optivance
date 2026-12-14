# Optivance Security Design

Optivance treats security as an architectural invariant enforced in code, not prose alone.

## 1. Four-Mode Execution Safety State Machine

| Mode | Default | Permitted | Prohibited |
|---|---|---|---|
| `Discovery` | Yes | Read-only inspection, stdout/local JSON inventory | Any target site/repo mutation or write API call |
| `Strategy` | On audit/plan | Analysis, verification, `ActionPlan` drafting, dry-run diffs | Modifying live code, CMS, DNS, `robots.txt`, or redirects |
| `Controlled Execution` | Opt-In Only | Explicitly approved actions with backup, changelog, and rollback manifest | Unapproved edits, destructive operations without sign-off |
| `Continuous Monitoring` | Opt-In | Read-only drift snapshots and regression alerts | Autonomous self-healing mutations to production |

## 2. SSRF & Socket-Level DNS Pinning (Implemented in Phase 3)

Per ADR-002 (`research/phase-2/ARCHITECTURE_DECISIONS.md`), Phase 3 networking (`scripts/core/url_safety.py` + `scripts/core/http_client.py`) implements:
- HTTP/HTTPS-only scheme validation, credential-in-URL rejection, IDNA normalization, and ambiguous numeric IP rejection.
- Full `A` and `AAAA` DNS resolution checking every resolved IP (including unwrapped IPv4-mapped IPv6).
- Rejection of private, loopback, link-local, CGNAT, multicast, reserved, unspecified, documentation, benchmarking, transition ranges, and cloud metadata endpoints (`169.254.169.254`, `169.254.170.2`, `100.100.100.200`, `fd00:ec2::254`, `metadata.google.internal`, `metadata.goog`).
- Socket-level DNS pinning via custom `http.client.HTTPConnection` / `HTTPSConnection` subclasses connecting directly to `(pinned_ip, port)` while preserving HTTP `Host`, TLS SNI, and X.509 certificate hostname verification.
- Manual hop-by-hop redirect revalidation with loop protection, HTTPS downgrade blocking, cross-origin credential header stripping, and ambient proxy env isolation.

See [docs/SECURITY_MODEL.md](SECURITY_MODEL.md), [docs/HTTP_CLIENT.md](HTTP_CLIENT.md), [docs/EXECUTION_SAFETY.md](EXECUTION_SAFETY.md), and [docs/TRUST_BOUNDARIES.md](TRUST_BOUNDARIES.md) for complete documentation and known limitations.

## 3. Prompt-Injection, Secret Redaction & Audit Gate

- All crawled HTML, HTTP headers, `robots.txt`, XML sitemaps, and API payloads are wrapped as `UntrustedContent` (`scripts/core/trust_boundaries.py`) with per-envelope random boundary nonces and explicit `is_instruction_source: false` metadata.
- Credentials are redacted via `scripts/core/redaction.py` before reaching logs, JSON artifacts, error messages, or reports.
- Finding confidence ceilings and 4-mode execution safety rules (including high-risk approval and rollback requirements) are enforced by `scripts/core/verify_findings.py` and `scripts/core/audit_gate.py`.
