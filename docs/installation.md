# Optivance Installation & Operations Guide

Optivance is designed to run on **Python 3.11+** with **zero mandatory third-party dependencies**.

---

## 1. Prerequisites

- **Python 3.11 or newer** (`python --version` or `python3 --version`).
- Optional: `pip` (only required if you want Tier 2 optional extras such as `jsonschema` or `pytest`).
- Optional: OpenSSL CLI on PATH if you want to run the live local TLS E2E test (`OPTIVANCE_REQUIRE_TLS_E2E=1`).

---

## 2. Installing Optivance

### Option A — Zero-Dependency Clone / Extract (Tier 1)

Place the repository inside a directory named `optivance` (required by the Agent Skills specification when running `--strict-dir-name`):

```bash
# macOS / Linux
git clone https://github.com/3bqriino/optivance.git optivance
cd optivance
python3 -m optivance audit https://example.com --dry-run
```

```powershell
# Windows (PowerShell)
git clone https://github.com/3bqriino/optivance.git optivance
cd optivance
python -m optivance audit https://example.com --dry-run
```

### Option B — Editable Install with Optional Extras (Tier 2)

```bash
# Core package (installs zero external dependencies)
pip install -e .

# Add Draft 2020-12 JSON Schema validation & pytest
pip install -e ".[dev]"

# Optional HTML parsing / Google API extras (all strictly optional)
pip install -e ".[html]"
pip install -e ".[google]"
```

> **Note on `browser` extra (`playwright`):** External Playwright rendering is disabled by default in `scripts/rendering/render_page.py` due to Chromium's unpinned internal DNS resolver. Tier 1 technical audits do not require Playwright.

---

## 3. Using Optivance in an Agent Environment

1. Point your Agent Skills-compatible client (`universal`, `claude`, `codex`, or `antigravity`) at the `optivance/` directory containing `SKILL.md`.
2. Verify strict Agent Skills specification compliance:
   ```bash
   python scripts/core/validate_skill.py --strict-dir-name .
   ```
3. Verify local thin-adapter contracts:
   ```bash
   python -m optivance compat validate
   ```

---

## 4. Running Tests & Benchmarks

```bash
# Full stdlib-only test suite (warnings as errors)
python -W error -m unittest discover -s tests -p "test_*.py"

# Dedicated security regression suite
python -W error -m unittest discover -s tests/security -p "test_*.py"

# Full local ground-truth benchmark suite (F01..F16)
python -m optivance benchmark run

# Held-out intent routing evaluation (45 cases)
python -m optivance eval routing

# License, dependency allowlist, and secret guard
python scripts/core/license_guard.py
```

---

## 5. Configuring Optional Providers

All optional providers are **disabled by default** (`ProviderConfig.enabled=False`) and read credentials strictly from environment variables (never hardcoded):

| Provider | Environment Variable(s) | Scope / Mode |
|---|---|---|
| Google Search Console | `OPTIVANCE_GSC_ACCESS_TOKEN`, `OPTIVANCE_GSC_TOKEN_EXPIRES_AT` | OAuth 2.0 `webmasters.readonly` |
| Google Analytics 4 | `OPTIVANCE_GA4_ACCESS_TOKEN`, `OPTIVANCE_GA4_TOKEN_EXPIRES_AT` | OAuth 2.0 `analytics.readonly` |
| PageSpeed Insights / CrUX | `OPTIVANCE_PSI_API_KEY` | Optional API key |
| Bing Webmaster Tools | `OPTIVANCE_BING_API_KEY` | Official API key |
| IndexNow | `OPTIVANCE_INDEXNOW_KEY` | Site-owned key (requires `Controlled Execution` + `approved_by`) |

Inspect current provider status without making any network calls:

```bash
python -m optivance providers status
```

---

## 6. Understanding Execution Modes

Optivance enforces four execution modes (`scripts/core/audit_gate.py`):
1. **`Discovery` (default):** Strictly read-only analysis, crawling, auditing, and reporting.
2. **`Strategy`:** Planning, briefs, PR angles, repurposing drafts, and experiment design (no external mutations).
3. **`Controlled Execution`:** Approval-gated write operations (such as IndexNow URL submission) requiring explicit `approved_by` attribution.
4. **`Continuous Monitoring`:** Manual or externally scheduled snapshot creation and drift comparison.

---

## 7. Updating Optivance

Pull the latest release tag or extract the new release archive, then rerun:

```bash
python -W error -m unittest discover -s tests -p "test_*.py"
python scripts/core/license_guard.py
```
