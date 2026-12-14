# Optivance — Prioritized Implementation Roadmap

**Version:** 1.0 (Aligned to Architecture Specification v1.1)  
**Current Status:** Phase 1 & Phase 2.1 Complete — **Production Implementation Has NOT Started.**

---

## Phase-by-Phase Execution Plan

### Phase 2.2 — Repository Bootstrap & Contracts (P0 — Week 1)
- Initialize clean-room MIT repository (`LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SOURCES.md`, `THIRD_PARTY_NOTICES`, `pyproject.toml` with zero mandatory dependencies).
- Publish all 5 JSON Schema Draft 2020-12 files in `schemas/`.
- Build CI checks: schema validation, Agent Skills spec validator, and license-header guard (blocking CC BY-SA/GPL/unlicensed imports).
- **Exit Criteria:** Valid empty skeleton passing CI and Agent Skills spec validation.

### Phase 3 — Core Skill & Shared Stdlib Runtime (P0 — Weeks 2–3)
- Author primary `SKILL.md` (`name: optivance`, ≤500-char description, 12-step workflow, 4-mode safety policy, Intent → Reference routing table).
- Author `references/core/` (`intake.md`, `evidence-policy.md`, `fallback-policy.md`, `safety.md`).
- Implement `scripts/core/` in Python 3.11+ stdlib only:
  - `url_safety.py` (DNS-pinned SSRF protection + `OPTIVANCE_LOCAL_TARGETS`)
  - `http_client.py` (robots-aware, rate-limited, honest User-Agent fetcher)
  - `contracts.py` (schema serialization & validation)
  - `cache.py`, `budget.py`, `cli.py` (stdout-first read-only support)
- Implement `scripts/validation/verify_findings.py` and `audit_gate.py` (fail-closed honesty & deduplication gate).
- **Exit Criteria:** Tier 0 and Tier 1 core runtime passing unit + SSRF security tests.

### Phase 4 — Discovery & Technical SEO Engine (P0 — Weeks 4–6)
- Implement Tier 1 stdlib scripts: `robots_check.py`, `sitemap_parse.py`, `crawl_site.py`, `redirect_trace.py`, `page_audit.py`, `schema_extract.py`, `hreflang_check.py`, `link_check.py`, `lifecycle_correlate.py`.
- Author `references/technical/` (8 modules) and `assets/` templates.
- Add optional Tier 2 Playwright rendering helper (`render_page.py` — strictly optional, graceful fallback to Tier 1 with confidence capping).
- **Exit Criteria:** Full Tier 1 technical audit works end-to-end with zero paid APIs and zero `pip install`.

### Phase 5 — Search, Content & AI Visibility (GEO / AEO) Engine (P1 — Weeks 7–8)
- Author `references/search-content/` (keywords, SERP, 4-type competitors, architecture/clustering, Information-Gain & E-E-A-T auditing, programmatic/multilingual safeguards).
- Author `references/geo-aeo/` (AI crawler matrix separating training vs. search bots, Google AI Overviews/AI Mode official guidance, extractable answer patterns, evidence-based `/llms.txt` guidance).
- Author 4 thin optional role wrappers in `agents/` (`technical-auditor`, `content-ai-analyst`, `growth-strategist`, `independent-verifier`).
- **Exit Criteria:** Complete Tier 0/1 search, content, and GEO/AEO workflows with verified official citations.

### Phase 6 — Organic Growth Intelligence Engine (P1/P2 — Week 9)
- Author `references/growth/` (`link-building.md`, `digital-pr.md`, `distribution.md`, `sxo-cro.md`, `experiments.md`).
- Enforce ethical guardrails (no paid link schemes, no automated disavow recommendations, no paid ads scope creep).
- **Exit Criteria:** Growth workflows linked directly to verified `SeoFinding` and `ActionPlan` contracts.

### Phase 7 — Integrations, Monitoring & Reporting (P1 — Weeks 10–11)
- Implement `integrations/base.py` (`ProviderAdapter` + `FallbackLadder` + `QuotaTracker`).
- Implement core free adapters: `integrations/google/` (GSC Search Analytics, URL Inspection, PSI/CrUX, GA4), `integrations/bing/` (Webmaster, IndexNow), and `integrations/optional/csv_import.py`.
- Implement `scripts/monitoring/drift_snapshot.py`, `drift_compare.py`, and `scripts/reporting/render_report.py` (Markdown + standalone HTML).
- Add thin client adapters in `adapters/` (`universal`, `claude` [including optional hooks], `codex`, `antigravity`).
- **Exit Criteria:** Missing integrations degrade cleanly; drift diffing and reporting pass contract validation.

### Phase 8 — Benchmarking, Security Audit & Cross-Agent Testing (P0 Gate — Weeks 12–13)
- Build all 16 local ground-truth fixtures (`evals/fixtures/F01..F16`) and `evals/benchmark_runner.py`.
- Build held-out routing evals (`evals/routing/`).
- Run security test suite (SSRF, DNS rebinding, prompt injection, credential isolation, Mode 3 approval enforcement).
- Execute cross-agent validation across ≥2 distinct Agent Skills-compatible environments.
- **Exit Criteria:** Precision ≥90%, Recall ≥85%, Control FPR 0%, Evidence Completeness 100%, Safety 100%, Routing ≥90%.

### Phase 9 — Open-Source v1.0 Release (Week 14)
- Complete `docs/` (`architecture.md`, `installation.md`, `modules.md`, `integrations.md`, `security.md`, `benchmarking.md`).
- Conduct human legal & security sign-off on `LICENSE`, `SOURCES.md`, `THIRD_PARTY_NOTICES`.
- Tag and publish `v1.0.0`.
