# Optivance — Phase 2.2 License & Dependency Compliance Report

**Date:** 2026-12-13  
**Target Project License:** MIT License (`LICENSE`)

---

## 1. Automated Compliance Results

Executed `python scripts/core/license_guard.py`:
- **Status:** `PASSED` (Exit Code `0`)
- **Root `LICENSE`:** Present, verified standard MIT License text.
- **Mandatory Runtime Dependencies (`pyproject.toml`):** `[]` (ZERO mandatory third-party packages).
- **Optional Dependencies Allowlist Check:** All 6 declared optional packages (`jsonschema`, `pytest`, `beautifulsoup4`, `playwright`, `google-auth`, `google-api-python-client`) are explicitly allowlisted and documented in `THIRD_PARTY_NOTICES`.
- **Prohibited License & Copied-Source Scan:** `0` matches across active repository code, schemas, tests, and docs (blocks `CC BY-SA`, `GPL`/`AGPL`/`LGPL`, `Apache License, Version 2.0` headers, `Super Design License`, and copyright lines from Phase 1 reference repositories).
- **Secret Scan:** `0` matches.

---

## 2. Optional Dependency License Inventory (Not Bundled)

| Extra Group | Package | Version Constraint | Expected SPDX License | Bundled in Repo? |
|---|---|---|---|---|
| `validation`, `dev` | `jsonschema` | `>=4.23,<5` | `MIT` | No |
| `dev` | `pytest` | `>=8.0,<9` | `MIT` | No |
| `html` | `beautifulsoup4` | `>=4.12,<5` | `MIT` | No |
| `browser` | `playwright` | `>=1.45,<2` | `Apache-2.0` | No |
| `google` | `google-auth` | `>=2.30,<3` | `Apache-2.0` | No |
| `google` | `google-api-python-client` | `>=2.140,<3` | `Apache-2.0` | No |

---

## 3. Clean-Room Verification & Legal Caution

- Every file created in Phase 2.2 (code, JSON schemas, CI workflows, tests, and documentation) was authored originally from public open standards listed in `SOURCES.md`.
- Zero files, prompt templates, or phrase lists were copied from the four Phase 1 reference repositories (`coreyhaines31/marketingskills`, `AgriciDaniel/claude-seo`, `B12Labs/skills`, `semrush/skills`).
- **Legal Notice:** `scripts/core/license_guard.py` is an automated enforcement and early-warning layer, **not a substitute for human legal review** prior to public `v1.0.0` release.
