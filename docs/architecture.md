# Optivance Architecture Overview (`v1.0.0-rc.1`)

Optivance follows **Architecture Specification v1.2** (`research/phase-2/ARCHITECTURE_SPECIFICATION_V1.2.md`): **5 engines**, **26 modules**, **3 runtime tiers**, **5 JSON Schema Draft 2020-12 contracts**, and a **4-mode execution safety state machine**.

---

<p align="center"><img src="../assets/github/architecture-overview.svg" alt="Optivance five-engine architecture" width="100%" /></p>

## 1. End-to-End Data & Security Flow

```mermaid
flowchart LR
    U["User / AI Agent Host"] --> AD["Thin Agent Adapters (universal, claude, codex, antigravity)"]
    AD --> RT["Deterministic Intent Router (evals/routing_eval.py)"]
    RT --> CLI["Tier 1 CLI (optivance/__main__.py)"]
    CLI --> SEC["Engine 01: Security Core (url_safety, DNS-pinned SafeHTTPClient, Budgets, Cache, TrustBoundaries)"]
    SEC --> E2["Engine 02: Discovery & Technical SEO (RFC 9309 robots, XXE-safe sitemaps, BFS crawler, audits)"]
    E2 --> E3["Engine 03: Search, Content & GEO/AEO (keywords, SERP, clustering, briefs, AI readiness)"]
    E3 --> E4["Engine 04: Organic Growth (Link/PR, Repurposing, SXO/CRO, Experiments)"]
    E4 --> E5["Engine 05: Measurement & Reporting (Optional Providers, CSV, Snapshots/Drift, HTML/MD/JSON)"]
    E2 --> AG["Phase 3 AuditGate & Evidence Provenance"]
    E3 --> AG
    E4 --> AG
    AG --> E5
```

---

## 2. Five-Engine Module Map

| Engine | Modules & Locations |
|---|---|
| **01. Security & Execution Core** | `scripts/core/url_safety.py`, `http_client.py`, `budgets.py`, `cache.py`, `redaction.py`, `trust_boundaries.py`, `verify_findings.py`, `audit_gate.py`, `contracts.py`, `serialization.py`, `errors.py`, `license_guard.py`, `validate_skill.py` |
| **02. Discovery & Technical SEO** | `scripts/discovery/` (`robots_parser.py`, `sitemap_parser.py`, `sitemap_index.py`, `url_discovery.py`), `scripts/crawler/` (`crawl_site.py`, `html_extract.py`, `redirect_trace.py`, `link_graph.py`), `scripts/audits/` (`indexability.py`, `on_page.py`, `structured_data.py`, `hreflang.py`), `scripts/performance/cwv_evidence.py`, `scripts/rendering/render_page.py`, `scripts/reporting/technical_audit.py` |
| **03. Search, Content & AI Visibility** | `scripts/search/` (`keyword_research.py`, `serp_intelligence.py`, `competitor_analysis.py`), `scripts/content/` (`topic_clustering.py`, `site_architecture.py`, `content_strategy.py`, `content_audit.py`, `content_briefs.py`, `programmatic_content.py`, `multilingual_content.py`), `scripts/ai_visibility/` (`geo_analysis.py`, `answer_readiness.py`, `entity_consistency.py`, `ai_crawler_policy.py`), `scripts/reporting/opportunity_model.py` |
| **04. Organic Growth Intelligence** | `scripts/growth/` (`contracts.py`, `link_pr.py`, `distribution.py`, `sxo_cro.py`, `experiments.py`) |
| **05. Measurement, Integrations & Evaluation** | `integrations/` (`base.py`, `auth.py`, `google/{gsc,psi_crux,ga4}.py`, `bing/webmaster.py`, `optional/csv_import.py`), `scripts/monitoring/` (`drift_snapshot.py`, `drift_compare.py`), `scripts/reporting/render_report.py`, `adapters/` (`base.py`, `universal/`, `claude/`, `codex/`, `antigravity/`), `evals/` (`routing_eval.py`, `routing_heldout.json`, `benchmark_runner.py`, `fixtures/F01`–`F16`) |

---

## 3. Five Authoritative JSON Schema Contracts (`schemas/`)

1. `schemas/website-profile.schema.json`
2. `schemas/url-inventory.schema.json` (enforces independent `crawlability` vs. `indexability` per ADR-004)
3. `schemas/finding.schema.json` (enforces evidence provenance & confidence ceilings per ADR-005)
4. `schemas/action-plan.schema.json` (enforces approval & rollback contracts for write operations)
5. `schemas/performance-snapshot.schema.json` (normalizes search/analytics telemetry with freshness metadata)

---

## 4. Evidence, Provenance & Execution Safety Model

- **Epistemic Ceilings:** `model_inference` cannot claim `High` or `Confirmed`; commercial provider estimates cannot claim `Confirmed`; missing evidence fails closed.
- **Four Execution Modes:** `Discovery` (read-only default), `Strategy`, `Controlled Execution` (explicit `approved_by` required), and `Continuous Monitoring`.
- **Provider Isolation:** `ProviderRegistry` requires explicit opt-in (`enabled=True`), `FallbackLadder` degrades honestly (`live_provider` → `user_export` → `fresh_cache` → `local_analysis` → `unavailable`), and `QuotaTracker` never fabricates quota limits.
- **Benchmark & Cross-Agent Architecture:** `evals/benchmark_runner.py` runs 16 synthetic local fixtures with exact 1-to-1 maximum bipartite matching and real `AuditGate.evaluate_finding()` verification; `adapters/` provides thin wrappers delegating 100% of routing to `evals/routing_eval.py` and `SKILL.md`.
