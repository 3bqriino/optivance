# Optivance — Phase 5 Known Limitations

**Date:** 2026-12-13

1. **Deterministic Lexical Intent & Clustering (Tier 1 Stdlib):** Intent classification (`classify_search_intent`) and topic clustering (`cluster_keywords` / `build_topic_clusters`) use deterministic lexical rules and token overlap rather than semantic vector embeddings, so nuanced synonyms or ambiguous queries may classify as `unknown` or remain `unclustered` until SERP evidence or manual overrides are provided.
2. **Provider-Dependent Metrics Unavailable in Tier 1:** Search volume, keyword difficulty, CPC, live SERP features, GSC query-level cannibalization verification, and external AI citations require user exports or future Phase 7 authorized provider integrations; Tier 1 reports them honestly as `unavailable` / `not_observed`.
3. **Arabic Dialect & Language Detection Heuristic:** Script-ratio and marker heuristics report uncertainty on short samples and flag colloquial markers for register preservation, but do not replace native human localization review.
4. **Carried-Forward Phase 3/4 Limitations:** External Playwright JS rendering remains disabled by default pending network-isolated browser transport; `socket.getaddrinfo()` remains OS-blocking in Tier 1; local testing executed on Python 3.13.7 (Windows) while Python 3.11/3.12 run in `.github/workflows/ci.yml`.
