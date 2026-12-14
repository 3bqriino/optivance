# Optivance — Phase 4 Technical Audit Verification Report

**Date:** 2026-12-13

## End-to-End Synthetic Fixture Site Verification (`tests/phase4/test_crawler_and_audits.py`)
A local synthetic website exercising all 13 required Phase 4 audit capabilities was crawled and audited end-to-end via `run_technical_audit()` and the Tier 1 CLI (`python -m optivance audit ...`):
- **Robots.txt & ADR-004 Separation:** `/blocked-area/secret` (listed in sitemap and disallowed by robots.txt) emitted `crawlability="blocked_by_robots"`, `indexability="unknown"`, and raised `"Robots.txt-blocked URL is listed in XML sitemap"`.
- **Indexability & Canonicalization:** Detected noindex-in-sitemap (`/noindex-page`), redirecting-URL-in-sitemap (`/old-redirect`), canonical loop (`/canon-loop-a` <-> `/canon-loop-b`), and HTTP 404 error pages (`/broken-target`).
- **Link Graph:** Detected broken internal link (`/` -> `/broken-target`) and `orphan_candidate` (`/orphan-page`), while excluding out-of-scope subdomain `sub.fixture.example.com`.
- **On-Page & Media:** Detected duplicate `<title>` and meta descriptions, multiple `<h1>`s, empty `<h2>`, missing `<html lang>`, missing viewport, and missing `<img>` `alt` and `width`/`height` attributes.
- **Structured Data:** Extracted `@graph` entities (`Organization`, `Article`), flagged invalid JSON-LD block, flagged missing required `Article.headline`, and preserved `rich_result_display="unverified_runtime"`.
- **Hreflang:** Flagged invalid `en-UK` region code and missing reciprocal return link from `/fr` to `/`.
- **Contract & AuditGate Compliance:** 100% of emitted `WebsiteProfile`, `UrlInventoryRecord`, and `SeoFinding` objects passed Layer 1 runtime validation, Layer 2 Draft 2020-12 schema validation, and Phase 3 `AuditGate` (`0` rejected findings).
