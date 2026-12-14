# Optivance — Gap Analysis

**Research Date:** 2026-12-13  
**Purpose:** Identify what all four reference repositories (`marketingskills`, `claude-seo`, `B12Labs/skills` → `agentic-seo`, `semrush/skills`) collectively fail to solve, defining Optivance's defensible differentiation.

---

## 1. Systemic Gaps Across All Four Reference Projects

| # | Gap Area | Current State Across Reference Repos | Optivance Opportunity | Priority |
|---|---|---|---|---|
| **1** | **Unified Universal Data Contracts** | `marketingskills` and `semrush/skills` have no machine-readable schemas; `claude-seo` has ad-hoc per-script JSON (`audit-data.json`, SQLite drift DB); `agentic-seo` has loose dicts in `finding_verifier.py`. | Define 5 versioned JSON Schema Draft 2020-12 contracts (`WebsiteProfile`, `UrlInventory`, `SeoFinding`, `ActionPlan`, `PerformanceSnapshot`) used by every script, verifier, and report. | **P0** |
| **2** | **Strict Severity vs. Confidence Separation** | `claude-seo` mixes severity with pass/fail scores; `marketingskills` lacks structured confidence levels; `agentic-seo` has basic confidence downgrade; `semrush/skills` has prose provenance labels only. | Enforce orthogonal **Severity** (5 levels) × **Confidence** (6 levels) + **Rule Provenance** (4 tiers) + **Evidence Source** on every finding, verified programmatically before reporting. | **P0** |
| **3** | **Formal 4-Mode Execution Safety & Rollback** | `claude-seo` has a single Git-PR publish skill (`seo-publish`) and Claude-only hooks; `semrush/skills` and `marketingskills` only have prose warnings; `agentic-seo` has no execution safety state machine. | Implement a formal 4-mode operating policy (`Discovery`, `Strategy`, `Controlled Execution`, `Continuous Monitoring`) with mandatory approval gates for destructive/high-risk changes and structured rollback manifests. | **P0** |
| **4** | **Lightweight, Stdlib-First Cross-Agent Portability** | `claude-seo` requires 21 heavy Python deps (`playwright`, `weasyprint`, `lxml`, `matplotlib`, `numpy`) and `${CLAUDE_PLUGIN_ROOT}` launcher conventions; `marketingskills` uses Node CLIs + 53 separate skills; `semrush/skills` depends on Semrush MCP. | Ship a **single primary Agent Skill** with Python 3.11+ **standard-library-first** core scripts (zero mandatory pip installs, zero browser required, works in read-only sandboxes), with optional extras and thin client adapters (`universal`, `claude`, `codex`, `antigravity`). | **P0** |
| **5** | **Crawl-to-Indexation Lifecycle Correlation** | Crawling (`crawl_site.py`), sitemaps (`sitemap_discovery.py`), and GSC indexation (`gsc_inspect.py`) exist as disconnected scripts; none correlate URL discovery → crawlability → canonicalization → indexation → clicks in one inventory. | Build a unified `UrlInventory` correlation pipeline that joins sitemap URLs, crawled internal link graph, HTTP/robots/canonical status, and optional GSC URL Inspection/Analytics to pinpoint exact indexation drop-offs and orphan pages. | **P1** |
| **6** | **Provider-Agnostic Data Adapter Interface** | `claude-seo` has separate vendor scripts with inconsistent outputs; `semrush/skills` is locked to Semrush MCP; `marketingskills` has standalone JS CLIs. | Define a standard `ProviderAdapter` contract with normalized outputs, incremental caching, API budget tracking, rate-limit backoff, freshness timestamps, and ranked fallback ladders (free-first, paid-optional). | **P1** |
| **7** | **Controlled Ground-Truth SEO Benchmark Suite** | `marketingskills` benchmarks skill triggering (not SEO accuracy); `claude-seo` unit-tests scripts (not end-to-end finding precision/recall); `agentic-seo` and `semrush/skills` have zero benchmarks. | Build local deterministic test fixtures (static HTML, SPA/JS, broken links, canonical conflicts, robots errors, invalid schema, multilingual hreflang, redirect chains) with known ground truth to measure Precision, Recall, FPR, Evidence Completeness, and Token Cost. | **P1** |
| **8** | **Clean-Room MIT Licensing Integrity** | `claude-seo` mixes CC BY-SA 4.0 and CC BY 4.0 into MIT; `B12Labs/skills` bundles custom/unlicensed repos; `semrush/skills` is Apache-2.0. | Guarantee 100% clean-room MIT core with CI license-header scanning and explicit `SOURCES.md` + `THIRD_PARTY_NOTICES`. | **P0** |
| **9** | **Unified SEO + Organic Growth Loop** | `claude-seo`, `agentic-seo`, and `semrush/skills` stop at SEO diagnosis; `marketingskills` covers broad marketing (including paid ads/cold email/SMS) without deterministic technical SEO verification. | Connect evidence-verified SEO/GEO/AEO findings directly to ethical organic growth workflows (content intelligence, digital PR, linkable assets, distribution, CRO/SXO, experimentation) without scope-creeping into paid ads. | **P1** |
| **10** | **Incremental Auditing & CI Regression Gates** | Most audits re-crawl from scratch; only `claude-seo`'s `seo-drift` tracks single-URL baselines in SQLite, and `agentic-seo` has a basic shell pre-commit script. | Support incremental URL-inventory diffing and Git-friendly JSON snapshot comparisons so Optivance can run both interactively and in CI/CD pipelines to block SEO regressions before deployment. | **P2** |

---

## 2. Strategic Summary

No existing open-source project combines:
1. **Single-skill progressive disclosure** (avoiding host skill-listing truncation),
2. **Stdlib-first deterministic verification** with DNS-pinned SSRF protection,
3. **Strict 5-contract JSON schemas** separating Severity, Confidence, Rule Provenance, and Evidence Source,
4. **4-mode human-approved execution safety** with rollback manifests,
5. **Clean-room MIT governance**, and
6. **Ground-truth precision/recall benchmarking** across multiple AI agents.

Closing these gaps is the core product moat of **Optivance**.
