# Optivance — Phase 5 SERP & Competitor Intelligence Report

**Date:** 2026-12-13  
**Modules:** `scripts/search/serp_intelligence.py`, `scripts/search/competitor_analysis.py`

## 1. Authorized SERP Evidence (`serp_intelligence.py`)
- Accepts ONLY `user_export`, `manual_observation`, and `authorized_provider` records—zero Google/Bing scraping and zero CAPTCHA bypass.
- Represents organic results and 10 SERP feature types (`organic`, `featured_snippet`, `ai_overview`, `people_also_ask`, `local_pack`, `image_pack`, `video`, `shopping`, `knowledge_panel`, `other`), requiring explicit `observed_at` ISO 8601 timestamp, `locale`, `source`, and `evidence_reference`.
- Rejects records missing timestamps or features lacking `evidence_reference`; returns explicit `status="unavailable"` when no SERP source is supplied.

## 2. Bounded Competitor Intelligence (`competitor_analysis.py`)
- Classifies domains into 5 distinct types (`business_competitor`, `search_competitor`, `content_competitor`, `marketplace_directory`, `informational_publisher`) with explicit exclusion support.
- Crawls only publicly accessible pages exclusively through Phase 4 `crawl_site()` (inheriting Phase 3 DNS-pinned `SafeHTTPClient`, SSRF defense, RFC 9309 robots.txt, and shared `ExecutionBudget`).
- Reports observed `competitor_only_topics`, `target_only_topics`, and `shared_topics` with zero fabricated traffic or revenue estimates.
