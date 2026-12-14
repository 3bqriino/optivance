# Optivance — Phase 4 Performance Evidence Report

**Date:** 2026-12-13  
**Module:** `scripts/performance/cwv_evidence.py`

## Evidence Model & Honesty Guarantees
- **Official CWV Thresholds (`CWV_THRESHOLDS`):** LCP (`<=2500 ms` good, `<=4000 ms` needs improvement, `>4000 ms` poor), INP (`<=200 ms`, `<=500 ms`), CLS (`<=0.1`, `<=0.25`).
- **Strict Evidence Separation:** `CoreWebVitalsMeasurement` permits only `measurement_type` in `{"field", "lab"}` and rejects `"local_observation"`. Tier 1 technical observations (`LocalPerformanceObservation`: response time, transfer bytes, redirect count, compression header, cache-control, image dimensions, render-blocking scripts/stylesheets) are stored separately with an explicit disclaimer that they are not real-user Core Web Vitals.
- **Missing-Provider Honesty:** When no CrUX/PSI provider is configured (Tier 1 default), `collect_local_performance_observations()` emits `field_cwv_available=False`, `lab_cwv_available=False`, and explicit `ProviderResultEnvelope(status="unavailable")` entries—never fabricating metrics.
- **Deferred Phase 7 Scope:** Google OAuth, PSI API calls, CrUX API calls, GSC, Bing, and GA4 integrations remain deferred to Phase 7.
