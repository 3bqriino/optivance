# Optivance — Architecture Decisions Record (Phase 2.2)

**Date:** 2026-12-13  
**Scope:** Architecture Hardening (v1.1 → v1.2) and Repository Bootstrap

---

## ADR-001: Two-Layer Contract Validation (Draft 2020-12 Optional Extra + Stdlib Semantic Checks)

- **Decision ID:** ADR-001
- **Status:** Accepted
- **Context:** Architecture v1.1 mandates both JSON Schema Draft 2020-12 contracts and a zero-dependency Python 3.11+ standard-library core. Python's standard library has no JSON Schema Draft 2020-12 validator.
- **Alternatives Considered:**
  1. Make `jsonschema` a mandatory runtime dependency (violates zero-dependency Tier 1 core).
  2. Write a custom full Draft 2020-12 validator in stdlib (high bug risk, maintenance burden, false compliance claims).
  3. Keep the five Draft 2020-12 schemas authoritative, use `jsonschema` as an optional `[validation]`/`[dev]` extra (mandatory in CI), and implement explicit stdlib structural + semantic invariant checks in `scripts/core/contracts.py`.
- **Selected Approach:** Alternative 3.
- **Reason:** Preserves zero-dependency Tier 1 portability, guarantees genuine Draft 2020-12 compliance in CI and Tier 2, and avoids misleading users about stdlib validation scope.
- **Consequences:**
  - `scripts/core/contracts.py` exposes separate `validate_runtime_contract()` (always available, explicitly documented invariants) and `validate_json_schema()` (uses `jsonschema.Draft202012Validator` when installed, returns explicit `unavailable` status otherwise).
  - Tests explicitly verify cases caught by Draft 2020-12 vs. cases caught by runtime semantic invariants.

---

## ADR-002: Socket-Level DNS-Pinned `http.client` Architecture for SSRF Defense

- **Decision ID:** ADR-002
- **Status:** Accepted (Design Hardened in Phase 2.2; Implementation in Phase 3)
- **Context:** A separate DNS lookup before `urllib.request.urlopen()` is vulnerable to DNS rebinding (TOCTOU) and silently honors ambient `HTTP_PROXY`/`HTTPS_PROXY` environment variables.
- **Alternatives Considered:**
  1. Pre-flight `socket.getaddrinfo()` + `urllib.request.urlopen()` (vulnerable to DNS rebinding and proxy bypass).
  2. Mandatory third-party HTTP library (`httpx`/`urllib3`) with custom transport (violates zero-dependency Tier 1 core).
  3. Custom `http.client.HTTPConnection` / `HTTPSConnection` subclasses connecting directly to the validated IP via `socket.create_connection((pinned_ip, port))` with `ssl_context.wrap_socket(..., server_hostname=original_host)` and explicit `Host` header, ignoring ambient proxy env vars by default.
- **Selected Approach:** Alternative 3.
- **Reason:** Provides real socket-level DNS pinning, preserves TLS SNI and X.509 certificate hostname verification, defeats proxy env bypass, and stays 100% Python stdlib.
- **Consequences:**
  - Tier 1 networking is synchronous and HTTP/1.1-only (documented limitation).
  - Every redirect hop must be handled manually and re-validated.
  - No claim of active SSRF protection is made in Phase 2.2; Phase 2.2 provides documented security test fixtures only.

---

## ADR-003: Clean-Room RFC 9309 `robots.txt` Parser Over `urllib.robotparser`

- **Decision ID:** ADR-003
- **Status:** Accepted (Design Hardened in Phase 2.2; Implementation in Phase 4)
- **Context:** `urllib.robotparser.RobotFileParser` does not implement RFC 9309 longest-match precedence, has incomplete wildcard (`*`) and end-anchor (`$`) semantics, lacks the 500 KiB size cap, and fetches via `urllib.request` (bypassing SSRF controls).
- **Alternatives Considered:**
  1. Use `urllib.robotparser` directly (fails RFC 9309 compliance and SSRF pinning).
  2. Add a third-party robots parser dependency (violates zero-dependency Tier 1 core).
  3. Implement a clean-room stdlib RFC 9309 parser in Phase 4 that accepts raw bytes fetched by Optivance's DNS-pinned HTTP client.
- **Selected Approach:** Alternative 3.
- **Reason:** Ensures accurate longest-match precedence, `*`/`$` matching, proper `4xx` (allow) vs `5xx` (fail-closed disallow) handling, and zero SSRF bypass.
- **Consequences:**
  - Phase 4 must ship a dedicated RFC 9309 conformance test suite distinguishing supported directives from explicitly unsupported non-standard directives.

---

## ADR-004: Remove `"blocked"` from `UrlInventory.indexability` Enum

- **Decision ID:** ADR-004
- **Status:** Accepted (Pre-Release Contract Refinement)
- **Context:** Phase 1 `DATA_CONTRACTS.md` defined `UrlInventory.indexability` as `["indexable", "noindex", "canonicalized_elsewhere", "non_200", "blocked", "unknown"]`. Including `"blocked"` in `indexability` conflates `robots.txt` crawl blocking with non-indexation. Under RFC 9309 and Google Search Central, a robots-blocked URL can still be indexed (URL-only), and a crawler blocked by `robots.txt` cannot read `<meta name="robots" content="noindex">`.
- **Alternatives Considered:**
  1. Retain `"blocked"` in `indexability` (perpetuates conceptual confusion between crawlability and indexability).
  2. Remove `"blocked"` from `indexability` so the enum is `["indexable", "noindex", "canonicalized_elsewhere", "non_200", "unknown"]`, and enforce via semantic validation that `crawlability == "blocked_by_robots"` cannot assert `indexable` or `noindex` from crawl data alone (must be `"unknown"` unless `gsc_index_verdict` is provided).
- **Selected Approach:** Alternative 2.
- **Reason:** Strictly enforces crawlability vs. indexability separation at both the schema and runtime semantic layers.
- **Compatibility Implications:** Breaking change relative to Phase 1 draft `DATA_CONTRACTS.md`. Because Optivance is pre-`v1.0.0` with zero released consumers, `schema_version` remains `"1.0.0"` and the change is explicitly recorded in `ARCHITECTURE_SPECIFICATION_V1.2.md`, this ADR, and `CHANGELOG.md`.

---

## ADR-005: Hardened Orthogonal Confidence & Evidence Provenance Invariants

- **Decision ID:** ADR-005
- **Status:** Accepted
- **Context:** v1.1 introduced orthogonal `severity`, `confidence`, `evidence_source`, and `rule_provenance`, but did not specify hard runtime constraints preventing over-confident claims from `model_inference` or `commercial_provider` sources.
- **Alternatives Considered:**
  1. Enforce confidence discipline only in Markdown prompt guidance (prone to LLM drift).
  2. Enforce deterministic epistemic ceilings in `scripts/core/contracts.py` semantic validation alongside policy documentation.
- **Selected Approach:** Alternative 2.
- **Reason:** Deterministic code checks guarantee that missing optional providers never raise confidence, `model_inference` is never labeled `Confirmed` or `High`, and `commercial_provider` estimates are never labeled `Confirmed`.
- **Consequences:**
  - `validate_runtime_contract()` rejects `SeoFinding` payloads that violate epistemic ceilings, and `suppression_reason` is required whenever `status == "suppressed"`.

---

## ADR-006: Strict `additionalProperties: false` on Nested Contract Objects

- **Decision ID:** ADR-006
- **Status:** Accepted
- **Context:** Phase 1 `DATA_CONTRACTS.md` set `additionalProperties: false` on top-level objects of all five schemas, but omitted it on several nested sub-objects (`known_integrations[*]`, `robots_directives`, `evidence`, `proposed_changes[*]`, `date_range`, `data_freshness`, `rows[*]`), allowing silent typo drift in nested payloads.
- **Alternatives Considered:**
  1. Leave nested objects open (typos like `meta_robot` instead of `meta_robots` pass silently).
  2. Add `additionalProperties: false` to structured nested objects while keeping explicit extension containers (`WebsiteProfile.metadata`, `SeoFinding.evidence.measured_values`) open (`additionalProperties: true`).
- **Selected Approach:** Alternative 2.
- **Reason:** Catches schema typos early while preserving intentional extensibility points defined in `DATA_CONTRACTS.md` Section 1.
- **Compatibility Implications:** Tightens nested validation pre-`v1.0.0`; documented in `CHANGELOG.md`.

---

## ADR-007: Bootstrap Placeholder `SKILL.md` for Agent Skills Spec Validation

- **Decision ID:** ADR-007
- **Status:** Accepted
- **Context:** Phase 2.2 prohibits building the production `SKILL.md`, yet requires validating Agent Skills specification compliance (`https://agentskills.io/specification`) in CI.
- **Alternatives Considered:**
  1. Omit `SKILL.md` completely (cannot run Agent Skills spec validation in Phase 2.2).
  2. Create a minimal, clearly labeled bootstrap placeholder `SKILL.md` with valid frontmatter (`name: optivance`, concise `description` ≤500 chars, `license: MIT`, `compatibility`, `metadata`) and explicit notice that production routing/modules are not yet implemented.
- **Selected Approach:** Alternative 2.
- **Reason:** Enables real CI validation against the Agent Skills Specification without prematurely authoring production skill workflows.
- **Consequences:**
  - Because local developer checkouts may use a non-canonical directory name (e.g., `G:\SEO Skill`), our spec validator verifies exact parent-directory name matching (`optivance`) in strict mode (CI / canonical clone) and documents local checkout folder-name mismatches transparently.
