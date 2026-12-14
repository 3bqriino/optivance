# Optivance — GEO/AEO Evidence Audit Review

**Date:** 2026-12-13  
**Audited Modules:** `scripts/ai_visibility/geo_analysis.py`, `answer_readiness.py`, `entity_consistency.py`, `ai_crawler_policy.py`

## Verified Properties
- **Observable Readiness Evidence:** `evaluate_answer_readiness()` checks 7 deterministic HTML/HTTP signals without forcing FAQ format or claiming AI answer inclusion guarantees.
- **Entity Consistency:** `check_entity_consistency()` compares JSON-LD Organization/Brand/Author declarations against `og:site_name` and supplied `expected_organization_name`; verified both consistent and mismatch cases without inventing facts.
- **Four-Role AI Crawler Classification (Hardened in Audit):** `DOCUMENTED_CRAWLERS` separates `search_crawler` (`Googlebot`, `Bingbot`), `ai_training_crawler` (`Google-Extended`, `GPTBot`, `ClaudeBot`, `CCBot`), `ai_search_retrieval_crawler` (`OAI-SearchBot`, `PerplexityBot`), `ai_user_triggered_crawler` (`ChatGPT-User`), and `unknown_bot`, citing official operator docs with trade-off notes.
- **Strict External AI Citation Provenance:** `import_ai_citations()` rejects `model_prediction` records, requires external evidence references and ISO 8601 timestamps, and defaults to `ai_citation_visibility_status="not_observed"` when no external observations exist.
- **Reproducible 60/20/20 Heuristic Score:** Verified `sum(score_components.values()) == heuristic_readiness_score` (`GEO_SCORE_VERSION = "1.0.0"`) with explicit non-platform disclaimer.
