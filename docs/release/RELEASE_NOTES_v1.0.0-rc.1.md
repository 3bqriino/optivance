# Optivance `v1.0.0-rc.1` — Release Notes Draft

> **Status:** Draft Release Candidate (`v1.0.0-rc.1`) — **NOT YET PUBLISHED**. Pending final visual branding and owner launch approval.

## Highlights

Optivance `v1.0.0-rc.1` is the first complete release candidate of the open-source, clean-room MIT-licensed, zero-dependency Python 3.11+ Agent Skill for SEO, GEO/AEO, Organic Growth Intelligence, and Measurement.

### Included Engines (All 5 Engines / 26 Modules)
1. **Security & Execution Core:** Socket-level DNS-pinned HTTP/1.1 client, SSRF & redirect protection, proxy isolation, budgets, safe cache, secret redaction, prompt-injection trust boundaries, and 4-mode `AuditGate`.
2. **Discovery & Technical SEO:** Clean-room RFC 9309 `robots.txt` parser, XXE-safe XML/gzip sitemaps, bounded BFS crawler, redirect tracer, link graph, indexability, on-page, structured data, hreflang, and local CWV evidence.
3. **Search, Content & AI Visibility (GEO/AEO):** Arabic/English keyword research & intent, authorized SERP ingestion, bounded competitor gap analysis, topic clustering, content auditing & briefs, programmatic/multilingual safeguards, GEO/AEO answer readiness, and 4-role AI crawler policy.
4. **Organic Growth Intelligence:** Ethical link qualification & Digital PR angles, 8-format content repurposing & distribution planning (preserving Arabic dialect register), SXO/CRO assessment, and 9-state growth experimentation with portable JSON `LearningRepository`.
5. **Measurement, Integrations & Evaluation:** Provider-neutral `ProviderAdapter` + 5-tier `FallbackLadder` + `QuotaTracker`, optional Google/Bing/CSV adapters, SHA-256 integrity-verified monitoring snapshots & drift alerts, XSS-safe standalone HTML/Markdown/JSON reports, thin agent adapters (`universal`, `claude`, `codex`, `antigravity`), 45-case held-out routing evaluation, and all 16 local ground-truth fixtures (`F01`–`F16`).

## Verification Summary

- **Full Strict Test Suite:** `149/149` passed (`-W error`, `OPTIVANCE_REQUIRE_JSONSCHEMA=1`, `OPTIVANCE_REQUIRE_TLS_E2E=1`)
- **Zero-Dependency Suite (`--without-pip`):** `142` passed, `7` optional `jsonschema` skipped, `0` failures
- **Security Regression Suite:** `59/59` passed
- **Local Benchmarks (`F01`–`F16`):** `16/16` passed (`34` TP, `2` explicit allowed auxiliary, `0` FP, `0` FN → 100% Precision & Recall; `0` F01 Critical/High FP; `31/31` `AuditGate` verified; `97.78%` held-out routing accuracy; `SKILL.md` = `851` tokens)
- **License & Secret Guard:** `passed` (`0` issues) | **Agent Skills Spec (`--strict-dir-name`):** `passed`

## Upgrade Notes

First release candidate (`v1.0.0-rc.1`). No migration from prior public releases is required.

## Known Limitations

See [docs/limitations.md](../limitations.md) for full disclosure of mock-tested optional OAuth/API adapters, local-contract cross-agent validation, stdlib DNS timeout boundary, default-disabled Playwright rendering, and CI-configured Python 3.11/3.12 coverage.
