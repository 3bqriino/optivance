# Optivance — Phase 5 Keyword Research & Search Intent Report

**Date:** 2026-12-13  
**Module:** `scripts/search/keyword_research.py`  
**Tests:** `tests/phase5/test_search_and_competitors.py`

## Capabilities Implemented & Verified
- **Inputs:** CSV import, JSON import (file, string, or dict/list), Phase 4 crawl titles & H1s (`extract_keywords_from_crawl`), preserving exact source and collection method.
- **Normalization (English, Arabic & Mixed):** Unicode NFC, whitespace collapse, Latin case folding, script/language detection (`ar`, `en`, `mixed`, `unknown`), and Arabic orthographic fold keys linking spelling variants (e.g. `أفضل شركة` vs `افضل شركه`) as candidate variants without silently merging distinct spellings.
- **Search Intent Classification:** Supports `informational`, `navigational`, `commercial_investigation`, `transactional`, `local`, `mixed`, `unknown` with confidence, lexical evidence, reasoning, provenance (`deterministic_lexical_rule` / `manual_override`), and manual override support.
- **Epistemic Discipline:** Zero fabricated search volumes, keyword difficulty, or CPC. Unavailable provider metrics remain explicitly `None` (`metrics_status="unavailable"`).
- **Decomposable Opportunity Model & Clustering:** Public 5-component heuristic score (intent fit, business relevance, coverage gap, competitor signal, SERP evidence bonus) + deterministic clustering preserving intent boundaries and leaving unrelated terms independent.
