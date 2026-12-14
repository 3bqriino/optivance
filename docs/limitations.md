# Optivance Known Limitations & Honest Scope Disclosure

Optivance follows strict epistemic discipline: limitations are documented transparently and never disguised as features.

---

## 1. Optional Provider Integrations (Mock-Tested vs. Live)

- Optional adapters (`integrations/google/gsc.py`, `psi_crux.py`, `ga4.py`, `integrations/bing/webmaster.py`) implement official API contracts, read-only OAuth 2.0 scopes, quota tracking, and response normalization.
- Because no live user credentials are bundled in this repository, all optional API adapters were verified using **deterministic transport mocks** (covering HTTP 200, 401/403, 429, expired tokens, unconfigured state, and `ExecutionMode` gating).
- Live execution requires configuring your own OAuth tokens or API keys via the documented environment variables in [docs/installation.md](installation.md).
- When a provider is unavailable, Optivance reports the metric as `unavailable` rather than fabricating estimates.

## 2. Cross-Agent Compatibility (Local Contract Verification vs. Live Hosts)

- Thin adapters under `adapters/` (`universal`, `claude`, `codex`, `antigravity`) pass automated **local contract verification** (`python -m optivance compat validate`), which explicitly reports `validation_type: "local_contract_verification"` and `live_external_hosts_tested: false`.
- Live runtime execution inside external proprietary Claude, Codex, or Antigravity hosts has not been executed in this release candidate.

## 3. Blocking DNS Resolution Timeout (`socket.getaddrinfo`)

- Python's standard-library `socket.getaddrinfo()` is a blocking OS call that cannot be interrupted mid-call by a post-resolution deadline check without introducing unsafe detached daemon threads.
- `scripts/core/http_client.py` enforces connect timeouts, read timeouts, and total request deadlines across hops and reads, and documents this stdlib OS-resolver boundary explicitly (see `reports/phase-3-audit/DNS_TIMEOUT_REVIEW.md`).

## 4. External Playwright Browser Rendering Disabled by Default

- Chromium's internal DNS resolver cannot be socket-pinned by Playwright's `page.route()` callback alone.
- Per the Phase 4 security decision (`reports/phase-4-audit/PLAYWRIGHT_SECURITY_DECISION.md`), external JavaScript rendering in `scripts/rendering/render_page.py` is **disabled by default** to prevent SSRF/DNS-rebinding bypasses.
- Tier 1 technical audits analyze raw HTTP HTML responses and explicitly note when a client-side rendered SPA (such as fixture `F03`) cannot be visually hydrated in Tier 1.

## 5. Data-Source & Epistemic Boundaries

- **No SERP scraping:** Optivance never scrapes Google or Bing SERPs and never bypasses CAPTCHAs or bot gates. SERP analysis relies on user-supplied exports or authorized provider data.
- **No fabricated search metrics:** Search volume, CPC, keyword difficulty, traffic, rankings, and AI citations are never invented when no authoritative source is provided.
- **Orphan & cannibalization labels:** Bounded crawls use `orphan_candidate` and `cannibalization_candidate` unless site-wide completeness or verified search telemetry confirms the condition.
- **Non-causation in drift monitoring:** Snapshot drift alerts report observed temporal differences only and never claim causation from correlation.

## 6. Python Version Verification Scope

- Local validation for `v1.0.0-rc.1` was executed on **Windows with Python 3.13.7** (full suite + isolated `--without-pip` zero-dependency venv).
- **Python 3.11 and Python 3.12** are configured in `.github/workflows/ci.yml` (`ubuntu-latest` matrix `["3.11", "3.12", "3.13"]`), but were not executed locally because only Python 3.13.7 is installed on the local workstation.
