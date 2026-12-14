# Optivance — Phase 4 Independent Source Audit Report

**Date:** 2026-12-13  
**Scope:** Independent source-code and test inspection of all Phase 4 modules (`scripts/discovery/`, `scripts/crawler/`, `scripts/audits/`, `scripts/performance/`, `scripts/rendering/`, `scripts/reporting/`, `optivance/`), tests, schemas, CI, and dependency metadata.

---

## 1. Outbound Transport Audit (Static Verification)

Automated static inspection across all Python files under `optivance/` and `scripts/` confirmed:
- `urllib.request`: **0 occurrences**.
- `requests` / `httpx` / `aiohttp`: **0 occurrences**.
- `urllib.robotparser`: **0 imports** (only referenced in a docstring comment in `robots_parser.py` explaining its non-use).
- `http.client` and `socket.socket`: **restricted exclusively to `scripts/core/http_client.py`** (Phase 3 DNS-pinned transport).
- `xml.etree`: **restricted exclusively to `scripts/discovery/sitemap_parser.py`** (guarded by XXE/encoding checks prior to parsing).

## 2. Module-by-Module Audit Findings & Remediations

| Module | Audit Finding | Remediation Applied |
|---|---|---|
| `scripts/discovery/robots_parser.py` | At the 500 KiB truncation ceiling, a truncated final line could leave a half-cut `Allow`/`Disallow` prefix. | Hardened `parse_robots_txt()` to discard any partial final line at the truncation boundary per RFC 9309 §2.5. |
| `scripts/discovery/sitemap_parser.py` | Byte-level `<!DOCTYPE`/`<!ENTITY` regex could be bypassed by UTF-16 BOM/NUL-padded XML encodings parsed by `ElementTree`. | Hardened `parse_sitemap_bytes()` to reject UTF-16/UTF-32/NUL-padded encodings and inspect both raw bytes and decoded UTF-8 text before parsing; added UTF-16 XXE regression test. |
| `scripts/rendering/render_page.py` | Chromium's internal C++ DNS resolver is not socket-pinned by `page.route()`, leaving a DNS-rebinding TOCTOU window if external rendering were enabled. | Disabled external Playwright rendering by default (`external_browser_rendering_disabled_by_default`), preserving URL SSRF blocking (`status="blocked"`), safe `unavailable` fallback, and `compare_raw_and_rendered_dom()`. |
| `scripts/crawler/crawl_site.py`, `redirect_trace.py`, `link_graph.py`, `url_discovery.py`, `sitemap_index.py` | All outbound HTTP calls route exclusively through `SafeHTTPClient`; explicit scope (`same_origin`/`same_host`), shared budgets, and ADR-004 separation verified. Added explicit crawler SSRF redirect test (`metadata_blocked`). | Verified & tested. |
| `scripts/audits/indexability.py`, `structured_data.py`, `scripts/reporting/technical_audit.py` | Every finding validated through Layer 1, Layer 2 Draft 2020-12, and Phase 3 `AuditGate` (`0` rejected findings); JSON-LD wrapped in `UntrustedContent`; no fabricated indexing/ranking/CWV claims. | Verified & tested. |
