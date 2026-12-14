# Optivance — Phase 4 Known Limitations

**Date:** 2026-12-13

1. **Optional Playwright Live Browser Execution Not Run Locally:** `playwright` is an optional Tier 2 extra and is not installed in the Tier 1 environment. The SSRF route guard (`check_browser_request_allowed`), unavailable fallback, and raw-vs-rendered DOM parity comparison (`compare_raw_and_rendered_dom`) are deterministically unit-tested; live Chromium rendering requires installing `pip install -e ".[browser]"` and `playwright install chromium`. Additionally, Chromium's internal C++ resolver is not socket-pinned at the TCP layer even when every URL is validated via `page.route`.
2. **Tier 1 Synchronous HTTP/1.1 & Blocking OS DNS Syscall:** Inherited from Phase 3 (`SafeHTTPClient` is synchronous HTTP/1.1; `socket.getaddrinfo()` is an OS-blocking syscall documented in `reports/phase-3-audit/DNS_TIMEOUT_REVIEW.md`).
3. **Structured Data Eligibility Scope:** Only well-documented Google Search Central required properties for common types (`BreadcrumbList`, `Product`, `FAQPage`, `Article`, `NewsArticle`, `BlogPosting`, `Organization`, `LocalBusiness`) are checked; other Schema.org types are honestly reported as `rich_result_eligibility="unknown_unverified"`, and actual rich-result display is always `"unverified_runtime"`.
4. **Field & Lab Core Web Vitals Require Phase 7 Providers:** Without configured CrUX/PSI integrations, `field_cwv_available` and `lab_cwv_available` are reported as `False`; Tier 1 reports deterministic local HTTP/HTML observations only.
5. **Local Python Version & Remote CI Execution:** Local testing executed on Python 3.13.7 (Windows). Python 3.11 and 3.12 are configured in `.github/workflows/ci.yml` for Linux GitHub Actions runners once hosted.
