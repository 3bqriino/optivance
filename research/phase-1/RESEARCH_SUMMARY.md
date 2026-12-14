# Optivance — Phase 1 Research Summary

**Research Date:** 2026-12-13  
**Scope:** Direct reverse-engineering of 4 public SEO/marketing skill repositories, forensic license audit, official search/API standards verification, gap analysis, and architectural validation of Optivance v1.0 → v1.1.

---

## Executive Highlights

1. **All 4 reference repositories were cloned and directly inspected at exact commits:**
   - `coreyhaines31/marketingskills` (`64d38bd`, 955 files, 53 skills)
   - `AgriciDaniel/claude-seo` (`ab9fe9f`, 669 files, 41 skills, 24 agents, 75 core scripts, 4 hooks)
   - `B12Labs/skills` (`dba5858`, 11,818-file vendored monorepo; `skills/agentic-seo/` has 91 files, 33 scripts, 10 agents — verified as a vendored fork of `claude-seo`)
   - `semrush/skills` (`019ab36`, 13 files, 8 pure-Markdown skills, 0 scripts)

2. **Four critical legal/licensing findings protect Optivance's MIT release:**
   - `semrush/skills` is **Apache-2.0 + `NOTICE`** (not MIT).
   - `claude-seo` embeds **CC BY-SA 4.0** (copyleft) LLM-phrasing lists in `scripts/content_humanize.py` & `scripts/content_quality.py`, plus **CC BY 4.0** prompts in `skills/seo-flow/`.
   - `B12Labs/skills` vendors 25 collections including **Super Design License** and **unlicensed folders**.
   - **Decision:** Optivance will be **100% clean-room original code & documentation under MIT**, with zero verbatim copying from any reference repository.

3. **Empirical validation of Optivance's single-skill architecture:**
   - `marketingskills` empirically measured that Claude Code caps skill listings at ~30,000 chars, causing multi-skill packs (53 skills) to truncate descriptions and miss triggers. Optivance's **single primary skill (`optivance`) + progressive disclosure `references/`** avoids this failure mode entirely.

4. **Major architectural improvements from v1.0 → v1.1:**
   - Consolidated 7 overlapping engines (76 modules) into **5 cohesive engines (26 modules)**.
   - Defined **3 Runtime Tiers** (Tier 0 zero-code/read-only, Tier 1 Python 3.11+ stdlib-only, Tier 2 optional extras) to guarantee lightweight portability without mandatory Playwright/WeasyPrint.
   - Added a shared **`scripts/core/`** runtime (DNS-pinned SSRF protection, robots-aware HTTP client, contracts, cache, API budget ledger).
   - Specified **5 versioned JSON Schema Draft 2020-12 contracts** (`WebsiteProfile`, `UrlInventory`, `SeoFinding`, `ActionPlan`, `PerformanceSnapshot`) with orthogonal Severity, Confidence, Rule Provenance, and Evidence Source.
   - Designed a deterministic **4-mode execution safety policy** and a **16-fixture ground-truth benchmark suite**.

5. **Production Status:** No production `SKILL.md`, scripts, or implementation modules were created during Phase 1. All deliverables reside exclusively in `research/phase-1/`.
