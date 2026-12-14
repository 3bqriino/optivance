# Optivance Quick Start

Get from zero to a validated Tier 1 SEO & benchmark run in under 2 minutes with **Python 3.11+ and zero pip packages**.

---

## Step 1 — Check Prerequisites

```bash
python --version
# Expected: Python 3.11.x, 3.12.x, or 3.13.x
```

Ensure your working directory is the `optivance` repository root (containing `SKILL.md` and `pyproject.toml`).

---

## Step 2 — Run a Safe Dry-Run Audit

Validate a target URL and inspect the default `Discovery` safety envelope without sending any network packets:

```bash
python -m optivance audit https://example.com --dry-run
```

---

## Step 3 — Run a Local Ground-Truth Benchmark (`F01`–`F16`)

Execute Optivance's self-contained local benchmark (spawns ephemeral `127.0.0.1:0` synthetic servers; makes zero external internet requests):

```bash
python -m optivance benchmark run --fixture F01 --no-scale
```

To run all 16 fixtures (`F01`–`F16`) and inspect Precision, Recall, Evidence Completeness, `AuditGate` Verification, Routing Accuracy, and Execution Safety:

```bash
python -m optivance benchmark run
```

---

## Step 4 — Render a Safe Standalone HTML Report

Given any audit JSON file (e.g., from `python -m optivance audit <url> --format json --output audit.json`):

```bash
python -m optivance report render audit.json --format html --output report.html
```

The resulting HTML file is self-contained (inline CSS, strict `Content-Security-Policy`, zero remote scripts/fonts/images, full secret redaction, and strict HTML escaping).

---

## Step 5 — Run the Complete Validation Suite

```bash
python -W error -m unittest discover -s tests -p "test_*.py"
python scripts/core/license_guard.py
python -m optivance eval routing
python -m optivance compat validate
```
