# Optivance — Playwright Browser Rendering Security Decision

**Date:** 2026-12-13  
**Module:** `scripts/rendering/render_page.py`  
**Decision:** **EXTERNAL PLAYWRIGHT RENDERING DISABLED BY DEFAULT**

---

## 1. Threat Analysis
While `page.route("**/*", ...)` validates every main-frame and subresource URL via Phase 3 `validate_url()`, Chromium performs its own internal C++ DNS resolution and TCP socket connection outside Python's `http.client` socket-pinning layer. An attacker controlling a DNS record with a 0-second TTL could pass `validate_url()` with a public IP and rebind to a loopback, RFC 1918, or cloud metadata IP when Chromium opens the TCP socket.

## 2. Enforced Security Policy (`scripts/rendering/render_page.py`)
- `EXTERNAL_RENDERING_ENABLED_BY_DEFAULT = False`.
- `render_page_safe(url, ...)`:
  1. Validates the requested URL via `check_browser_request_allowed()` (Phase 3 `url_safety.py`), returning `status="blocked"` for disallowed schemes (`file://`, `ftp://`, `data:`), private IPs, loopback, or cloud metadata targets.
  2. Returns `RenderResult(status="unavailable", reason="external_browser_rendering_disabled_by_default", ...)` for external URLs—even when `playwright` is installed—until a verified network-isolated browser transport exists.
- Browser rendering is **never** claimed to be SSRF-proof.
- `compare_raw_and_rendered_dom()` and `check_browser_request_allowed()` remain available and unit-tested.
- Tier 1 technical SEO audits operate 100% independently without Playwright.

## 3. Requirements to Re-Enable in a Future Phase
Before enabling live external browser rendering, Optivance must implement and adversarially test a transport-level isolation boundary (such as a local egress-enforcing proxy backed by Phase 3 DNS-pinned sockets or OS network-namespace isolation) proving that neither main-frame navigation nor any JavaScript-initiated subresource can connect to private, loopback, link-local, or cloud metadata IPs under DNS rebinding.
