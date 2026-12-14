# Optivance — Architecture Specification v1.2

**Version:** 1.2 (Hardened from v1.1 during Phase 2.2 Architecture Hardening & Repository Bootstrap)  
**Status:** Hardened Foundation Blueprint (Production SEO Modules Not Yet Implemented)  
**License:** MIT (Clean-Room Original Code & Documentation)  
**Primary Standard:** Agent Skills Specification (`https://agentskills.io/specification`)  
**Primary Runtime:** Python 3.11+ (Standard-Library-First; Zero Mandatory Runtime Dependencies)

---

## 1. Architectural Mandate & Continuity

Optivance v1.2 preserves the **5-Engine, 26-Module** modular architecture, the **3-Tier Runtime Model**, the **5 Versioned JSON Schema Data Contracts**, and the **4-Mode Execution Safety State Machine** established in v1.1.

Phase 2.2 hardening resolves five engineering ambiguities identified in v1.1:
1. **JSON Schema Validation vs. Zero-Dependency Core** (ADR-001).
2. **Socket-Level DNS-Pinned SSRF Protection & Proxy Isolation** (ADR-002).
3. **RFC 9309 `robots.txt` Compliance vs. `urllib.robotparser` Limitations** (ADR-003).
4. **Strict Separation of Crawlability and Indexability** (ADR-004, updating `UrlInventory` contract).
5. **Orthogonal Confidence & Evidence Provenance Rules** (ADR-005).

---

## 2. Three-Tier Runtime Model

| Tier | Requirements | Capabilities | Confidence Ceiling |
|---|---|---|---|
| **Tier 0 (Zero-Code / Read-Only)** | Any Agent Skills-compatible LLM; no shell, no Python, no filesystem writes | Strategy, checklists, user-export analysis, manual review, copy/brief workflows | `Medium` (unless user supplies verified first-party exports) |
| **Tier 1 (Core Deterministic — Default)** | Python 3.11+ **standard library only** (zero `pip install`) | DNS-pinned HTTP/1.1 fetch, RFC 9309 `robots.txt` parser, XML sitemaps, crawl/redirect/broken-link/hreflang/meta/JSON-LD extraction, stdlib structural/semantic contract checks, finding verification, drift diffing, stdout-first JSON/Markdown reporting | `Confirmed` for deterministic static/HTTP observations; `Medium` for JS-dependent DOM checks |
| **Tier 2 (Enhanced Optional)** | Optional `pip` extras (`[validation]`, `[html]`, `[browser]`, `[google]`) and/or free/paid API keys | Full JSON Schema Draft 2020-12 validation (`jsonschema`), tolerant HTML parsing (`beautifulsoup4`), headless Chromium JS rendering (`playwright`), CWV/CrUX/PSI, GSC Analytics & URL Inspection, Bing Webmaster & IndexNow, optional commercial adapters | `Confirmed` across static, rendered-DOM, and verified first-party telemetry (subject to freshness/truncation rules) |

---

## 3. Five-Engine Modular Architecture (26 Modules — Preserved from v1.1)

### Engine 01 — Intelligence Core & Safety (4 Modules)
1. **Intent & Workflow Router (`SKILL.md`):** Classifies user request, selects operating mode (`Discovery`, `Strategy`, `Controlled Execution`, `Continuous Monitoring`), and loads only required `references/`.
2. **Site Profiler:** Builds/updates `WebsiteProfile` (site type, CMS/framework, locales, sitemaps, connected providers).
3. **Evidence & Provenance Policy:** Enforces orthogonal Severity, Confidence, Rule Provenance, and Evidence Source rules (Section 4.5).
4. **Safety & Execution Policy:** Enforces 4-mode boundaries, prompt-injection isolation, DNS-pinned SSRF protection, credential isolation, approval gates, and rollback manifests.

### Engine 02 — Discovery & Technical SEO (7 Modules)
5. **URL Discovery & Sitemap Analysis:** Sitemap/index parsing (50k URL / 50 MB limits), clean-room RFC 9309 `robots.txt` parsing (Section 4.3), and URL inventory construction.
6. **Crawling, Redirects & Link Graph:** Rate-limited crawling, redirect chains/loops, broken links, crawl depth, and orphan-page detection.
7. **Indexability & Canonicalization:** HTTP status, meta/header robots directives, `rel="canonical"` conflicts, and crawl-to-indexation lifecycle correlation with strict crawlability/indexability separation (Section 4.4).
8. **On-Page & Media Technical SEO:** Titles, meta descriptions, heading hierarchy, image alt/dimensions/formats, and social metadata.
9. **Structured Data & Rich-Result Eligibility:** JSON-LD/Microdata extraction, Schema.org syntax checks, Google eligibility vs. deprecated types, and JS-injection caveats.
10. **Performance & Core Web Vitals:** LCP (≤2.5s), INP (≤200ms), CLS (≤0.1) via PSI/CrUX field & lab data.
11. **JavaScript Rendering & International SEO:** Raw vs. rendered DOM parity (Tier 2), SPA status codes, and `hreflang` reciprocal/locale validation.

### Engine 03 — Search, Content & AI Visibility (6 Modules)
12. **Keyword Research & Search Intent:** Provider-agnostic keyword discovery, intent classification, and GSC query-opportunity mining.
13. **SERP & Competitor Intelligence:** SERP format/feature analysis, 4-type competitor mapping, and keyword/content/link gap identification.
14. **Site Architecture & Topic Clustering:** Hub-and-spoke planning, crawl-depth optimization, and content cannibalization detection.
15. **Content Strategy, Auditing & Briefs:** Information-Gain gate, E-E-A-T assessment, content refresh planning, and writer-ready briefs.
16. **Programmatic & Multilingual Content Safeguards:** Scaled Content Abuse gates, data-defensibility hierarchy, and localization QA.
17. **AI Search Optimization (GEO / AEO):** AI crawler matrix (training vs. search bots), extractable answer structures, fact consistency, entity clarity, and evidence-based `/llms.txt` reporting (explicitly noting Google Search ignores it).

### Engine 04 — Organic Growth Intelligence (4 Modules)
18. **Ethical Link Building & Digital PR:** Authority-bottleneck diagnosis, linkable assets, unlinked mentions, broken-link reclamation, and spam-policy guardrails (never recommending paid link schemes or automated disavows).
19. **Organic Distribution & Repurposing:** Multi-channel organic distribution (communities, social, partnerships, launch playbooks).
20. **Search Experience & Conversion Optimization (SXO / CRO):** Intent-to-landing-page alignment, CTA clarity, trust signals, and conversion friction audits.
21. **Organic Growth Experimentation:** Hypothesis framing, baseline measurement, controlled rollout, and attribution caveats.
*(Paid advertising management, cold email, and SMS campaigns remain explicitly out of scope.)*

### Engine 05 — Measurement, Verification & Execution (5 Modules)
22. **First-Party & Optional Analytics:** GSC Search Analytics, URL Inspection, PSI/CrUX, Bing Webmaster, GA4/Matomo, and normalized `PerformanceSnapshot`.
23. **Independent Verification & Honesty Gate:** Deterministic deduplication, contradiction suppression, confidence capping, and fail-closed blocking of invented metrics or placeholders.
24. **Prioritization & Action Planning:** Transparent internal scoring producing `ActionPlan` with approval & rollback fields; zero fabricated traffic/ranking forecasts.
25. **Controlled Execution & Rollback:** Dry-run diffs, backup snapshots, Git branch/PR generation or CMS patch specs, post-change validation, and one-step rollback instructions.
26. **Drift & Regression Monitoring:** Baseline snapshots and deterministic diffing (`CRITICAL`/`WARNING`/`INFO`) for continuous monitoring and CI/CD gates.

---

## 4. Hardened Engineering Specifications (v1.2 Additions)

### 4.1 JSON Schema Validation vs. Zero-Dependency Runtime (ADR-001)

Python 3.11+'s standard library does **not** include a JSON Schema Draft 2020-12 validator. Optivance v1.2 reconciles strict schema governance with zero mandatory runtime dependencies via a **two-layer validation model**:

1. **Authoritative Contracts (`schemas/*.schema.json`):** Five JSON Schema Draft 2020-12 files define the canonical structural contract (types, required keys, `const` schema version, `enum` sets, `pattern`, `format`, `minLength`/`maxLength`, `additionalProperties`).
2. **Layer 1 — Stdlib Structural & Semantic Validation (`scripts/core/contracts.py`, Tier 1 — Always Available):**
   - Performs deterministic, zero-dependency checks for explicitly documented invariants:
     - JSON object structure, `schema_version` compatibility (`1.0.0`), required top-level fields, allowed enum values, and core field types.
     - **Semantic cross-field invariants** that JSON Schema alone does not express:
       - `UrlInventory`: crawlability/indexability consistency (e.g., `blocked_by_robots` cannot claim `indexable` or `noindex` from direct crawl alone without first-party `gsc_index_verdict`).
       - `SeoFinding`: `model_inference` cannot be `Confirmed` or `High`; `commercial_provider` cannot be `Confirmed`; `status == "suppressed"` requires non-empty `suppression_reason`.
       - `ActionPlan`: `risk == "High"` requires `approval_required is True`.
       - `PerformanceSnapshot`: `date_range.start_date <= date_range.end_date`.
   - **Explicit Non-Claim:** Layer 1 is **never** advertised as full JSON Schema Draft 2020-12 compliance.
3. **Layer 2 — Full Draft 2020-12 Validation (`jsonschema` Optional Extra, Tier 2 & Mandatory in CI):**
   - Installed via `pip install "optivance[validation]"` (or `[dev]`).
   - Uses `jsonschema.Draft202012Validator` (with `FormatChecker` where available) against `schemas/*.schema.json`.
   - When `jsonschema` is absent at runtime, `validate_schema_optional()` returns an explicit structured status (`status="unavailable"`, `validator="jsonschema"`) rather than silently succeeding.

### 4.2 SSRF Protection & Socket-Level DNS Pinning (ADR-002)

A pre-flight DNS lookup followed by a standard `urllib.request.urlopen()` call is **vulnerable to DNS rebinding (TOCTOU)** and **silently honors proxy environment variables**. Optivance v1.2 mandates the following design for Phase 3 (`scripts/core/url_safety.py` and `scripts/core/http_client.py`):

1. **Strict URL Validation:**
   - Parse with `urllib.parse.urlsplit`.
   - Allow ONLY `http` and `https` schemes.
   - Reject embedded credentials (`username` or `password` present in URL), empty hostnames, whitespace/control characters, and malformed ports.
   - Normalize internationalized hostnames via IDNA (`encode("idna").decode("ascii")`).
2. **Complete `A` and `AAAA` Resolution & IP Filtering:**
   - Resolve all addresses via `socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)`.
   - Reject if resolution returns zero addresses or if **any** returned IP is non-public.
   - Normalize IPv4-mapped IPv6 addresses (`ip.ipv4_mapped`) before checking.
   - Reject all: private (RFC 1918 / ULA `fc00::/7`), loopback (`127.0.0.0/8`, `::1`), link-local (`169.254.0.0/16`, `fe80::/10`), CGNAT (`100.64.0.0/10`), multicast, reserved, unspecified (`0.0.0.0/8`, `::`), NAT64 (`64:ff9b::/96`), 6to4 (`2002::/16`), Teredo (`2001::/32`), documentation ranges, and cloud metadata endpoints (`169.254.169.254`, `169.254.170.2`, `fd00:ec2::254`, `metadata.google.internal`, `metadata.goog`).
   - Cloud metadata hosts/IPs remain hard-blocked even when `OPTIVANCE_LOCAL_TARGETS` is configured for local test fixtures.
3. **Socket-Level DNS Pinning (No Re-Resolution):**
   - Do **not** use `urllib.request.urlopen()`.
   - Subclass `http.client.HTTPConnection` and `http.client.HTTPSConnection`:
     - Override `connect()` to open a raw TCP socket directly to `(pinned_ip, port)` via `socket.create_connection((pinned_ip, port), timeout=connect_timeout)`.
     - For HTTPS, wrap the connected socket via `ssl_context.wrap_socket(sock, server_hostname=original_host)` using `ssl.create_default_context()` (`check_hostname=True`, `verify_mode=ssl.CERT_REQUIRED`). This preserves **TLS SNI** and **X.509 hostname verification** against `original_host` while guaranteeing TCP connects strictly to `pinned_ip`.
     - Send explicit `Host: <original_host>[:port]` header (with standard port omitted).
4. **Redirect Hop Revalidation & Loop Protection:**
   - Follow HTTP `301`/`302`/`303`/`307`/`308` manually, hop by hop, up to `max_redirects` (default `10`).
   - Re-run full URL validation, DNS resolution, IP filtering, and socket pinning on **every** redirect hop.
   - Track visited normalized URLs to terminate redirect loops deterministically.
   - Strip sensitive headers (`Authorization`, `Cookie`) on cross-origin redirects.
   - Never apply `OPTIVANCE_LOCAL_TARGETS` to redirect hops.
5. **Proxy Environment Variable Handling:**
   - `http.client` does not automatically read `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, or `NO_PROXY`. Optivance MUST ignore ambient proxy environment variables by default so untrusted proxy config cannot bypass SSRF checks.
6. **Timeouts & Response Size Caps:**
   - Enforce separate connect timeout (default `5s`), socket read timeout (default `15s`), and streaming response size cap (default `10 MiB`).
7. **Documented Limitation & Future Tier 2 Alternative:**
   - Stdlib `http.client` is synchronous and HTTP/1.1-only. If Tier 2 ever introduces async or HTTP/2 fetching, it MUST use a custom transport/resolver (e.g., `httpx` custom `AsyncBaseTransport` or pinned socket connector) preserving identical IP pinning and SNI verification.
8. **Phase 2.2 Status:** Design & test fixtures only; implementation is deferred to Phase 3.

### 4.3 Robots.txt Compliance — RFC 9309 (ADR-003)

Python's `urllib.robotparser.RobotFileParser` does **not** satisfy RFC 9309: it uses first-match instead of longest-match precedence, lacks complete `*` and `$` handling, omits the 500 KiB size cap, and fetches URLs via `urllib.request` (bypassing SSRF pinning).

Therefore, Phase 4 MUST implement a clean-room RFC 9309 parser in stdlib Python consuming bytes fetched exclusively by Optivance's DNS-pinned `http_client.py`:

| Aspect | Required RFC 9309 Behavior | Notes / Limitations |
|---|---|---|
| **Supported Directives** | `User-agent`, `Allow`, `Disallow`, `Sitemap` | Non-standard `Crawl-delay` parsed as optional advisory metadata only; unsupported directives (`Noindex`, `Host`) ignored cleanly. |
| **User-Agent Group Selection** | Case-insensitive product-token match; most specific matching group wins; adjacent `User-agent` lines share rules; fallback to `*` group (RFC 9309 §2.2.1). | Product token extracted without version suffix (e.g., `Optivance-Audit` from `Optivance-Audit/0.1`). |
| **Allow / Disallow Precedence** | **Longest matching path rule wins**; on equal length, `Allow` wins over `Disallow` (RFC 9309 §2.2.2). | Explicitly tested against `urllib.robotparser` counterexamples. |
| **Wildcards & End Anchor** | `*` matches 0+ chars; trailing `$` anchors end of path (RFC 9309 §2.2.3). | Percent-encoding normalized for unreserved chars; path-prefix matching anchored at `/`. |
| **Sitemap Directives** | Collected globally across the entire file regardless of `User-agent` group. | Sitemap URLs still pass SSRF validation before fetching. |
| **Size Limit** | Enforce 500 KiB truncation ceiling (RFC 9309 §2.5 / Google guidance). | Truncation recorded in metadata. |
| **HTTP 2xx** | Parse UTF-8 text (stripping optional UTF-8 BOM). | Non-UTF-8 bytes decoded with `replace` and warning logged. |
| **HTTP 4xx (`404`, `410`, `403`, `401`)** | Treat as **allow all** (RFC 9309 §2.3.1.3). | HTTP status recorded in evidence. |
| **HTTP 5xx / Network Unreachable / Timeout** | Treat as **full disallow / unreachable** (fail-closed per RFC 9309 §2.3.1.4). | Crawlability set to `unreachable` or `unknown`, NEVER `crawlable`. |
| **Redirects** | Follow up to 5 redirect hops (each SSRF-validated); >5 hops or loop → unreachable/error. | Cross-host redirects allowed per RFC 9309 §2.3.1.2 only if SSRF-safe. |

### 4.4 Crawlability vs. Indexability Separation (ADR-004)

Crawlability and indexability are **strictly independent states**:
- **Crawlability** answers: *Can a compliant crawler fetch this URL?*
  - `crawlable` | `blocked_by_robots` | `unreachable` | `redirected` | `error` | `unknown`
- **Indexability** answers: *Based on observed indexing signals, is this URL eligible to be indexed?*
  - `indexable` | `noindex` | `canonicalized_elsewhere` | `non_200` | `unknown`

**Contract Update (`schemas/url-inventory.schema.json`):**
- In Phase 1 `DATA_CONTRACTS.md`, `indexability` included `"blocked"`. This conflated `robots.txt` crawl blocking with non-indexation.
- Per RFC 9309 and Google Search Central, a URL blocked by `robots.txt` **can still be indexed** (e.g., via external links), and a crawler blocked by `robots.txt` **cannot observe** `<meta name="robots" content="noindex">`.
- Therefore, v1.2 removes `"blocked"` from `UrlInventory.indexability`. When `crawlability == "blocked_by_robots"`, `indexability` MUST be `"unknown"` unless a first-party index inspection verdict (`gsc_index_verdict`) provides out-of-band evidence.

### 4.5 Orthogonal Confidence & Evidence Model (ADR-005)

Every `SeoFinding` carries four independent epistemic fields:
- **`severity`:** Impact/urgency if true (`Critical`, `High`, `Medium`, `Low`, `Informational`).
- **`confidence`:** Certainty of the observation (`Confirmed`, `High`, `Medium`, `Low`, `Hypothesis`, `Unknown`).
- **`evidence_source`:** Where the signal came from (`direct_http`, `rendered_dom`, `robots_txt`, `xml_sitemap`, `gsc_api`, `url_inspection_api`, `psi_crux_api`, `bing_api`, `analytics_api`, `commercial_provider`, `user_export`, `manual_observation`, `model_inference`).
- **`rule_provenance`:** Authority of the rule (`official_requirement`, `industry_practice`, `experimental`, `configurable_default`).

**Hard Rules Enforced in Code and Policy:**
1. **Missing Providers Never Increase Confidence:** Absence of Playwright, GSC, or commercial tools can only lower or cap confidence and MUST append an explicit entry to `evidence.limitations`.
2. **API Data Is Not Automatically `Confirmed`:**
   - First-party APIs (`gsc_api`, `url_inspection_api`, `psi_crux_api`, `bing_api`, `analytics_api`) carry freshness lag (e.g., GSC 2–3 days, URL Inspection indexed-state-only) and row truncation; confidence reflects data freshness and completeness, not merely API origin.
   - `commercial_provider` estimates (traffic, search volume, backlink counts) MUST NEVER be labeled `Confirmed`.
3. **Model Inference Ceiling:** Findings with `evidence_source == "model_inference"` MUST NEVER have `confidence` of `Confirmed` or `High` (maximum `Medium`, normally `Low` or `Hypothesis`).
4. **`Confirmed` Bar:** Requires direct deterministic verification (`direct_http`, `rendered_dom`, `robots_txt`, `xml_sitemap`, or verified first-party state) with non-empty `evidence.summary` and `verification_method`.

---

## 5. Repository Structure (Phase 2.2 Bootstrap vs. Future Phases)

Phase 2.2 creates the foundation skeleton only:
- Root governance & metadata (`README.md`, `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CHANGELOG.md`, `SOURCES.md`, `THIRD_PARTY_NOTICES`, `pyproject.toml`, and bootstrap placeholder `SKILL.md`).
- `schemas/` (all 5 JSON Schema Draft 2020-12 contracts).
- `scripts/core/` (`errors.py`, `serialization.py`, `contracts.py`, and CI validation scripts).
- `tests/` (`schemas/`, `contracts/`, `security/`, `structure/`).
- `.github/workflows/` (CI quality gates).
- `docs/` (`architecture.md`, `security.md`, `installation.md`, `development.md`).
- `research/phase-1/` (preserved untouched) and `research/phase-2/` (Phase 2.2 deliverables).

Production modules (`references/`, `agents/`, `scripts/discovery/`, `scripts/technical/`, `scripts/indexing/`, `scripts/validation/`, `scripts/monitoring/`, `scripts/reporting/`, `integrations/`, `adapters/`, `evals/`) are **intentionally omitted** in Phase 2.2 and deferred to Phases 3–8.
