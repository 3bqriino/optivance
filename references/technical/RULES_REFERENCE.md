# Optivance — Phase 4 Technical SEO Rules Reference

**Last Verified:** 2026-12-13  
**Policy:** Every rule cites an official primary standard or search-engine documentation source, distinguishes standards/official requirements from heuristics, and never invents unverified ranking factors.

---

| Rule Prefix / Check | Rule Provenance | Authoritative Source | Official URL | Section / Scope | Last Verified |
|---|---|---|---|---|---|
| `robots_parser` (User-agent matching, longest-match Allow/Disallow, `*`/`$`, 500 KiB cap, 4xx/5xx semantics) | `official_requirement` | IETF RFC 9309 — Robots Exclusion Protocol | `https://www.rfc-editor.org/rfc/rfc9309` | §2.2.1–2.2.3, §2.3.1, §2.5 | 2026-12-13 |
| `sitemap_parser` (50,000 URLs / 50 MiB limits, `<urlset>` / `<sitemapindex>`, XML syntax) | `official_requirement` | Sitemaps XML Protocol 0.9 & Google Search Central | `https://www.sitemaps.org/protocol.html` | Protocol Limits & Format | 2026-12-13 |
| `OPT-IDX` (Multiple canonicals, HTML vs HTTP Link canonical conflict, canonical loop, non-200 canonical) | `official_requirement` | Google Search Central — Consolidate Duplicate URLs | `https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls` | Canonical specification | 2026-12-13 |
| `OPT-IDX` (Noindex in sitemap, redirected URL in sitemap, robots-blocked URL in sitemap) | `official_requirement` | Google Search Central — Robots Meta Tag & Sitemaps | `https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag` | Indexing directives & sitemaps | 2026-12-13 |
| `OPT-IDX` (4xx / 5xx HTTP error pages) | `official_requirement` | Google Search Central — HTTP Status Codes | `https://developers.google.com/search/docs/crawling-indexing/http-network-errors` | Error handling | 2026-12-13 |
| `OPT-ONP` (Missing/empty `<title>`) | `official_requirement` | WHATWG HTML Standard & Google Search Central | `https://developers.google.com/search/docs/appearance/title-link` | Title links | 2026-12-13 |
| `OPT-ONP` (Title length advisory heuristic) | `configurable_default` | Google Search Central — Title Links | `https://developers.google.com/search/docs/appearance/title-link` | Display truncation heuristic (not a ranking factor) | 2026-12-13 |
| `OPT-ONP` (Meta description, duplicate titles/descriptions, heading hierarchy, `<html lang>`, viewport) | `industry_practice` | Google Search Central & WHATWG HTML | `https://developers.google.com/search/docs/appearance/snippet` | Snippets & HTML structure | 2026-12-13 |
| `OPT-ONP` (Image `alt` attribute) | `official_requirement` | Google Search Central — Google Images | `https://developers.google.com/search/docs/appearance/google-images` | Alt text & accessibility | 2026-12-13 |
| `OPT-ONP` (Image `width`/`height` dimensions; LCP eager-load preservation) | `industry_practice` | web.dev — Optimize CLS & LCP | `https://web.dev/articles/optimize-cls` | Layout stability | 2026-12-13 |
| `OPT-SD` (JSON-LD syntax, `@context`/`@type`, documented required properties; eligibility != display) | `official_requirement` | Google Search Central — Structured Data & Schema.org | `https://developers.google.com/search/docs/appearance/structured-data/sd-policies` | General structured data guidelines | 2026-12-13 |
| `OPT-HREF` (BCP 47 codes, `x-default`, self-ref, reciprocity, HTTP 200 targets) | `official_requirement` | Google Search Central — Localized Versions | `https://developers.google.com/search/docs/specialty/international/localized-versions` | Hreflang specification | 2026-12-13 |
| `OPT-LNK` (Broken internal links, orphan candidates) | `industry_practice` | Google Search Central — Crawlable Links | `https://developers.google.com/search/docs/crawling-indexing/links-crawlable` | Internal linking | 2026-12-13 |
| `cwv_evidence` (LCP ≤2.5s, INP ≤200ms, CLS ≤0.1; field vs lab separation) | `official_requirement` | web.dev — Web Vitals & CrUX / PSI | `https://web.dev/articles/vitals` | 75th-percentile CWV thresholds | 2026-12-13 |
