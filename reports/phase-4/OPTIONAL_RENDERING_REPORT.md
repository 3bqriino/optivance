# Optivance — Phase 4 Optional JavaScript Rendering Report

**Date:** 2026-12-13  
**Module:** `scripts/rendering/render_page.py`

## Security Isolation & Fallback Design
1. **Optional Dependency & Graceful Fallback:** Checks `is_playwright_available()` via `importlib.util.find_spec("playwright")`; when Playwright or Chromium is absent, `render_page_safe()` returns `RenderResult(status="unavailable", reason="playwright_not_installed" | "playwright_browser_missing")` without crashing or fabricating rendered DOM output.
2. **Per-Request SSRF Route Interception:** Validates the initial target URL AND intercepts every browser-initiated request (`page.route("**/*", ...)`) through `check_browser_request_allowed()`, which calls Phase 3 `validate_url()` (blocking `file://`, `ftp://`, localhost, RFC 1918 private IPs, and cloud metadata endpoints for all subresources, never applying `OPTIVANCE_LOCAL_TARGETS` to subresources).
3. **Resource & Lifecycle Controls:** Uses ephemeral incognito contexts (`accept_downloads=False`, `ignore_https_errors=False`), enforces `timeout_ms` (default 15,000 ms) and `max_subresources` (default 100), and closes context and browser in `finally:`.
4. **Raw vs. Rendered DOM Parity (`compare_raw_and_rendered_dom`):** Deterministically compares title, canonical, meta robots, H1 count, link count, JSON-LD count, and visible text length.
5. **Documented Limitation:** Playwright is not installed in the Tier 1 zero-dependency environment, so live Chromium execution was not run locally; `check_browser_request_allowed()`, fallback handling, and `compare_raw_and_rendered_dom()` are unit-tested in `tests/phase4/test_crawler_and_audits.py`. Note also that Chromium's internal C++ DNS resolver is not socket-pinned at the TCP socket layer even with URL route interception.
