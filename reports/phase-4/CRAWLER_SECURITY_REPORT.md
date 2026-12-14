# Optivance — Phase 4 Crawler & Discovery Security Report

**Date:** 2026-12-13

## Security Inheritance Verification
1. **Exclusive Phase 3 Transport:** Every outbound network call in `robots_parser.py`, `sitemap_index.py`, `redirect_trace.py`, `crawl_site.py`, and `technical_audit.py` uses `scripts/core/http_client.py` (`SafeHTTPClient`). Zero usage of `urllib.request.urlopen()`, `requests`, or raw unpinned connections.
2. **XXE & Entity Expansion Defense (`scripts/discovery/sitemap_parser.py`):** Rejects any XML containing `<!DOCTYPE` or `<!ENTITY` before `ElementTree` parsing (`SitemapSecurityError(reason="xml_doctype_or_entity_forbidden")`), verified against both XXE and Billion Laughs payloads.
3. **Gzip Bomb Defense (`decompress_bounded_gzip`):** Streams gzip decompression in 64 KiB chunks and aborts immediately when decompressed bytes exceed `max_bytes` (default 50 MiB), verified against a 200 KB bomb under a 2 KiB cap.
4. **Strict Crawl Scope & Budget Enforcement:** `crawl_site.py` enforces explicit `same_origin` (default) or `same_host` scope (never auto-including subdomains), `max_pages`, `max_depth`, RFC 9309 robots.txt rules, and shared Phase 3 `ExecutionBudget`.
5. **Untrusted Content Isolation:** Fetched HTML and JSON-LD payloads are wrapped in Phase 3 `UntrustedContent` envelopes (`TrustLevel.EXTERNAL_WEBPAGE`); all report outputs pass through `redact_data()` and `redact_url()`.
