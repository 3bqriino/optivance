# THIRD_PARTY_NOTICES (Draft for Optivance v1.0)

**Status:** Draft — Phase 1 Research Baseline (2026-12-13)  
**Project License:** MIT License (for all original Optivance code and documentation)

---

## Policy Statement

Optivance v1.0 is designed as an **independently authored, clean-room MIT-licensed project** using Python 3.11+ standard-library-first scripts and original Markdown knowledge modules derived from official public web standards.

Optivance does **not** copy or redistribute source code, prompt libraries, or documentation prose from the four Phase 1 research reference repositories (`coreyhaines31/marketingskills`, `AgriciDaniel/claude-seo`, `B12Labs/skills`, or `semrush/skills`).

---

## Optional Runtime Dependencies (Not Bundled in Repository)

Users who opt into optional extras (e.g., `pip install optivance[html]`, `optivance[browser]`, `optivance[google]`) install third-party packages directly from PyPI under their respective licenses:

| Optional Extra | Package | Typical License (Verify at Pin Time) | Purpose |
|---|---|---|---|
| `html` | `beautifulsoup4` | MIT | Optional tolerant HTML parsing fallback |
| `browser` | `playwright` | Apache-2.0 | Optional headless JS rendering & DOM inspection |
| `google` | `google-auth`, `google-api-python-client` | Apache-2.0 | Optional Google Search Console / GA4 API authentication |
| `validation` | `jsonschema` | MIT | Optional strict JSON Schema Draft 2020-12 validation |

*Note: Exact package versions and verified SPDX license identifiers must be recorded here if any third-party code is ever vendored or distributed in a packaged bundle.*

---

## Referenced Public Standards & Specifications

Optivance implements checks and contracts aligned with the following open standards:

- **Agent Skills Specification** — `https://agentskills.io/specification`
- **Robots Exclusion Protocol (IETF RFC 9309)** — `https://www.rfc-editor.org/rfc/rfc9309`
- **Sitemaps XML Protocol 0.9** — `https://www.sitemaps.org/protocol.html`
- **Schema.org Vocabulary** — `https://schema.org/`
- **IndexNow Protocol** — `https://www.indexnow.org/`
- **JSON Schema Draft 2020-12** — `https://json-schema.org/`

---

## Research Acknowledgements (Non-Code Conceptual Inspiration Only)

During Phase 1 research (2026-12-13), the following public repositories were inspected solely for architectural benchmarking and gap analysis (no code or documentation was copied):

1. `coreyhaines31/marketingskills` (MIT) — Commit `64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1`
2. `AgriciDaniel/claude-seo` (MIT root; contains CC BY 4.0 and CC BY-SA 4.0 components which were strictly excluded) — Commit `ab9fe9f15fc835683e1b22cb78ffa6547cfe6bf6`
3. `B12Labs/skills` (`skills/agentic-seo`, MIT) — Commit `dba5858480240029bd2e82636f0b1d025f47f855`
4. `semrush/skills` (Apache-2.0 + `NOTICE`, Copyright 2026 Semrush Inc.; strictly excluded from code/text reuse) — Commit `019ab369403c0e816707edae6194fa3bb47dfcd0`
