---
name: optivance
description: Open-source SEO, GEO, AEO & Organic Growth Intelligence for AI agents (v1.5.2-beta.1, beta). Zero-dependency Python 3.11+ core covering technical SEO, Arabic query intelligence, competitor gaps, AI answer-engine readiness and AI Tracker, monitoring, client reports (HTML/PDF), local GUI, stores & content (e-commerce, facets, freshness, cannibalization), structure & links (internal links, schema generator, topics, E-E-A-T), tasks, fix proposals, migrations, and F01-F16 benchmarks.
license: MIT
compatibility: Requires Python 3.11+ standard library for Tier 1 technical SEO, search, content, GEO/AEO, organic growth, monitoring, reporting, and local benchmarking workflows.
metadata:
  version: "1.5.2-beta.1"
  status: beta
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
- **v1.1 beta additions:** `keywords arabic` (hamza/taa-marbuta folding, سيو=SEO bridging, Egyptian/Gulf/Levantine/MSA dialect, information/product/service need, meaning groups), `competitors deep` (topic, page-type, structure and internal-link gaps; ranking gaps only from a source-attributed `--rankings` file), `geo discoverability` / `geo visibility` / `geo tracker` (readiness kept separate from observed, evidence-backed AI citations), `monitor watch` (scheduled change alerts), `clients run` (10-20+ sites, month-over-month, white-label HTML/PDF), and `gui` (local web interface).
- **v1.2 beta additions:** `store audit` (also inside `audit`/GUI/client reports): e-commerce SEO (Product markup, offers, duplicates, out-of-stock, canonicals, descriptions), faceted navigation (indexable multi-filter URLs, duplicates, session/tracking params, crawl traps), pagination (canonicals, next-page links, unreachable pages), image SEO (alt quality, bounded HEAD size sample, formats, lazy loading), content freshness (site-declared dates only, past-year/figure sentences, priority queue) and keyword cannibalization (keep/redirect/merge/retarget; confirmed only from the owner's Search Console rows via `--gsc-csv`).
- **v1.3 beta additions:** `structure audit` (also inside `audit`/GUI/client reports): internal link suggestions (same-language, template words removed, vague anchors), schema generator (copy-ready JSON-LD from page data, `FILL_IN` placeholders, required-property check, `--schema-dir`), topical authority map (hubs, cohesion, gap candidates), crawl budget (waste share, links to redirects, exact duplicates, optional `--log` access-log import, user-agent claimed), E-E-A-T evidence (about/contact/privacy/editorial, authors, dates, sources; no scoring) and content quality (near-duplicates, unanswered question headings, heading skips, thin articles). Redesigned local GUI.
- **v1.4-v1.5 beta additions (`scripts/agency/`, `scripts/changes/`):** `fixes` (before/after proposals; `apply` edits a local HTML folder only, for named ids with `--approved-by`, logged and revertible; never run it without the user's explicit approval), `tasks`, `kb`, `projects compare`, `migrate` (snapshot, map, check, rules, compare), `competitors watch`, `changes`, `experiments` (performance only from the owner's dated Search Console export, never proof of cause) and `js` (raw vs user-saved rendered HTML).
- **Tier 1 CLI (`optivance/__main__.py`):** `audit`, `keywords`, `topics`, `competitors`, `content`, `geo`, `opportunities`, `growth`, `providers`, `import csv`, `monitor`, `report render`, `clients`, `store`, `structure`, `tasks`, `kb`, `projects`, `fixes`, `migrate`, `changes`, `experiments`, `js`, `gui`, `benchmark`, `eval routing`, and `compat validate`.
- **Official Rule References:** [Technical Rules](references/technical/RULES_REFERENCE.md) & [Search/Content/GEO Rules](references/search_content/RULES_REFERENCE.md).

## Beta Scope (`v1.5.2-beta.1`)

Optivance is in **beta**: features are implemented and tested locally, but interfaces and report formats may still change before a stable release. Live third-party OAuth host testing, live AI-API tracker runs (mock-tested only), and CMS execution plugins remain outside this beta.
