# Optivance — Keyword Research & Clustering Audit Review

**Date:** 2026-12-13  
**Audited Modules:** `scripts/search/keyword_research.py`, `scripts/content/topic_clustering.py`

## Verified Properties
- **Arabic Unicode & Variant Preservation:** `normalize_keyword()` applies Unicode NFC, collapses whitespace, detects `ar`/`en`/`mixed`/`unknown`, and keeps distinct Arabic spellings (`أفضل أداة سيو` vs `افضل اداة سيو`) separate in `normalized_query` while linking them via `variant_fold_key` and `arabic_variants`.
- **Intent Provenance & Overrides:** `classify_search_intent()` emits `intent`, `confidence`, `evidence`, `reasoning`, and `classification_source` (`deterministic_lexical_rule` or `manual_override`).
- **Zero Fabricated Metrics:** `provider_volume`, `provider_difficulty`, and `provider_cpc` remain `None` (`metrics_status="unavailable"`) unless explicitly supplied by CSV/JSON/provider data.
- **Decomposable Score & Deterministic Clustering:** `sum(score_components.values()) == heuristic_score`; `cluster_keywords()` and `build_topic_clusters()` preserve intent boundaries (do not merge informational and transactional queries) and leave unrelated keywords independent (`unclustered_keywords`).
