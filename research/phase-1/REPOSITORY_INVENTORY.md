# Optivance — Repository Inventory

**Research Date:** 2026-12-13  
**Phase:** Phase 1 — Research & Knowledge Extraction  
**Inspection Method:** Direct shallow `git clone --depth 1` into an isolated temporary scratch directory; zero modifications to source repositories.

---

## 1. Inspected Reference Repositories Summary

| ID | Project | Repository URL | Branch | Exact Commit SHA | Last Commit Date | Total Files | `SKILL.md` Count | Agent `.md` Count | Scripts / CLIs | Root License |
|---|---|---|---|---|---|---:|---:|---:|---:|---|
| **A** | Corey Haines — Marketing Skills | `https://github.com/coreyhaines31/marketingskills` | `main` | `64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1` | `2026-12-11 10:26:58 -0800` | 955 | 53 | 0 | 11 repo scripts + Node CLI wrappers in `tools/clis/` | MIT |
| **B** | AgriciDaniel — Claude SEO | `https://github.com/AgriciDaniel/claude-seo` | `main` | `ab9fe9f15fc835683e1b22cb78ffa6547cfe6bf6` | `2026-12-13 14:50:56 +0000` | 669 | 41 (29 core + 12 ext) | 24 (20 core + 4 ext) | 75 core scripts + extension scripts + 4 hooks | MIT (mixed: CC BY 4.0 & CC BY-SA 4.0 embedded) |
| **C** | B12Labs — Skills (Aggregator) / `agentic-seo` | `https://github.com/B12Labs/skills` | `main` | `dba5858480240029bd2e82636f0b1d025f47f855` | `2026-04-14 21:50:52 -0500` | 11,818 (monorepo) / **91 (`skills/agentic-seo`)** | 1,235 (monorepo) / **1 primary + 16 sub-skill docs (`agentic-seo`)** | 1,033 (monorepo) / **10 (`agentic-seo`)** | **33 scripts (`agentic-seo/scripts/`)** | MIT root (mixed across 25 vendored collections); `agentic-seo` is MIT |
| **D** | Semrush — Skills | `https://github.com/semrush/skills` | `main` | `019ab369403c0e816707edae6194fa3bb47dfcd0` | `2026-10-20 15:58:43 +0200` | 13 | 8 | 0 | 0 | Apache-2.0 + `NOTICE` |

---

## 2. Repository A: `coreyhaines31/marketingskills`

- **Commit:** `64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1` (`main`)
- **Top-level layout:** `.agents/`, `.claude-plugin/`, `.codex-plugin/`, `.github/`, `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `LICENSE`, `README.md`, `VERSIONS.md`, `docs/`, `evals/`, `partners.json`, `scripts/`, `skills/`, `tests/`, `tools/`, `validate-skills-official.sh`, `validate-skills.sh`
- **File distribution:** `skills/` (479 files, 53 skills, 306 reference files), `tools/` (233 files including `REGISTRY.md`, `PARTNERS.md`, `SETUP.md`, `tools/clis/*.js`, `tools/integrations/*.md`, `tools/aisa/`), `tests/` (186 files), `evals/` (15 files), `scripts/` (11 files).
- **SEO & Organic Growth-relevant skills (17 of 53):**
  - Core SEO/AI SEO: `seo-audit`, `ai-seo`, `schema`, `site-architecture`, `programmatic-seo`, `link-building`, `content-strategy`
  - Competitive & Research: `competitors`, `competitor-profiling`, `customer-research`, `reverse-engineer-marketing`
  - Organic Growth & CRO: `public-relations`, `community-marketing`, `social`, `referrals`, `launch`, `free-tools`, `lead-magnets`, `directory-submissions`, `copywriting`, `copy-editing`, `cro`, `ab-testing`, `analytics`, `attribution`, `conversion-tracking`
- **Supported Agent Environments:** Multi-client manifests (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `AGENTS.md`, `CLAUDE.md`).
- **Testing & Evaluation Infrastructure:**
  - `validate-skills.sh` and `validate-skills-official.sh` (Agent Skills spec validation)
  - `scripts/trigger-eval.mjs` + `evals/triggers/` (`prompts.json`, `heldout.json`, `heldout2.json`, `heldout3.json`, `heldout4.json`) — empirical skill-trigger accuracy benchmark.
  - `scripts/tool-awareness-eval.mjs` + `evals/tool-awareness/`
  - `scripts/check-hidden-content.mjs`, `scripts/check-json-duplicates.mjs`, `scripts/check-versions.mjs`
  - `tests/` (186 files, including `test_skill_packaging.py`)
- **Dependencies:** Node.js for CLI wrappers and validation scripts; Python for packaging tests; zero mandatory runtime database.

---

## 3. Repository B: `AgriciDaniel/claude-seo`

- **Commit:** `ab9fe9f15fc835683e1b22cb78ffa6547cfe6bf6` (`main`, v2.7.1)
- **Top-level layout:** `.agents/`, `.claude-plugin/`, `.codex-plugin/`, `.devcontainer/`, `.github/`, `AGENTS.md`, `CHANGELOG.md`, `CITATION.cff`, `CLAUDE.md`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `CONTRIBUTORS.md`, `LICENSE`, `PRIVACY.md`, `README.md`, `SECURITY.md`, `agents/`, `assets/`, `data/`, `docs/`, `extensions/`, `hooks/`, `install.ps1`, `install.sh`, `pyproject.toml`, `requirements.txt`, `schema/`, `screenshots/`, `scripts/`, `skills/`, `tests/`, `uninstall.ps1`, `uninstall.sh`, `uv.lock`.
- **Core Skills (`skills/`, 29 directories, 176 files):**
  `seo` (hub), `seo-agentic`, `seo-audit`, `seo-backlinks`, `seo-bing`, `seo-cluster`, `seo-competitor-pages`, `seo-content`, `seo-content-brief`, `seo-dataforseo`, `seo-drift`, `seo-ecommerce`, `seo-flow` (41 prompts, CC BY 4.0), `seo-geo`, `seo-google`, `seo-hreflang`, `seo-image-gen`, `seo-images`, `seo-local`, `seo-maps`, `seo-page`, `seo-plan`, `seo-posthog`, `seo-programmatic`, `seo-publish`, `seo-schema`, `seo-shopify`, `seo-sitemap`, `seo-sxo`, `seo-technical`.
- **Specialist Agents (`agents/`, 20 core files + 4 extension agents):**
  `seo-agentic`, `seo-backlinks`, `seo-cluster`, `seo-content`, `seo-dataforseo`, `seo-drift`, `seo-ecommerce`, `seo-flow`, `seo-geo`, `seo-google`, `seo-image-gen`, `seo-local`, `seo-maps`, `seo-performance`, `seo-posthog`, `seo-schema`, `seo-sitemap`, `seo-sxo`, `seo-technical`, `seo-visual`.
- **Scripts (`scripts/`, 75 files):**
  - Security & runtime: `url_safety.py` (2,222 lines, DNS-pinned SSRF protection), `runtime.py`, `portability_check.py`, `profile_paths.py`, `claude-seo` launcher, `release_sign.py`, `verify_release.py`
  - Discovery & crawling: `crawl_site.py`, `fetch_page.py`, `render_page.py`, `parse_html.py`, `sitemap_discovery.py`, `transport_check.py`, `browser_proxy.py`
  - Technical & performance: `page_checks.py`, `pagespeed_check.py`, `crux_history.py`, `lcp_subparts.py`, `preload_check.py`, `unlighthouse_run.py`, `unlighthouse_http_proxy.cjs`
  - Schema, images, content: `schema_generate.py`, `schema_ecommerce_validate.py`, `image_duplicates.py`, `iptc_ai_label.py`, `content_quality.py`, `content_humanize.py`, `content_verify.py`, `metadata_template.py`, `consistency_check.py`
  - AI/Agentic & validation: `agentic_check.py`, `agentic_fix.py`, `agent_ux_check.py`, `lighthouse_agentic.py`, `ucp_check.py`, `validate_audit_data.py` (1,397 lines)
  - Drift & monitoring: `drift_baseline.py`, `drift_compare.py`, `drift_history.py`, `drift_report.py`, `domain_history.py`, `seo_updates.py`
  - Integrations & search data: `google_auth.py`, `google_properties.py`, `google_report.py`, `gsc_query.py`, `gsc_inspect.py`, `ga4_report.py`, `indexing_notify.py`, `keyword_planner.py`, `nlp_analyze.py`, `youtube_search.py`, `bing_webmaster.py`, `indexnow_submit.py`, `commoncrawl_graph.py`, `moz_api.py`, `keyword_discover.py`, `keywordseverywhere_api.py`, `serp_overlap.py`, `backlinks_auth.py`, `validate_backlink_report.py`, `verify_backlinks.py`, `matomo_auth.py`, `matomo_report.py`, `dataforseo_costs.py`, `dataforseo_merchant.py`, `dataforseo_normalize.py`, `shopify_crawl.py`, `shopify_env.py`, `parasite_risk.py`, `gbp_deprecation_lint.py`.
- **Hooks (`hooks/`, 4 files):** `hooks.json`, `pretool-guard.py` (991 lines), `run-python-hook.js`, `validate-schema.py`.
- **Extensions (`extensions/`, 11 optional extensions, 90 files):** `ahrefs`, `banana` (image gen), `bing-webmaster`, `dataforseo`, `firecrawl`, `matomo`, `posthog`, `profound`, `seranking`, `shopify`, `unlighthouse`.
- **Dependencies (`pyproject.toml`):** Python `>=3.11`, 21 packages (`beautifulsoup4`, `requests`, `idna`, `lxml`, `lxml_html_clean`, `playwright`, `urllib3`, `trafilatura`, `htmldate`, `courlan`, `matplotlib`, `numpy`, `weasyprint`, `openpyxl`, `pillow`, `google-api-python-client`, `google-auth`, `google-auth-httplib2`, `PySocks`, `google-analytics-data`, `google-ads`). Managed via `uv.lock`.
- **Testing Infrastructure:** `tests/` contains 234 files (pytest unit/security/contract tests).

---

## 4. Repository C: `B12Labs/skills` (Focus: `skills/agentic-seo/`)

- **Commit:** `dba5858480240029bd2e82636f0b1d025f47f855` (`main`)
- **Critical Structural Discovery:** `B12Labs/skills` is a **11,818-file monorepo aggregator** that vendors 25 upstream skill collections into `skills/` (including mirrors of `claude-seo`, `anthropics/skills`, `wshobson/agents`, `alirezarezvani/claude-skills`, `superdesign`, `glm-skills`, etc.).
- **Target Module (`skills/agentic-seo/`):**
  - **Provenance:** Vendored fork of `claude-seo` with `.upstream-sha` = `337069435d16c68071523f488841b882e35d9767` and dual copyright (`Copyright (c) 2026 Bhanu Namikaze`, `Copyright (c) 2026 agricidaniel`).
  - **Files (91 total):**
    - 1 primary `SKILL.md` (352 lines)
    - 16 sub-skill docs in `resources/skills/`: `seo-aeo`, `seo-article`, `seo-audit`, `seo-competitor-pages`, `seo-content`, `seo-geo`, `seo-github`, `seo-hreflang`, `seo-images`, `seo-links`, `seo-page`, `seo-plan`, `seo-programmatic`, `seo-schema`, `seo-sitemap`, `seo-technical`
    - 10 specialist agents in `resources/agents/`: `seo-content`, `seo-github-analyst`, `seo-github-benchmark`, `seo-github-data`, `seo-performance`, `seo-schema`, `seo-sitemap`, `seo-technical`, **`seo-verifier`**, `seo-visual`
    - 10 references in `resources/references/` + `resources/schema/templates.json` + 11 templates in `resources/templates/`
    - 33 scripts in `scripts/`: notably **`finding_verifier.py`**, `broken_links.py`, `duplicate_content.py`, `redirect_checker.py`, `robots_checker.py`, `security_headers.py`, `hreflang_checker.py`, `indexnow_checker.py`, `internal_links.py`, `link_profile.py`, `llms_txt_checker.py`, `entity_checker.py`, `readability.py`, `social_meta.py`, `article_seo.py`, `competitor_gap.py`, `gsc_checker.py`, `pagespeed.py`, `fetch_page.py`, `parse_html.py`, `validate_schema.py`, `capture_screenshot.py`, `analyze_visual.py`, `generate_report.py`, `pre_commit_seo_check.sh`, plus 8 GitHub SEO scripts (`github_*.py`).
  - **Testing Infrastructure:** No automated test suite inside `skills/agentic-seo/`.

---

## 5. Repository D: `semrush/skills`

- **Commit:** `019ab369403c0e816707edae6194fa3bb47dfcd0` (`main`)
- **Total Files:** 13 (`.gitignore`, `CONTRIBUTING.md`, `LICENSE`, `NOTICE`, `README.md`, plus 8 skill folders each containing 1 `SKILL.md`).
- **Skills (8):**
  1. `backlink-audit/SKILL.md` (208 lines)
  2. `competitor-gap/SKILL.md` (213 lines)
  3. `content-brief/SKILL.md` (240 lines)
  4. `internal-link-audit/SKILL.md` (182 lines)
  5. `keyword-research/SKILL.md` (258 lines)
  6. `schema-markup/SKILL.md` (236 lines)
  7. `serp-analysis/SKILL.md` (235 lines)
  8. `technical-seo-audit/SKILL.md` (214 lines)
- **Scripts / Agents / Tests / References:** 0 scripts, 0 agents, 0 tests, 0 reference files.
- **Dependencies:** Pure Markdown instruction sets designed around the official Semrush MCP server (`discovery -> get_report_schema -> execute_report`), with explicit fallback ladders when MCP is unavailable.
