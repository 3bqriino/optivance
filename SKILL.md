---
name: optivance
description: Open-source SEO, GEO, AEO & Organic Growth Intelligence for AI agents (v1.0.0-rc.2). Zero-dependency Tier 1 Python 3.11+ core covering Security, Technical SEO, Search/Content/GEO, Organic Growth, Optional Providers, Drift Monitoring, Reporting, and F01-F16 Benchmarks.
license: MIT
compatibility: Requires Python 3.11+ standard library for Tier 1 technical SEO, search, content, GEO/AEO, organic growth, monitoring, reporting, and local benchmarking workflows.
metadata:
  version: "1.0.0-rc.2"
  status: release-candidate
  architecture_version: "1.2"
---

# Optivance — Modular SEO, GEO/AEO, Organic Growth & Measurement Skill

Optivance runs in **Discovery Mode (read-only)** by default using zero mandatory third-party dependencies and zero paid APIs. No automatic outreach, publishing, or live website mutation is permitted without explicit human authorization.

## Implemented Tier 1 Capabilities (Phases 3–8)

- **Engine 01 — Security & Execution Core (`scripts/core/`):** Socket-level DNS-pinned HTTP/1.1 client, SSRF defense, proxy isolation, budgets, safe cache, secret redaction, prompt-injection trust boundaries, finding verification, and 4-mode `AuditGate`.
- **Engine 02 — Discovery & Technical SEO (`scripts/discovery/`, `scripts/crawler/`, `scripts/audits/`, `scripts/performance/`):** Clean-room RFC 9309 `robots.txt` parser, XXE-safe XML/gzip sitemaps, bounded BFS crawler, link graph, indexability, on-page, structured data, hreflang, and local performance evidence.
- **Engine 03 — Search, Content & AI Visibility (`scripts/search/`, `scripts/content/`, `scripts/ai_visibility/`):** Arabic/English keyword research & intent, authorized SERP ingestion, bounded competitor gap analysis, topic clustering, site architecture, content auditing, briefs, programmatic & multilingual safeguards, GEO/AEO readiness, AI crawler policy, and external AI citation observations.
- **Engine 04 — Organic Growth Intelligence (`scripts/growth/`):** Ethical link qualification & Digital PR angles, content repurposing & distribution planning (preserving Arabic dialect register), SXO/CRO assessment, and 9-state growth experimentation with a portable JSON `LearningRepository`.
- **Engine 05 — Measurement, Integrations & Evaluation (`integrations/`, `scripts/monitoring/`, `scripts/reporting/render_report.py`, `adapters/`, `evals/`):** Provider-neutral `ProviderAdapter` + 5-tier `FallbackLadder` + `QuotaTracker`, optional OAuth/API adapters (GSC, PSI/CrUX, GA4, Bing Webmaster, approval-gated IndexNow, stdlib CSV importer), SHA-256 integrity-verified monitoring snapshots & drift comparison, XSS-safe Markdown/HTML/JSON reports, thin client adapters (`universal`, `claude`, `codex`, `antigravity`), held-out routing evaluation, and all 16 local ground-truth fixtures (`F01`–`F16`).
- **Tier 1 CLI (`optivance/__main__.py`):** `audit`, `keywords`, `topics`, `competitors`, `content`, `geo`, `opportunities`, `growth`, `providers`, `import csv`, `monitor`, `report render`, `benchmark`, `eval routing`, and `compat validate`.
- **Official Rule References:** [Technical Rules](references/technical/RULES_REFERENCE.md) & [Search/Content/GEO Rules](references/search_content/RULES_REFERENCE.md).

## Release Candidate Scope (`v1.0.0-rc.2`)

All five engines and 26 architectural modules are implemented and verified locally for Tier 1 stdlib execution. Public GitHub publishing, visual branding finalization, live third-party OAuth host testing, and controlled CMS execution plugins remain outside this release candidate.
