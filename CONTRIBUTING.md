# Contributing to Optivance

Thank you for your interest in contributing to **Optivance**.

## Clean-Room MIT Contribution Rules

Optivance is a **100% clean-room, MIT-licensed** open-source project. Every contributor MUST adhere to the following rules:

1. **Original Authoring Only:** All code, schemas, documentation, prompts, and tests MUST be originally authored from public web standards (e.g., Google Search Central, IETF RFC 9309, Sitemaps 0.9, Schema.org, Agent Skills Specification) and first-principles engineering.
2. **Prohibited Material:** Do **NOT** copy or paste code, prose, prompt templates, or phrase lists from external repositories—especially material under copyleft or non-MIT licenses (such as `CC BY-SA`, `GPL`, `AGPL`, `LGPL`, `Apache-2.0`, `CC BY`, or proprietary/unlicensed sources).
3. **Zero Mandatory Runtime Dependencies:** Tier 1 scripts in `scripts/` MUST remain Python 3.11+ standard-library-only. Any third-party package must be justified and placed in an optional extra group in `pyproject.toml`.
4. **No Secret Commits:** Never commit API keys, OAuth tokens, credentials, or private URLs.
5. **Security & Epistemic Discipline:**
   - Never weaken SSRF, redirect, or approval-gate controls.
   - Never fabricate search metrics, rankings, or traffic forecasts.
   - Maintain strict separation between crawlability and indexability, and between severity, confidence, evidence source, and rule provenance.

## Submitting Changes

1. Run the local verification suite before opening a pull request:
   - `python -m compileall -q scripts tests`
   - `python -m unittest discover -s tests -p "test_*.py" -v`
   - `python scripts/core/license_guard.py`
   - `python scripts/core/validate_skill.py`
2. Ensure all five JSON Schemas remain valid Draft 2020-12 and any contract change is documented with compatibility notes and an ADR.
3. Follow our [Code of Conduct](CODE_OF_CONDUCT.md).
