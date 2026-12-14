# Optivance — Architecture Specification v1.1

**Version:** 1.1 (Revised from v1.0 Baseline following Phase 1 Research & Architecture Review)  
**Status:** Implementation-Ready Blueprint (Not Yet Implemented)  
**License:** MIT (Clean-Room Original Code & Documentation)  
**Standard:** Agent Skills Specification (`https://agentskills.io/specification`)

---

## 1. Architectural Mandate

Optivance v1.1 is a **single primary Agent Skill** (`optivance/`) with progressive-disclosure specialist references, a **Python 3.11+ standard-library-first** deterministic script core, a **unified provider-adapter layer**, **5 versioned JSON Schema data contracts**, and a **4-mode execution safety state machine**.

### Key Evolution from v1.0 → v1.1
1. Streamlined from 7 overlapping engines (76 modules) to **5 cohesive engines (26 modules)**.
2. Introduced **3 Runtime Execution Tiers** (Tier 0 Zero-Code/Read-Only, Tier 1 Stdlib Python, Tier 2 Optional Extras).
3. Added a mandatory shared **`scripts/core/`** runtime (DNS-pinned SSRF guard, robots-aware HTTP client, JSON contract serializer, cache, API budget ledger).
4. Elevated **Rule Provenance** (`official`, `industry`, `experimental`, `configurable`) alongside **Severity** and **Confidence**.
5. Replaced duplicated agent prompts with **4 thin optional role wrappers** in `agents/`.
6. Standardized stdout-first operation for read-only sandboxes and flat JSON/JSONL persistence in `.optivance/`.

---

## 2. Three-Tier Runtime Model

| Tier | Requirements | Capabilities | Confidence Ceiling |
|---|---|---|---|
| **Tier 0 (Zero-Code / Read-Only)** | Any Agent Skills-compatible LLM; no shell, no Python, no filesystem writes | Strategy, checklists, user-export analysis, manual review, copy/brief workflows | `Medium` (unless user supplies verified first-party exports) |
| **Tier 1 (Core Deterministic — Default)** | Python 3.11+ **standard library only** (zero `pip install`) | DNS-pinned HTTP fetch, `robots.txt` (RFC 9309), XML sitemaps, crawl/redirect/broken-link/hreflang/meta/JSON-LD extraction, finding verification, drift diffing, JSON/Markdown reporting | `Confirmed` for static/HTTP checks; `Medium` for JS-dependent DOM checks |
| **Tier 2 (Enhanced Optional)** | Optional `pip` extras (`beautifulsoup4`, `playwright`, `google-auth`, `google-api-python-client`, `jsonschema`) and/or free/paid API keys | Headless Chromium JS rendering, CWV/CrUX/PSI, GSC Analytics & URL Inspection, Bing Webmaster & IndexNow, optional commercial SEO adapters (Semrush/Ahrefs/DataForSEO) | `Confirmed` across static, rendered-DOM, and first-party search telemetry |

---

## 3. Five-Engine Modular Architecture (26 Modules)

### Engine 01 — Intelligence Core & Safety (4 Modules)
1. **Intent & Workflow Router (`SKILL.md`):** Classifies user request, selects operating mode (`Discovery`, `Strategy`, `Controlled Execution`, `Continuous Monitoring`), and loads only required `references/`.
2. **Site Profiler:** Builds/updates `WebsiteProfile` (site type, CMS/framework, locales, sitemaps, connected providers).
3. **Evidence & Provenance Policy:** Enforces orthogonal Severity, Confidence, Rule Provenance, and Evidence Source rules.
4. **Safety & Execution Policy:** Enforces mode boundaries, prompt-injection isolation, SSRF protection, credential isolation, approval gates, and rollback manifests.

### Engine 02 — Discovery & Technical SEO (7 Modules)
5. **URL Discovery & Sitemap Analysis:** Sitemap/index parsing (50k URL / 50 MB limits), robots.txt (RFC 9309), and URL inventory construction.
6. **Crawling, Redirects & Link Graph:** Rate-limited crawling, redirect chains/loops, broken links, crawl depth, and orphan-page detection.
7. **Indexability & Canonicalization:** HTTP status, meta/header robots directives, `rel="canonical"` conflicts, and crawl-to-indexation lifecycle correlation.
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
*(Paid advertising management, cold email, and SMS campaigns are explicitly out of scope.)*

### Engine 05 — Measurement, Verification & Execution (5 Modules)
22. **First-Party & Optional Analytics:** GSC Search Analytics, URL Inspection, PSI/CrUX, Bing Webmaster, GA4/Matomo, and normalized `PerformanceSnapshot`.
23. **Independent Verification & Honesty Gate:** Deterministic deduplication, contradiction suppression, confidence capping, and fail-closed blocking of invented metrics or placeholders.
24. **Prioritization & Action Planning:** Transparent ICE/RICE-like internal scoring (Impact × Confidence × Reach / Effort × Risk) producing `ActionPlan` with approval & rollback fields; zero fabricated traffic/ranking forecasts.
25. **Controlled Execution & Rollback:** Dry-run diffs, backup snapshots, Git branch/PR generation or CMS patch specs, post-change validation, and one-step rollback instructions.
26. **Drift & Regression Monitoring:** Baseline snapshots and deterministic diffing (`CRITICAL`/`WARNING`/`INFO`) for continuous monitoring and CI/CD gates.

---

## 4. Revised Repository Architecture (v1.1)

```text
optivance/
├── SKILL.md                           # Primary Agent Skill (name: optivance, <=500-char desc, routing table)
├── README.md
├── LICENSE                            # MIT License
├── CONTRIBUTING.md                    # Clean-room MIT contributor rules
├── CODE_OF_CONDUCT.md
├── SECURITY.md                        # Vulnerability disclosure + SSRF/safety policy
├── CHANGELOG.md
├── SOURCES.md                         # Official docs URLs & verification dates
├── THIRD_PARTY_NOTICES                # Optional dependencies & standards notices
├── pyproject.toml                     # Python >=3.11; ZERO mandatory deps; optional [html,browser,google,validation]
│
├── references/                        # Progressive-disclosure Markdown knowledge modules
│   ├── core/                          # intake, profiling, evidence-policy, fallback-policy, safety
│   ├── technical/                     # discovery, crawling, indexing, on-page, schema, cwv, js-seo, hreflang
│   ├── search-content/                # keywords, serp, competitors, architecture, content-audit, programmatic
│   ├── geo-aeo/                       # ai-crawlers, google-ai-features, aeo-patterns, llms-txt-evidence
│   ├── growth/                        # link-building, digital-pr, distribution, sxo-cro, experiments
│   └── measurement-execution/         # analytics, prioritization, execution-rollback, drift-monitoring
│
├── agents/                            # Optional thin role wrappers (<=40 lines each, no duplicated prose)
│   ├── technical-auditor.md
│   ├── content-ai-analyst.md
│   ├── growth-strategist.md
│   └── independent-verifier.md
│
├── scripts/
│   ├── core/                          # Stdlib-only shared runtime (url_safety, http_client, contracts, cache, budget, cli)
│   ├── discovery/                     # robots_check.py, sitemap_parse.py, crawl_site.py, redirect_trace.py
│   ├── technical/                     # page_audit.py, schema_extract.py, hreflang_check.py, link_check.py
│   ├── indexing/                      # lifecycle_correlate.py
│   ├── validation/                    # verify_findings.py, audit_gate.py
│   ├── monitoring/                    # drift_snapshot.py, drift_compare.py
│   └── reporting/                     # render_report.py (Markdown + optional standalone HTML)
│
├── integrations/                      # Unified ProviderAdapter interface
│   ├── base.py                        # ProviderAdapter ABC, FallbackLadder, QuotaTracker
│   ├── google/                        # gsc.py, url_inspection.py, psi.py, ga4.py
│   ├── bing/                          # webmaster.py, indexnow.py
│   └── optional/                      # csv_import.py, semrush_adapter.py, ahrefs_adapter.py, dataforseo_adapter.py
│
├── schemas/                           # JSON Schema Draft 2020-12 contracts
│   ├── website-profile.schema.json
│   ├── url-inventory.schema.json
│   ├── finding.schema.json
│   ├── action-plan.schema.json
│   └── performance-snapshot.schema.json
│
├── assets/                            # Report templates, sample JSON-LD templates (Agent Skills spec aligned)
├── adapters/                          # Thin client-specific glue (universal, claude, codex, antigravity)
├── evals/                             # Synthetic benchmark fixtures, ground truth, routing evals
├── tests/                             # pytest unit, security (SSRF), contract, and integration tests
└── docs/                              # architecture.md, installation.md, modules.md, integrations.md, security.md, benchmarking.md
```

---

## 5. Standard 12-Step Audit Workflow

1. **Intake & Mode Lock** → Confirm target, scope, and operating mode (default: `Discovery` / `Strategy`).
2. **Profiling** → Load or generate `WebsiteProfile` (`.optivance/website-profile.json` or stdout).
3. **Discovery** → Parse `robots.txt`, sitemaps, and crawl seed URLs into `UrlInventory`.
4. **Evidence Collection** → Run Tier 1 (and available Tier 2) checks with SSRF/rate-limit guards; log any failed branches.
5. **Specialist Analysis** → Load only matching `references/` modules for detected issues and user goals.
6. **Independent Verification** → Run `verify_findings.py` + `audit_gate.py` (dedup, contradiction check, confidence capping, anti-hallucination gate).
7. **Prioritization** → Rank verified findings by Impact, Confidence, Reach, Effort, and Risk.
8. **Action Planning** → Generate `ActionPlan` with explicit `approval_required`, `validation_procedure`, and `rollback_instructions`.
9. **Approval Gate** → Pause for explicit human authorization before any `Controlled Execution` change.
10. **Controlled Execution** → Apply authorized changes (with backup/Git branch).
11. **Post-Change Validation** → Re-run deterministic checks on modified URLs/files.
12. **Drift Monitoring** → Save baseline snapshot and track subsequent changes over time.
