# Optivance — Phase 4 Robots.txt & XML Security Audit Report

**Date:** 2026-12-13  
**Audited Modules:** `scripts/discovery/robots_parser.py`, `scripts/discovery/sitemap_parser.py`, `scripts/discovery/sitemap_index.py`

---

## 1. Clean-Room RFC 9309 Robots.txt Verification
- **Zero `urllib.robotparser` Usage:** Confirmed statically and by code inspection.
- **Matching Semantics:** Verified longest-match rule precedence, equal-length `Allow` wins over `Disallow`, most-specific `User-agent` group selection, adjacent `User-agent` rule sharing, `*` fallback, `*` wildcards, `$` end-anchoring, unreserved percent-encoding normalization (`%7E` -> `~`) vs. reserved preservation (`%2F`), UTF-8 BOM stripping, and global `Sitemap:` collection.
- **500 KiB Truncation Hardening:** Truncated responses discard any partial final line at the 500 KiB boundary (RFC 9309 §2.5) and record `truncated=True`.
- **Fail-Closed HTTP Semantics:** Verified 4xx -> allow-all (§2.3.1.3), 5xx -> fail-closed (`allowed=False`, `crawlability="unreachable"`, §2.3.1.4), timeout/network error/redirect loop/>5 hops/SSRF redirect -> fail-closed.

## 2. XML Sitemap & Decompression Security Verification
- **XXE & Entity Expansion Defense:** Rejects `<!DOCTYPE` and `<!ENTITY` declarations on both raw bytes and decoded UTF-8 text before calling `ET.fromstring()` (`SitemapSecurityError(reason="xml_doctype_or_entity_forbidden")`).
- **UTF-16 / UTF-32 Encoding Bypass Hardening:** Rejects UTF-16/UTF-32 BOMs and NUL-padded encodings prior to XML parsing, defeating UTF-16 XXE bypasses (verified by `test_xxe_and_billion_laughs_entity_expansion_rejected`).
- **Gzip Bomb Defense:** `decompress_bounded_gzip()` streams 64 KiB chunks and aborts immediately when decompressed output exceeds `max_bytes` (default 50 MiB; verified with a 200 KB synthetic gzip bomb under a 2 KiB cap).
- **Protocol & Traversal Limits:** Enforces 50,000 URL cap per sitemap, 50 MiB size cap, bounded nesting depth (`DEFAULT_MAX_SITEMAP_DEPTH=3`), bounded sitemap count (`DEFAULT_MAX_SITEMAP_COUNT=50`), and SSRF validation on every child sitemap via `SafeHTTPClient`.
