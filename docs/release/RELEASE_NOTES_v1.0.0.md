# OPTIVANCE `v1.0.0` — Release Notes Draft

> **Status:** Draft (`v1.0.0-rc.1` accepted locally; promote to stable `v1.0.0` only after remote GitHub Actions CI passes across Python 3.11, 3.12, and 3.13 and owner approves publication).

## What's Included

OPTIVANCE is an original, clean-room, MIT-licensed, zero-dependency Python 3.11+ Agent Skill and CLI for Technical SEO, Search & Content Intelligence, AI Visibility (GEO/AEO), Organic Growth Intelligence, and Measurement/Monitoring.

### Five Modular Engines (26 Architectural Modules)
1. **Security & Execution Core (`scripts/core/`):** Socket-level DNS-pinned HTTP/1.1 client, SSRF & redirect protection, proxy isolation, resource budgets, safe LRU cache, secret redaction, prompt-injection trust boundaries, and 4-mode `AuditGate`.
2. **Discovery & Technical SEO (`scripts/discovery/`, `crawler/`, `audits/`, `performance/`):** Clean-room RFC 9309 `robots.txt` parser, XXE-safe XML/gzip sitemaps, bounded BFS crawler, redirect tracer, link graph, indexability, on-page, structured data, hreflang, and local CWV evidence.
3. **Search, Content & AI Visibility (`scripts/search/`, `content/`, `ai_visibility/`):** Arabic & English keyword normalization and intent classification, authorized SERP ingestion, bounded competitor gap analysis, topic clustering, content auditing & briefs, programmatic/multilingual safeguards, GEO/AEO answer readiness, and 4-role AI crawler policy.
4. **Organic Growth Intelligence (`scripts/growth/`):** Ethical link qualification & Digital PR angles, 8-format content repurposing & distribution planning (preserving Arabic dialect register), SXO/CRO assessment, and 9-state growth experimentation with portable JSON `LearningRepository`.
5. **Measurement, Integrations & Evaluation (`integrations/`, `scripts/monitoring/`, `scripts/reporting/`, `adapters/`, `evals/`):** Provider-neutral `ProviderAdapter`, 5-tier `FallbackLadder`, persistent `QuotaTracker`, optional read-only Google/Bing adapters & approval-gated IndexNow, stdlib CSV importer, SHA-256 integrity-verified monitoring snapshots & drift comparison, XSS-safe standalone HTML/Markdown/JSON reports, thin agent adapters (`universal`, `claude`, `codex`, `antigravity`), 45-case held-out routing evaluation, and 16 local synthetic ground-truth fixtures (`F01`–`F16`).

## Verification Summary

- **Full Strict Suite (`-W error`, `OPTIVANCE_REQUIRE_JSONSCHEMA=1`, `OPTIVANCE_REQUIRE_TLS_E2E=1`):** `149/149` passed (`0` skipped)
- **Zero-Dependency Suite (`python -m venv --without-pip`):** `142` passed, `7` optional `jsonschema` skipped, `0` failures
- **Security Suite (`tests/security`):** `59/59` passed
- **Local Synthetic Benchmarks (`F01`–`F16`):** `16/16` passed (`34` TP, `2` explicit allowed auxiliary, `0` FP, `0` FN → `100%` Precision & Recall; `0` F01 Critical/High FP; `31/31` `AuditGate` verified; `97.78%` held-out routing accuracy; `SKILL.md` = `890` tokens)
- **License & Secret Guard:** `passed` (`0` issues) | **Agent Skills Spec (`--strict-dir-name`):** `passed`

## Known Limitations

See [docs/limitations.md](../limitations.md) for full transparent disclosure of mock-tested optional OAuth/API adapters, local-contract cross-agent validation, stdlib DNS timeout boundary, default-disabled Playwright rendering, and CI-configured Python 3.11/3.12 coverage.
