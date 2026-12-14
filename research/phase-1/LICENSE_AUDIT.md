# Optivance — License & Legal Audit

**Research Date:** 2026-12-13  
**Target License for Optivance Original Code & Documentation:** MIT License  
**Legal Caution Notice:** This document is a technical license audit performed by an engineering researcher, **not legal advice**. Any uncertain licensing or attribution question is explicitly flagged for human legal review before public release.

---

## 1. Executive Legal Findings

Direct inspection of `LICENSE`, `NOTICE`, `CONTRIBUTORS.md`, and file-level headers across all four reference repositories revealed **four material licensing risks** that would have caused license contamination or compliance violations if not audited:

1. **`semrush/skills` is Apache License 2.0 + `NOTICE`, NOT MIT.** Copying text or code from `semrush/skills` triggers Apache-2.0 redistribution obligations (including Section 4(d) `NOTICE` preservation, modification notices, and Apache-2.0 patent-retaliation clauses).
2. **`AgriciDaniel/claude-seo` embeds CC BY-SA 4.0 (ShareAlike copyleft) and CC BY 4.0 materials inside an MIT repository:**
   - `scripts/content_humanize.py` (line 24) and `scripts/content_quality.py` (line 67) incorporate a **CC BY-SA 4.0** catalogue of LLM-typical phrasings (Wikipedia "Signs of AI writing"). CC BY-SA 4.0 is a **ShareAlike copyleft** license and is **incompatible** with clean MIT licensing.
   - `skills/seo-flow/` (41 prompt files + `flow-framework.md` + `bibliography.md` + `agents/seo-flow.md`) is licensed under **CC BY 4.0** (`github.com/AgriciDaniel/flow`), carrying mandatory attribution and non-MIT terms.
3. **`B12Labs/skills` is a 25-collection vendored monorepo with heterogeneous and missing licenses:**
   - While root `LICENSE` is MIT and `skills/agentic-seo/LICENSE` is MIT (dual copyright: `Bhanu Namikaze` and `agricidaniel`), sibling directories in the same repository include **Super Design License** (`skills/superdesign/LICENSE` — proprietary/custom), **Apache License 2.0** (`skills/glm-skills/LICENSE`), and **unlicensed directories** (`banker-skills`, `canopy`, `designskills-01`, `superdesign-skill`, `taste-skill`).
4. **Heavy transitive third-party dependency licenses in `claude-seo` (`pyproject.toml`):**
   - Bundling 21 mandatory packages (including `weasyprint`, `lxml`, `trafilatura`, `matplotlib`, `google-ads`, `playwright`) introduces BSD, Apache-2.0, PSF, and LGPL/MPL transitive dependency chains if redistributed in binary/bundled form.

---

## 2. Repository-by-Repository License Audit

### 2.1 `coreyhaines31/marketingskills` (`64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1`)
- **Root License File:** `LICENSE` — MIT License (`Copyright (c) 2025 Corey Haines`).
- **Sub-file Headers:** Word-boundary scan across all 955 files found **zero** copyleft, CC BY, Apache, or proprietary license headers (matches on the word "proprietary" were exclusively marketing prose about "proprietary data").
- **Third-Party Notices:** None required unless copying code/docs verbatim.
- **MIT Compatibility:** Compatible if copied with copyright notice preserved; **Optivance policy:** clean-room original authoring only (no verbatim copying).
- **Human Review Flag:** Low risk (clean MIT). Still verify no partner-contributed integration docs (`tools/integrations/`) are copied.

### 2.2 `AgriciDaniel/claude-seo` (`ab9fe9f15fc835683e1b22cb78ffa6547cfe6bf6`)
- **Root License File:** `LICENSE` — MIT License (`Copyright (c) 2026 agricidaniel`).
- **Per-skill `LICENSE.txt` files:** 23 skills and 3 extensions include `LICENSE.txt` referencing root MIT (`Copyright (c) 2026 AgriciDaniel`).
- **Non-MIT Embedded Content Discovered:**
  1. **`skills/seo-flow/**` & `agents/seo-flow.md` & `CONTRIBUTORS.md:28`:** `License: CC BY 4.0` (`github.com/AgriciDaniel/flow`). **Decision: STRICTLY EXCLUDED.**
  2. **`scripts/content_humanize.py:24` & `scripts/content_quality.py:67`:** References `CC BY-SA 4.0` LLM-phrasing list. **Decision: STRICTLY EXCLUDED** (ShareAlike copyleft incompatibility with MIT).
- **Runtime Dependencies (`pyproject.toml`):** 21 packages; Optivance rejects mandatory heavy dependencies in favor of Python 3.11+ stdlib-first architecture.
- **MIT Compatibility:** Root is MIT, but **partial repository is NOT MIT-compatible**. Never bulk-copy from `claude-seo`.
- **Human Review Flag:** **HIGH — Do not reuse `seo-flow` or `content_humanize`/`content_quality` phrase lists.** Write all Optivance code and documentation from scratch.

### 2.3 `B12Labs/skills` (`dba5858480240029bd2e82636f0b1d025f47f855`)
- **Root License File:** `LICENSE` — MIT License (`Copyright (c) 2026 B12Labs`).
- **Target Subdirectory (`skills/agentic-seo/LICENSE`):** MIT License with dual copyright:
  - `Copyright (c) 2026 Bhanu Namikaze`
  - `Copyright (c) 2026 agricidaniel`
  - Includes `.upstream-sha` (`337069435d16c68071523f488841b882e35d9767`), confirming it is a vendored mirror of an upstream fork of `claude-seo`.
- **Sibling Vendored Collections (Out of Scope, Audited for Risk):**
  - `skills/superdesign/LICENSE` → `Super Design License` (non-OSI/custom — DO NOT TOUCH).
  - `skills/glm-skills/LICENSE` → `Apache License` (Apache-2.0).
  - `skills/claude/THIRD_PARTY_NOTICES.md` + per-skill `LICENSE.txt`.
  - Multiple directories lack any top-level `LICENSE` file (`banker-skills`, `canopy`, `designskills-01`, `superdesign-skill`, `taste-skill`) — default copyright ("All Rights Reserved") applies!
- **MIT Compatibility:** Only `skills/agentic-seo/` carries an explicit MIT license, and even there its upstream lineage (`Bhanu Namikaze` + `agricidaniel`) must be respected.
- **Human Review Flag:** **MEDIUM-HIGH — Treat `B12Labs/skills` strictly as read-only research.** Do not copy files from any vendored collection.

### 2.4 `semrush/skills` (`019ab369403c0e816707edae6194fa3bb47dfcd0`)
- **Root License File:** `LICENSE` — **Apache License, Version 2.0** (January 2004).
- **Mandatory Notice File:** `NOTICE`:
  ```text
  Semrush Skills
  Copyright 2026 Semrush Inc.

  This product includes documentation developed at Semrush.
  ```
- **Patent & Redistribution Clauses:** Apache-2.0 includes an express patent license (Section 3) with patent-litigation termination, requires carrying `NOTICE` (Section 4(d)), and requires marking modified files (Section 4(b)).
- **MIT Compatibility:** Apache-2.0 code/docs **cannot** be re-licensed as plain MIT; including Apache-2.0 material inside an MIT repo requires dual-licensing those components under Apache-2.0 and preserving `NOTICE`.
- **Human Review Flag:** **HIGH — Zero verbatim text or structural template copying from `semrush/skills`.** Only uncopyrightable general architectural ideas (e.g., separating rule provenance from evidence provenance, graceful fallback ladders, API cost warnings) may inspire Optivance's independently authored design.

---

## 3. Clean-Room Governance Policy for Optivance

To ensure Optivance v1.0 can be released cleanly under the **MIT License** with zero copyleft or mixed-license contamination:

1. **100% Original Authoring:** Every `SKILL.md`, `references/*.md`, `scripts/*.py`, `schemas/*.json`, `evals/*`, and `docs/*.md` file in Optivance MUST be written originally from public standards (Google Search Central, RFC 9309, sitemaps.org, Schema.org, Agent Skills spec) and first-principles engineering.
2. **Zero Code/Prose Import Rule:** No source files, prompt templates, regex phrase lists, or reference prose may be copied from `marketingskills`, `claude-seo`, `B12Labs/skills`, or `semrush/skills`.
3. **Mandatory Provenance & Notices:**
   - Maintain `SOURCES.md` recording all official documentation URLs, verification dates, and research inspirations.
   - Maintain `THIRD_PARTY_NOTICES` for any optional third-party libraries or schemas explicitly bundled in the future (initially empty/minimal because core scripts are Python 3.11+ stdlib-only).
4. **Contributor Gate (`CONTRIBUTING.md`):** Require contributors to certify that submissions are original MIT-compatible work and do not import CC BY-SA, GPL, proprietary, or unattributed third-party prompt lists.
5. **Pre-Release Human Legal Review:** Before tagging `v1.0.0`, a human maintainer (or legal counsel if desired) should review `LICENSE`, `SOURCES.md`, `THIRD_PARTY_NOTICES`, and any optional dependency list in `pyproject.toml`.
