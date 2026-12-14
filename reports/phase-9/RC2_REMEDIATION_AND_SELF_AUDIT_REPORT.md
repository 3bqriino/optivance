# OPTIVANCE `v1.0.0-rc.2` — Remediation & Independent Self-Audit Report

## 1. Defect & Feature Resolution Matrix

| Item | Status | Files Changed | Regression Test |
|---|---|---|---|
| **OPT-01** Full-Page Word Count | Fixed | `scripts/crawler/html_extract.py`, `scripts/content/content_audit.py` | `TestOPT01FullPageWordCount` (12,000-word streaming, Arabic, split nodes, empty) |
| **OPT-02** Decoded HTML Bytes | Fixed | `scripts/performance/cwv_evidence.py` | `test_opt02_decoded_html_bytes_and_compression_metadata` |
| **OPT-03** Primary Language Selection | Fixed | `scripts/reporting/technical_audit.py` | `test_opt03_seed_primary_language_and_f1_missing_hreflang` |
| **OPT-04** Sitemap Discovery Fallback | Fixed | `scripts/reporting/technical_audit.py` | `test_opt04_sitemap_fallback_default_path_and_none` |
| **OPT-05** `--allow-local-targets` Safe Scope | Fixed | `scripts/core/url_safety.py`, `scripts/crawler/crawl_site.py`, `scripts/reporting/technical_audit.py`, `optivance/__main__.py` | `test_opt05_allow_local_targets_works_without_env_and_blocks_without_flag` |
| **OPT-06** Entity Consistency Not-Evaluated | Fixed | `scripts/ai_visibility/entity_consistency.py`, `scripts/ai_visibility/geo_analysis.py` | `test_opt06_entity_consistency_not_evaluated_and_dynamic_geo_denominator` |
| **F1** Missing Hreflang on Multilingual Sites | Implemented | `scripts/audits/hreflang.py` | `test_opt03_seed_primary_language_and_f1_missing_hreflang` |
| **F2** Missing Canonical Tags | Implemented | `scripts/audits/indexability.py` | `test_f2_missing_canonical_aggregated_and_excludes_noindex` |
| **F3** Date & Structured Data Signals | Implemented | `scripts/reporting/technical_audit.py`, `scripts/reporting/render_report.py` | `test_f3_date_context_and_structured_data_in_json_md_html` |
| **Phase D** Orphan Candidate Aggregation | Implemented | `scripts/reporting/technical_audit.py` | `test_phase_d_orphan_aggregation_on_bounded_partial_crawl` |
| **Phase E** Version Consistency `1.0.0-rc.2` | Fixed | `optivance/__init__.py`, `optivance/__main__.py`, `pyproject.toml`, `SKILL.md` | `test_phase_e_version_consistency_1_0_0_rc_2` |

## 2. Independent Self-Audit Findings Register (RC.2 Cycle)

| ID | Severity | Affected File | Evidence | Fix | Retest |
|---|---|---|---|---|---|
| **RC2-AUD-01** | High | `scripts/crawler/html_extract.py` | Initial edit inserted `attr_map` check into `handle_endtag()`, causing `NameError` during HTML parsing. | Removed duplicate lines from `handle_endtag()` so hidden-attribute tracking runs only in `handle_starttag()`. | `161/161` tests passed. |
| **RC2-AUD-02** | Medium | `scripts/reporting/technical_audit.py` | `valid_jsonld_count` checked `e.format == "json_ld"` while `audit_structured_data()` emits `"json-ld"`, causing 0 valid JSON-LD entities to be counted. | Updated check to `e.format in {"json-ld", "json_ld"}`. | Verified in `test_f3_date_context_and_structured_data_in_json_md_html` and live on `3bqriino.com/blog/` (46 valid JSON-LD entities). |
| **RC2-AUD-03** | Medium | `scripts/crawler/crawl_site.py` | Changing policy-blocked robots crawlability from `"unreachable"` to `"error"` broke backward compatibility with Phase 5's `test_competitor_classification_and_bounded_public_gap_analysis`. | Preserved `crawlability=ev.crawlability` while setting `seed_policy_blocked=True`, `seed_block_reason`, `error_reason`, and explicit policy warning. | Verified in Phase 5 and Phase 9 tests. |
| **RC2-AUD-04** | Low | `scripts/core/license_guard.py` | Untracked `optivance-website/node_modules/` in local workspace triggered false-positive third-party license scan failures. | Added `"node_modules"` and `"optivance-website"` to `EXCLUDED_DIRS`. | `license_guard.py` passed (`0` issues). |

## 3. Real-World Before/After Verification

| Target | Metric | Before (`v1.0.0-rc.1`) | After (`v1.0.0-rc.2`) |
|---|---|---:|---:|
| `one-person-company-chi.vercel.app/en/` | Visible word count | `771` | **`18,452`** |
| `one-person-company-chi.vercel.app/ar/` | Visible word count | `759` | **`14,498`** |
| `one-person-company-chi.vercel.app/en/` | `primary_language` | `"ar"` | **`"en"`** (`additional: ["ar"]`) |
| `one-person-company-chi.vercel.app/en/` | Sitemap discovery | Skipped silently | **`source="none"`, 2 paths attempted + 1 Informational finding** |
| `one-person-company-chi.vercel.app/en/` | Transfer size field | `html_transfer_bytes` | **`decoded_html_bytes: 309290`, `compression_negotiated: false`** |
| `one-person-company-chi.vercel.app/en/` | GEO `entity_consistency` | `consistent: true` (10/20 pts) | **`status: "not_evaluated"`, `consistent: null`, `evaluated_max: 80.0`** |
| `one-person-company-chi.vercel.app/en/` | Missing hreflang & canonical | Not detected | **Both detected (1 Medium F1 + 1 Informational F2)** |
| `3bqriino.com/blog/` (`--max-pages 8`) | Total findings / orphan noise | `319` (`317` orphan candidates) | **`7` (`332` unverified orphans aggregated into 1 summary)** |
| `3bqriino.com/blog/` (`--max-pages 8`) | Date & structured data (F3) | Not surfaced | **`8/8` dates, `8/8` SD (`46` valid JSON-LD entities)** |
