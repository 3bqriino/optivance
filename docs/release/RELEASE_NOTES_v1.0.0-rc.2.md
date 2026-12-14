# OPTIVANCE `v1.0.0-rc.2` — Release Notes Draft

> **Status:** Draft Release Candidate (`v1.0.0-rc.2`) — Real-world validation remediation following external audit of `v1.0.0-rc.1` (`f158e7c`).

## Summary of Remediation (`v1.0.0-rc.1` → `v1.0.0-rc.2`)

- **Fixed all 6 reported defects (`OPT-01`–`OPT-06`):** Streaming full-page Unicode word counter (`visible_text_word_count`), accurate `decoded_html_bytes` + compression metadata, seed-first primary language selection, bounded `/sitemap.xml` & `/sitemap_index.xml` fallback with `attempted` tracking, narrowly scoped `--allow-local-targets` + non-zero policy-block exit code, and `not_evaluated` entity consistency with dynamic GEO score denominator (`GEO_SCORE_VERSION = 1.1.0`).
- **Implemented all 3 requested features (`F1`–`F3`):** Multilingual missing-hreflang group detection, aggregated sitewide missing-canonical recommendation, and `content_signals_summary` (date-context & structured-data presence vs validation) surfaced in JSON, Markdown, and standalone HTML.
- **Large-crawl noise reduction:** Aggregated unverified orphan candidates into a single `Informational` summary finding whenever bounded crawl coverage is incomplete (reducing `3bqriino.com/blog/` `--max-pages 8` from 319 findings to 7 actionable findings).
- **Version consistency:** Unified `1.0.0-rc.2` (`1.0.0rc2`) across `optivance/__init__.py`, `pyproject.toml`, `SKILL.md`, and `python -m optivance --version`.

## Verification

- **Full Strict Suite:** `161/161` passed (`0` skipped, `-W error`, `OPTIVANCE_REQUIRE_JSONSCHEMA=1`, `OPTIVANCE_REQUIRE_TLS_E2E=1`).
- **Zero-Dependency Venv (`--without-pip`):** `154` passed, `7` optional `jsonschema` skipped, `0` failures.
- **Benchmarks (`F01`–`F16`):** `16/16` passed, Precision `1.0`, Recall `1.0`, `0` F01 Critical/High FP, `44/45` routing accuracy (`97.78%`), `4/4` execution safety.
- **Real-World Retests:** Verified live on `one-person-company-chi.vercel.app/en/` (18,452 words, `primary_language="en"`), `/ar/` (14,498 words, `primary_language="ar"`), and `3bqriino.com/blog/` (7 findings with 332 unverified orphan candidates aggregated into 1 summary).
