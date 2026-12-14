# Optivance — Phase 7 Provider Integration Report

## 1. Architecture Overview

`integrations/base.py` establishes a provider-neutral contract so vendor-specific payloads never leak into Optivance core logic:

- **`ProviderAdapter`:** Standardizes `provider_id`, `capabilities`, `requires_auth`, `read_only`, `health_check()`, and `execute(operation, params) -> ProviderResponse`.
- **`FallbackLadder`:** Deterministic 5-tier resolution (`live_provider` -> `user_export` -> `fresh_cache` -> `local_analysis` -> explicit `unavailable`), never substituting fabricated metrics for missing providers.
- **`QuotaTracker`:** Thread-safe request, daily-limit, remaining-quota, and HTTP 429 `retry_after_seconds` tracking with optional portable JSON persistence; never invents unknown quota limits.
- **`ProviderRegistry`:** Explicit opt-in registration; importing an adapter never activates it.

## 2. Implemented Optional Adapters

| Adapter | File | Auth Mode | Capabilities | Epistemic & Safety Guarantees |
|---|---|---|---|---|
| **Google Search Console** | `integrations/google/gsc.py` | OAuth 2.0 (`webmasters.readonly`) | `search_analytics`, `url_inspection` | Normalizes Search Analytics into `schemas/performance-snapshot.schema.json`; URL Inspection includes explicit non-guarantee limitation. |
| **PageSpeed Insights & CrUX** | `integrations/google/psi_crux.py` | Optional API key | `analyze_url` | Strictly separates `field_cwv` (`measurement_type="field"`) from `lab_cwv` (`measurement_type="lab"`). |
| **Google Analytics 4** | `integrations/google/ga4.py` | OAuth 2.0 (`analytics.readonly`) | `run_report` | Never interprets arbitrary events as conversions without explicit `config.extra["conversion_events"]`. |
| **Bing Webmaster Tools** | `integrations/bing/webmaster.py` | Official API key | `search_performance` | Read-only query statistics via official endpoint; no dashboard scraping. |
| **IndexNow** | `integrations/bing/webmaster.py` | Site-owned IndexNow key | `submit_urls` | Write-capable; blocked unless `ExecutionMode.CONTROLLED_EXECUTION` + `approved_by`; states submission does not guarantee indexing. |
| **CSV Import Adapter** | `integrations/optional/csv_import.py` | None (local file) | 6 datasets (`search_performance`, `analytics`, `backlinks`, `keyword_metrics`, `crawl_exports`, `performance_metrics`) | Stdlib `csv` only (no pandas); rejects unknown columns, invalid types/dates, and CSV formula injection; deduplicates and records provenance. |

## 3. Authentication Verification Scope

No real user credentials were used or stored in this repository. All optional API adapters were verified using deterministic transport mocks covering HTTP 200, 401/403, 429, expired tokens, unconfigured state, and write-mode blocking. Live API execution requires external user-supplied credentials configured via documented environment variables.
