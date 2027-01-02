# Changelog

All notable changes to **Optivance** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- README (English and Arabic) is short and visual; details moved to `docs/features.md`, `docs/commands.md` and `docs/benchmarks.md`.

### Fixed
- A site that is offline, blocks crawlers or returns only errors no longer gets a health index of 100. The GUI says it could not be read, and audit commands exit with `SITE_NOT_READ` and no score.
- `monitor watch` raises one critical `site_not_read` alert when the site is down and keeps the last good snapshot, so changes made during the outage are still found afterwards.

## [1.5.0-beta.1] — Beta: Agency workflow, changes & migrations

Version moves from `1.3.0-beta.1` to `1.5.0-beta.1` (PEP 440 `1.5.0b1`): roadmap batches v1.4 and v1.5 in one release.

### Added
- **Fix proposals** (`scripts/agency/fixes.py`, `fixes suggest|apply|revert`): ten fix types with cause (EN/AR), before/after and code. `apply` works on a local folder of HTML files only, for named ids with `--approved-by`; each edit has a log entry and a backup, and files that changed since are never overwritten.
- **Tasks** (`scripts/agency/tasks.py`, `tasks`): synced from audits, never auto-closed, reopened when an issue returns; formula-safe CSV export.
- **Knowledge base** (`scripts/agency/knowledge.py`, `kb`) and **project comparison** (`scripts/agency/compare.py`, `projects compare`, JSON or HTML).
- **White-label** (`scripts/reporting/branding.py`): heading and accent colors with readable text, contact details, optional work plan (`include_tasks`), and no tool name unless `show_powered_by` is on.
- **Migration assistant** (`scripts/changes/migration.py`, `migrate snapshot|map|check|rules|compare`).
- **Competitor changes** (`scripts/changes/competitor_watch.py`, `competitors watch`).
- **Change impact** (`scripts/changes/impact.py`, `changes timeline|log`) and **SEO experiments** (`scripts/changes/experiments.py`, `experiments`). Performance needs the owner's dated Search Console export; missing or partial windows are reported as unavailable.
- **JavaScript pages** (`scripts/changes/js_pages.py`, `js scan|compare`). No browser is run on remote sites.
- GUI: **Fixes** and **Tasks** tabs. Tasks are kept in `~/.optivance` (or `OPTIVANCE_HOME`).

### Fixed
- Monthly client reports and `monitor watch` treated an issue as new *and* resolved when only the count in its title changed ("104 image(s)" to "98 image(s)"). Issues now have a stable identity; older saved summaries still compare correctly.
- The site name was guessed as "Home" from titles like "Home | Site", which affected generated schema.
- Arabic output no longer fails on Windows consoles and pipes that are not UTF-8.


## [1.3.0-beta.1] — Beta: Structure & links, redesigned GUI

Version moves from `1.2.0-beta.1` to `1.3.0-beta.1` (PEP 440 `1.3.0b1`). Second batch of the free roadmap.

### Added
- **`structure audit` command** (`scripts/reporting/structure_links.py`): the six checks below on one bounded crawl; JSON or Markdown; `--only`, `--log`, `--schema-dir`. Also inside `audit` (`structure_summary`), the GUI and client reports.
- **Internal link suggestions** (`scripts/audits/internal_links.py`): a target is suggested when >= 75% of its title/H1 topic words appear in the source's own text (template words on most pages removed); same language only; listing and utility pages excluded as sources; max 3 per source and 5 per target; weak pages (0-1 inbound links) with ready suggestions; vague anchor text (EN/AR).
- **Schema generator** (`scripts/audits/schema_generator.py`): Organization/WebSite on home pages, BlogPosting for articles (declared dates and authors only), Product with offer placeholders, BreadcrumbList from crawled parent pages, FAQPage from answered question headings (with Google's current FAQ scope note), AboutPage/ContactPage; `FILL_IN` placeholders; required-property check.
- **Topical authority map** (`scripts/content/topical_authority.py`): topics from shared title/H1 terms (brand, modifier and template words removed), hub page, hub coverage, link density, isolated pages, sub-topics and gap candidates.
- **Crawl budget** (`scripts/audits/crawl_budget.py`): wasted share of fetched URLs, internal links to redirects, byte-identical pages, and a bounded common/combined access-log parser with per-bot hits labelled "claimed by user-agent".
- **E-E-A-T evidence** (`scripts/content/eeat.py`): About/Contact/privacy/editorial/author pages from crawled pages and links, authors from JSON-LD, `<meta name="author">` or bylines, declared dates and external sources per article. Site findings need 2+ article pages.
- **Content quality** (`scripts/content/content_quality.py`): near-duplicate pages after removing template words, question headings without a direct answer, skipped heading levels, thin articles (short and no lists, tables or images).
- Shared page signals (`scripts/content/page_signals.py`): home and language roots, listing pages (section indexes, archives, `/desks/`, `/series/`), article detection, distinctive words.
- HTML extractor: `<meta name="author">` and `<link rel="author">`.
- **Redesigned GUI** (`scripts/gui/ui_html.py`): dark Optivance identity, health ring, severity bar, issue search, tabs for Stores & content, Structure & links (link suggestions, topic map, E-E-A-T checklist, copy-ready schema with clipboard fallback) and AI; still a single file with no external assets.

### Changed
- Cannibalization brand detection also treats title segments repeated across pages ("Topic | Brand") as brand words.
- Freshness skips home and listing pages, which embed other pages' dates.


## [1.2.0-beta.1] — Beta: Stores & content

Version moves from `1.1.0-beta.1` to `1.2.0-beta.1` (PEP 440 `1.2.0b1`). First batch of the free roadmap.

### Added
- **`store audit` command** (`scripts/reporting/store_content.py`): runs the six checks below on one bounded crawl; JSON or Markdown output; `--only`, `--image-checks`, `--gsc-csv`. The same checks run inside `audit`, the GUI and client reports (`store_content_summary` in the audit JSON).
- **E-commerce SEO** (`scripts/audits/ecommerce.py`): product/category detection (Product markup, `og:type=product`, URL patterns); Product without markup; offers missing price/currency/availability; rating without a count; out-of-stock/discontinued summary; the same product on several URLs without one canonical; product canonicals pointing at the home or a category; product pages without a canonical; missing or reused descriptions. No findings on sites with no product pages.
- **Faceted navigation** (`scripts/audits/faceted_navigation.py`): parameter roles (filter, sort, view, pagination, session, tracking); indexable multi-filter URLs; filter/sort pages duplicating their base page; reordered filter duplicates and many-combination crawl traps; session IDs and tracking parameters in internal links. Reads raw hrefs because the crawler normalizes parameter order.
- **Pagination** (`scripts/audits/pagination.py`): `?page=N` and `/page/N/` series; pages 2+ canonicalizing to page 1; missing `<a href>` to the next page; unreachable series pages; `#page=N` fragments. rel=next/prev is reported, never required.
- **Image SEO** (`scripts/audits/image_seo.py`): file-name and generic alt text, repeated alt text, image sizes from a bounded HEAD sample through the budgeted SSRF-safe client, BMP/TIFF formats, lazy-loaded first image, image-heavy pages without lazy loading.
- **Content freshness** (`scripts/content/freshness.py`): dates only from JSON-LD, `<meta>`, `<time>` and sitemap `lastmod`; stale articles, past years in titles, past-year and figure sentences to review, inverted publish/update dates, undated articles, and an update queue with a published priority formula.
- **Keyword cannibalization** (`scripts/content/cannibalization.py`): groups same-topic, same-intent pages (brand and role words removed, series pages with their own topic word kept apart), picks the page to keep and suggests redirect, merge or retarget. Groups are `cannibalization_candidate` until the owner's Search Console rows (landing page + query) show shared queries; the finding then cites `user_export`/`gsc_api` evidence. The sign-in message is included in English and Arabic.
- HTML extractor: publication/update dates from `<meta>` (`meta_dates`) and `<link rel=next/prev>` (`pagination_links`).
- `TechnicalAuditReport.sitemap_lastmod` (in memory, not serialized) and `run_technical_audit(..., image_size_checks=, store_content_checks=)`.

### Changed
- F12 benchmark manifest allows the new Informational "no publish or update date" finding (the fixture's Article markup has no dates). Benchmarks remain 16/16 with 100% precision and recall.

### Documentation
- Roadmap for the next five free batches (`v1.2`–`v1.6`) in `docs/roadmap/ROADMAP.md` and `ROADMAP.ar.md`, linked from both READMEs. Features that need the user's own (free) account are marked 🔑 and state that the user must sign in to use them.

## [1.1.0-beta.1] — Beta: Arabic intelligence, competitors, AI visibility, monitoring, clients, GUI

Optivance is now labelled **beta**. Version moves from `1.0.0-rc.2` to `1.1.0-beta.1` (PEP 440 `1.1.0b1`).

### Added
- **Arabic query intelligence** (`scripts/search/arabic_seo.py`, `keywords arabic`): deep orthographic folding (hamza seats, alef maqsura, taa marbuta, Persian letters, Arabic-Indic digits, diacritics, tatweel), conservative light stemming that keeps loanwords intact, an Arabic/English concept lexicon (سيو = SEO, ويب سايت = موقع), Egyptian/Gulf/Levantine/MSA dialect markers, searcher need (information / product / service) mapped onto the existing intent labels, and meaning-based query groups that never merge "how do I do it" with "who can do it for me".
- **Deep competitor analysis** (`scripts/search/competitor_deep.py`, `competitors deep`): per-site page profiles, topic gaps via language-independent concept terms, page-type gaps, structure comparison against competitor medians, internal-link hubs, and content opportunities with evidence URLs. Ranking gaps are computed only from a `--rankings` CSV/JSON in which every row names its source; rows without one are rejected.
- **AI answer-engine readiness** (`scripts/ai_visibility/ai_discoverability.py`, `geo discoverability`): engine-to-crawler mapping (ChatGPT, Gemini/AI Overviews, Claude, Perplexity, Copilot), per-page robots checks, nosnippet/max-snippet blocks, raw-HTML content, question-led sections with direct answers, sources, dates, authors, structured data, FAQ pages and `llms.txt`. Article-only checks are skipped on listing pages.
- **AI Tracker** (`scripts/ai_visibility/ai_tracker.py`, `geo tracker init|record|run|report`, `geo visibility`): evidence-required observations, citation decided from cited URLs (not typed claims), per-platform and per-prompt rates against the previous period, competitor citations, optional OpenAI Responses (web search) and Gemini (Google Search grounding) runs with saved response hashes.
- **Change monitoring** (`scripts/monitoring/site_watch.py`, `monitor watch`): snapshots with important pages always re-fetched, alerts for missing/non-indexable pages, title/H1/canonical/meta changes, redirects, content shrinkage, new broken links, indexable-page drops and new Critical/High findings; `--fail-on` exit code 3.
- **Multi-site client portfolio** (`scripts/clients/portfolio.py`, `clients init|run`): sequential audits, month-over-month comparison, white-label Arabic (RTL) or English HTML reports with agency and client logos, PDF through headless Edge/Chrome, and a portfolio overview.
- **Issue prioritization and health index** (`scripts/reporting/prioritize.py`): explainable P1-P4 priorities.
- **Local GUI** (`scripts/gui/`, `gui`): loopback-only web interface with token and Host checks.
- Crawler policy table: `Claude-SearchBot`, `Claude-User`, `Perplexity-User`.
- HTML extractor: lead text per H2-H4 section, list/table counts, `<time datetime>` values.
- `run_technical_audit(..., extra_seed_urls=...)` and an in-memory `crawl` on `TechnicalAuditReport` (not serialized).

### Fixed
- **Void elements in hidden regions (word count):** `scripts/crawler/html_extract.py` no longer counts HTML void elements (`input`, `img`, `br`, `meta`, …) as open tags. A `hidden`/`aria-hidden` region containing one (such as a hidden search modal with an `<input>`) previously never closed, so every word after it was dropped; real articles of ~2,000 words were reported as 69.

### Added
- **`--sitemap`, `--max-depth`, `--max-seconds` for `content audit` and `geo analyze`:** sitemap page URLs seed the crawl, so pages linked only from deep pagination are analyzed. Defaults (`--max-depth 2`, `--max-seconds 120`) keep the previous behaviour.
  - `--sitemap` must be on the target origin, and nested sitemaps on other origins are skipped (`discover_sitemaps_from_url(..., allowed_origins=...)`).
  - At most 20 sitemap files and `--max-pages` seed URLs are used (with their `lastmod`); fetch failures, truncation and warnings are reported under `sitemap_seeding` in the JSON output.
  - `--max-depth` must be >= 0 and `--max-seconds` a finite number > 0.

## [1.0.0-rc.2] — Real-World Validation Remediation

### Fixed
- **OPT-01 (Full-Page Word Count):** Added streaming O(1)-memory `visible_text_word_count` in `scripts/crawler/html_extract.py` (excluding `<script>`, `<style>`, `<noscript>`, `<template>`, and `hidden`/`aria-hidden="true"`, preserving Arabic/Unicode and split inline nodes) while keeping `visible_text_sample` bounded at 4,000 chars; updated `scripts/content/content_audit.py` to use full-page word counts.
- **OPT-02 (HTML Transfer-Size Semantics):** Replaced misleading `html_transfer_bytes` with `decoded_html_bytes`, `compression_negotiated`, `requested_encoding="identity"`, and `transfer_size_note` in `scripts/performance/cwv_evidence.py`.
- **OPT-03 (Primary Language Selection):** Updated `scripts/reporting/technical_audit.py` to prefer the seed page's valid `html[lang]`, falling back to frequency across HTTP 200 pages and seed text detection instead of alphabetical sorting.
- **OPT-04 (Sitemap Discovery Fallback):** Added bounded conventional fallback to `/sitemap.xml` and `/sitemap_index.xml` when `robots.txt` omits `Sitemap:`, recording `discovery_source`, `attempted` outcomes, warnings, and one sitewide Informational finding if none is found.
- **OPT-05 (`--allow-local-targets` Usability & Safety):** Narrowly scoped `--allow-local-targets` to the exact initial seed `host:port` via `build_scoped_local_target()` without weakening DNS pinning, metadata blocking, or redirect validation; surfaced `seed_policy_blocked` warnings and non-zero exit code when 0 pages are fetched due to policy rejection.
- **OPT-06 (Entity Consistency Not-Evaluated):** Updated `scripts/ai_visibility/entity_consistency.py` and `scripts/ai_visibility/geo_analysis.py` (`GEO_SCORE_VERSION = "1.1.0"`) to return `consistent=None`, `status="not_evaluated"`, `reason="insufficient_entities"` when zero brand/org entities are observed and compute GEO scores dynamically against `evaluated_max_points`.

### Added
- **F1 (Missing Hreflang on Multilingual Sites):** Added multilingual locale-path group detection in `scripts/audits/hreflang.py` emitting one aggregated `Medium`/`Medium` finding per credible multilingual group lacking reciprocal hreflang.
- **F2 (Missing Canonical Tags):** Added aggregated sitewide `Informational` finding in `scripts/audits/indexability.py` for indexable HTTP 200 pages lacking HTML and HTTP Link canonical declarations.
- **F3 (Date Context & Structured Data in Technical Audit):** Surfaced `content_signals_summary` across `TechnicalAuditReport` JSON, Markdown, and standalone HTML renderers (`render_report.py`).
- **Phase D (Bounded-Crawl Orphan Aggregation):** Aggregated unverified orphan candidates into one `Informational` sitewide summary finding when bounded crawl coverage is incomplete.
- **Phase E (Version Consistency):** Unified version `1.0.0-rc.2` (`1.0.0rc2`) across `optivance/__init__.py`, `pyproject.toml`, `SKILL.md`, and CLI `--version`.

## [1.0.0-rc.1] — Release Candidate (Engineering Closure)

### Added — Phase 9 (Finalization, GitHub Preparation & Release Candidate)
- Standardized repository hygiene with `.gitattributes`, `.editorconfig`, hardened `.gitignore`, GitHub issue/PR templates (`.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`), and expanded CI CLI smoke checks in `.github/workflows/ci.yml`.
- Completed open-source documentation suite: rewritten `README.md`, `docs/installation.md`, `docs/quickstart.md`, `docs/architecture.md`, and `docs/limitations.md`.
- Prepared release candidate artifacts (`v1.0.0-rc.1` / PEP 440 `1.0.0rc1`): `docs/release/RELEASE_NOTES_v1.0.0-rc.1.md`, `docs/release/RELEASE_CHECKLIST.md`, and `docs/release/release_checklist.json`.
- Prepared visual branding and launch handoff briefs (non-finalized, pending owner review): `docs/branding/BRAND_IDENTITY_BRIEF.md`, `docs/launch/LAUNCH_CONTENT_DRAFTS.md` (English + Egyptian Arabic + platform drafts + FAQ), and `docs/launch/PROJECT_LANDING_PAGE_BRIEF.md`.
- Completed benchmark validity remediation (`P7-REVIEW-01` exact 1-to-1 bipartite matching & `P7-REVIEW-02` real Phase 3 `AuditGate.evaluate_finding()` verification accounting) with 10 regression tests in `tests/phase7/test_benchmark_validity.py`.
- Produced final Phase 9 QA, security, license, dependency, GitHub readiness, and release-candidate reports under `reports/phase-9/`.

## [Unreleased]

## [1.5.0-beta.1] — Beta: Agency workflow, changes & migrations

Version moves from `1.3.0-beta.1` to `1.5.0-beta.1` (PEP 440 `1.5.0b1`): roadmap batches v1.4 and v1.5 in one release.

### Added
- **Fix proposals** (`scripts/agency/fixes.py`, `fixes suggest|apply|revert`): ten fix types with cause (EN/AR), before/after and code. `apply` works on a local folder of HTML files only, for named ids with `--approved-by`; each edit has a log entry and a backup, and files that changed since are never overwritten.
- **Tasks** (`scripts/agency/tasks.py`, `tasks`): synced from audits, never auto-closed, reopened when an issue returns; formula-safe CSV export.
- **Knowledge base** (`scripts/agency/knowledge.py`, `kb`) and **project comparison** (`scripts/agency/compare.py`, `projects compare`, JSON or HTML).
- **White-label** (`scripts/reporting/branding.py`): heading and accent colors with readable text, contact details, optional work plan (`include_tasks`), and no tool name unless `show_powered_by` is on.
- **Migration assistant** (`scripts/changes/migration.py`, `migrate snapshot|map|check|rules|compare`).
- **Competitor changes** (`scripts/changes/competitor_watch.py`, `competitors watch`).
- **Change impact** (`scripts/changes/impact.py`, `changes timeline|log`) and **SEO experiments** (`scripts/changes/experiments.py`, `experiments`). Performance needs the owner's dated Search Console export; missing or partial windows are reported as unavailable.
- **JavaScript pages** (`scripts/changes/js_pages.py`, `js scan|compare`). No browser is run on remote sites.
- GUI: **Fixes** and **Tasks** tabs. Tasks are kept in `~/.optivance` (or `OPTIVANCE_HOME`).

### Fixed
- Monthly client reports and `monitor watch` treated an issue as new *and* resolved when only the count in its title changed ("104 image(s)" to "98 image(s)"). Issues now have a stable identity; older saved summaries still compare correctly.
- The site name was guessed as "Home" from titles like "Home | Site", which affected generated schema.
- Arabic output no longer fails on Windows consoles and pipes that are not UTF-8.


## [1.3.0-beta.1] — Beta: Structure & links, redesigned GUI

Version moves from `1.2.0-beta.1` to `1.3.0-beta.1` (PEP 440 `1.3.0b1`). Second batch of the free roadmap.

### Added
- **`structure audit` command** (`scripts/reporting/structure_links.py`): the six checks below on one bounded crawl; JSON or Markdown; `--only`, `--log`, `--schema-dir`. Also inside `audit` (`structure_summary`), the GUI and client reports.
- **Internal link suggestions** (`scripts/audits/internal_links.py`): a target is suggested when >= 75% of its title/H1 topic words appear in the source's own text (template words on most pages removed); same language only; listing and utility pages excluded as sources; max 3 per source and 5 per target; weak pages (0-1 inbound links) with ready suggestions; vague anchor text (EN/AR).
- **Schema generator** (`scripts/audits/schema_generator.py`): Organization/WebSite on home pages, BlogPosting for articles (declared dates and authors only), Product with offer placeholders, BreadcrumbList from crawled parent pages, FAQPage from answered question headings (with Google's current FAQ scope note), AboutPage/ContactPage; `FILL_IN` placeholders; required-property check.
- **Topical authority map** (`scripts/content/topical_authority.py`): topics from shared title/H1 terms (brand, modifier and template words removed), hub page, hub coverage, link density, isolated pages, sub-topics and gap candidates.
- **Crawl budget** (`scripts/audits/crawl_budget.py`): wasted share of fetched URLs, internal links to redirects, byte-identical pages, and a bounded common/combined access-log parser with per-bot hits labelled "claimed by user-agent".
- **E-E-A-T evidence** (`scripts/content/eeat.py`): About/Contact/privacy/editorial/author pages from crawled pages and links, authors from JSON-LD, `<meta name="author">` or bylines, declared dates and external sources per article. Site findings need 2+ article pages.
- **Content quality** (`scripts/content/content_quality.py`): near-duplicate pages after removing template words, question headings without a direct answer, skipped heading levels, thin articles (short and no lists, tables or images).
- Shared page signals (`scripts/content/page_signals.py`): home and language roots, listing pages (section indexes, archives, `/desks/`, `/series/`), article detection, distinctive words.
- HTML extractor: `<meta name="author">` and `<link rel="author">`.
- **Redesigned GUI** (`scripts/gui/ui_html.py`): dark Optivance identity, health ring, severity bar, issue search, tabs for Stores & content, Structure & links (link suggestions, topic map, E-E-A-T checklist, copy-ready schema with clipboard fallback) and AI; still a single file with no external assets.

### Changed
- Cannibalization brand detection also treats title segments repeated across pages ("Topic | Brand") as brand words.
- Freshness skips home and listing pages, which embed other pages' dates.


### Added — Merged Phase 7 + Phase 8 (Measurement, Integrations, Monitoring, Benchmarking & Cross-Agent Validation)
- Implemented Module 7.1 Provider Integration Foundation (`integrations/base.py`, `integrations/auth.py`): `ProviderAdapter`, 5-tier `FallbackLadder`, `QuotaTracker` with optional JSON persistence, opt-in `ProviderRegistry`, and least-privilege OAuth 2.0 read-only credential helpers.
- Implemented Module 7.2 Optional Authorized Integrations: `integrations/google/gsc.py` (Search Analytics normalized to `PerformanceSnapshot` + URL Inspection), `integrations/google/psi_crux.py` (strictly separated field CrUX vs lab Lighthouse CWV), `integrations/google/ga4.py` (explicit conversion event configuration), `integrations/bing/webmaster.py` (`BingWebmasterAdapter` + `ExecutionMode.CONTROLLED_EXECUTION`-gated `IndexNowAdapter`), and zero-dependency `integrations/optional/csv_import.py` (6 dataset types, strict column validation, CSV formula-injection defense).
- Implemented Module 7.3 Monitoring & Drift Detection (`scripts/monitoring/drift_snapshot.py`, `drift_compare.py`) with SHA-256 tamper verification, incompatible provider/date-range rejection, and non-causation drift alerts.
- Implemented Module 7.4 Safe Multi-Format Report Generation (`scripts/reporting/render_report.py`) producing redacted Markdown, JSON, and XSS-safe standalone HTML (CSP `default-src 'none'`, zero external assets).
- Implemented Module 7.5 Thin Portable Agent Adapters (`adapters/`: `universal`, `claude`, `codex`, `antigravity`) and 45-case held-out routing evaluation (`evals/routing_eval.py`, `evals/routing_heldout.json`).
- Implemented Module 7.6 Benchmark & Evaluation Framework (`evals/benchmark_runner.py`) and all 16 local ground-truth fixtures (`evals/fixtures/F01/` through `F16/`).
- Extended Tier 1 CLI (`providers`, `import csv`, `monitor`, `report render`, `benchmark`, `eval routing`, `compat validate`), CI workflows, tests (`tests/phase7/`), and reports (`reports/phase-7/`).

### Added — Phase 6 (Organic Growth Intelligence — Engine 04)
- Implemented Module 6.1 Ethical Link Building & Digital PR Intelligence (`scripts/growth/link_pr.py`) with spam-scheme rejection, URL/IP safety checks, prompt-injection detection, and human-reviewable draft-only outreach.
- Implemented Module 6.2 Organic Distribution & Content Repurposing (`scripts/growth/distribution.py`) supporting 8 derivative formats, strict lifecycle transitions, Arabic dialect preservation, and zero auto-publishing.
- Implemented Module 6.3 SXO & CRO Intelligence (`scripts/growth/sxo_cro.py`) integrating Phase 4/5 evidence, conversion path & accessibility checks (honest WCAG limitations), prioritized CRO recommendations, testable hypotheses, and `AuditGate`-validated `SeoFinding` export.
- Implemented Module 6.4 Organic Growth Experimentation (`scripts/growth/experiments.py`) with 9-state lifecycle governance, 18-field experiment contracts, decomposable prioritization, honest result interpretation, and portable JSON `LearningRepository`.
- Added Phase 6 stdlib structural contracts (`scripts/growth/contracts.py`), extended Tier 1 CLI (`python -m optivance growth ...`), Phase 6 unit/integration/security tests (`tests/phase6/`), CI gates, and integrated self-audit reports (`reports/phase-6/`).

### Added — Phase 5 (Search Intelligence, Content Strategy & AI Visibility Engine)
- Implemented Arabic/English keyword research, normalization, search intent classification, clustering, and explainable opportunity modeling (`scripts/search/keyword_research.py`).
- Implemented authorized SERP observation ingestion (`scripts/search/serp_intelligence.py`) and bounded public competitor gap analysis (`scripts/search/competitor_analysis.py`).
- Implemented topic clustering (`scripts/content/topic_clustering.py`), site architecture & internal linking (`scripts/content/site_architecture.py`), content auditing & inventory (`scripts/content/content_audit.py`), content briefs (`scripts/content/content_briefs.py`), and strategy orchestration (`scripts/content/content_strategy.py`).
- Implemented programmatic SEO safeguards (`scripts/content/programmatic_content.py`) and Arabic/English multilingual safeguards (`scripts/content/multilingual_content.py`).
- Implemented GEO/AEO answer readiness (`scripts/ai_visibility/answer_readiness.py`), entity consistency (`scripts/ai_visibility/entity_consistency.py`), AI crawler policy classification (`scripts/ai_visibility/ai_crawler_policy.py`), external AI citation observation ingestion, and decomposable readiness analysis (`scripts/ai_visibility/geo_analysis.py`).
- Implemented unified dependency-aware opportunity prioritization (`scripts/reporting/opportunity_model.py`), extended Tier 1 CLI (`optivance/__main__.py`), official rule references (`references/search_content/RULES_REFERENCE.md`), Phase 5 test suites (`tests/phase5/`), CI gates, and `reports/phase-5/`.

### Added — Phase 4 (Technical Intelligence Foundation)
- Implemented clean-room RFC 9309 `robots.txt` parser (`scripts/discovery/robots_parser.py`) per ADR-003.
- Implemented XXE-safe XML sitemap & bounded gzip parser (`scripts/discovery/sitemap_parser.py`), recursive sitemap index traversal (`scripts/discovery/sitemap_index.py`), and URL normalization/deduplication (`scripts/discovery/url_discovery.py`).
- Implemented bounded, robots-aware BFS crawler (`scripts/crawler/crawl_site.py`), fault-tolerant stdlib HTML signal extractor (`scripts/crawler/html_extract.py`), redirect tracer (`scripts/crawler/redirect_trace.py`), and link graph analyzer (`scripts/crawler/link_graph.py`).
- Implemented technical SEO audit modules: indexability & canonicalization (`scripts/audits/indexability.py`), on-page & media (`scripts/audits/on_page.py`), structured data (`scripts/audits/structured_data.py`), and hreflang (`scripts/audits/hreflang.py`).
- Implemented Core Web Vitals & local technical performance evidence foundation (`scripts/performance/cwv_evidence.py`) and optional SSRF-isolated Playwright rendering helper (`scripts/rendering/render_page.py`).
- Implemented unified technical audit orchestrator, deterministic deduplication/prioritization, Markdown/JSON reporting (`scripts/reporting/technical_audit.py`), and zero-dependency Tier 1 CLI (`python -m optivance audit ...`).
- Added official technical rule references (`references/technical/RULES_REFERENCE.md`), Phase 4 test suites (`tests/phase4/`), CI Phase 4 gates, and `reports/phase-4/`.

### Added — Phase 3 (Security & Execution Core — Production Foundation)
- Implemented zero-dependency Tier 1 SSRF defense and URL validation (`scripts/core/url_safety.py`) per ADR-002.
- Implemented synchronous, DNS-pinned, proxy-isolated, bounded HTTP/1.1 client (`scripts/core/http_client.py`).
- Implemented deterministic resource budgets (`scripts/core/budgets.py`) and origin-isolated, credential-safe LRU response cache (`scripts/core/cache.py`).
- Implemented secret/credential redaction (`scripts/core/redaction.py`) and prompt-injection trust-boundary isolation (`scripts/core/trust_boundaries.py`).
- Implemented epistemic finding verification (`scripts/core/verify_findings.py`) and independent `AuditGate` with the 4-mode execution safety state machine (`scripts/core/audit_gate.py`).
- Added adversarial security test suites in `tests/security/` and Phase 3 security/architecture documentation in `docs/` and `reports/phase-3/`.
- Extended `.github/workflows/ci.yml` with explicit security regression tests and `-W error` zero-dependency enforcement.

### Added — Phase 2.2 (Architecture Hardening & Repository Bootstrap)
- Hardened Architecture Specification v1.2 (`research/phase-2/ARCHITECTURE_SPECIFICATION_V1.2.md`) and Architecture Decisions Record (`research/phase-2/ARCHITECTURE_DECISIONS.md`).
- Bootstrapped clean-room MIT repository structure, governance files (`LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `SOURCES.md`, `THIRD_PARTY_NOTICES`), and `pyproject.toml` (Python >=3.11, zero mandatory runtime dependencies).
- Published five JSON Schema Draft 2020-12 data contracts in `schemas/`:
  - `website-profile.schema.json`
  - `url-inventory.schema.json`
  - `finding.schema.json`
  - `action-plan.schema.json`
  - `performance-snapshot.schema.json`
- Added minimal standard-library foundation contract utilities (`scripts/core/errors.py`, `scripts/core/serialization.py`, `scripts/core/contracts.py`) plus CI quality gate scripts (`scripts/core/license_guard.py`, `scripts/core/validate_skill.py`).
- Added bootstrap placeholder `SKILL.md` for Agent Skills specification validation (not a functional production skill).
- Added GitHub Actions CI workflow (`.github/workflows/ci.yml`) and foundation test suites (`tests/schemas/`, `tests/contracts/`, `tests/security/`, `tests/structure/`).

### Changed — Pre-Release Contract Hardening (ADR-004 & ADR-006)
- **UrlInventory (`schemas/url-inventory.schema.json`):** Removed `"blocked"` from the `indexability` enum (now `["indexable", "noindex", "canonicalized_elsewhere", "non_200", "unknown"]`) to enforce strict separation between crawlability (`blocked_by_robots`) and indexability. Pre-release breaking change relative to Phase 1 draft `DATA_CONTRACTS.md`; `schema_version` remains `"1.0.0"` prior to `v1.0.0` release.
- **Nested Contract Strictness:** Added `"additionalProperties": false` to structured nested objects across all five schemas while keeping intentional open extension maps (`WebsiteProfile.metadata`, `SeoFinding.evidence.measured_values`) open.
