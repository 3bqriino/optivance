# Optivance — Phase 5 Evidence & Prioritization Report

**Date:** 2026-12-13  
**Module:** `scripts/reporting/opportunity_model.py`

## Unified Dependency-Aware Prioritization
- Combines Phase 4 critical/high technical SEO blockers (`crawlability`, `indexability`, `technical_seo`), content refresh recommendations, keyword/content-creation opportunities, and GEO/AEO readiness into a single transparent `UnifiedOpportunity` ranking.
- Automatically attaches explicit `resolve_technical_blocker:<finding_id>` dependencies and down-ranks new content creation whenever critical crawlability/indexability blockers remain unresolved.
- Zero traffic, ranking, or revenue projections are generated; every priority score is an internal dependency/heuristic ordering value with full evidence attached.
- All outputs pass through `redact_data()` and all emitted findings pass Phase 3 `AuditGate`.
