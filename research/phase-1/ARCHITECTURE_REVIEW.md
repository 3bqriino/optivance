# Optivance — Architecture Review (Challenging Specification v1.0)

**Research Date:** 2026-12-13  
**Baseline Reviewed:** `OPTIVANCE — Research Dossier & Architecture Specification v1.0`  
**Objective:** Technically stress-test v1.0 against empirical Phase 1 findings and recommend concrete improvements for v1.1.

---

## 1. Point-by-Point Technical Challenge of Architecture v1.0

### 1.1 Are 7 Engines the Right Abstraction?
- **v1.0 Design:** 7 engines (`Intelligence Core`, `Discovery`, `Search Optimization`, `AI Search`, `Content Intelligence`, `Growth Intelligence`, `Measurement & Execution`) containing 76 named modules.
- **Technical Critique:**
  - **Overlap & Granularity Bloat:** 76 distinct modules across 7 engines creates unnecessary taxonomy overhead. Several modules overlap directly:
    - `Technical SEO`, `Crawlability Analysis`, `Redirect Discovery`, `Core Web Vitals`, and `JavaScript Rendering Analysis` span Engine 02 and Engine 03.
    - `Search Visibility Monitoring`, `AI Search Visibility Monitoring`, `Crawl Monitoring`, and `Change Detection` span Engine 04 and Engine 07.
    - `Content Auditing` (Engine 05) overlaps heavily with `On-Page SEO` (Engine 03).
  - **Cognitive & Context Cost:** If an agent has to route across 76 fine-grained modules, routing accuracy degrades and reference files fragment into tiny stubs.
- **Recommendation (v1.1):** Consolidate into **5 cohesive layers / domains** (or retain a clean **5-Engine Architecture**: `01 Core & Safety`, `02 Discovery & Technical`, `03 Search, Content & AI Visibility`, `04 Organic Growth`, `05 Measurement, Verification & Execution`) with **~24–28 well-bounded capability modules** mapped cleanly to `references/` files.

### 1.2 Are Specialist Agents (`agents/`) Necessary?
- **v1.0 Design:** 6 optional specialist agent markdown files (`technical-specialist.md`, `crawler-specialist.md`, `content-specialist.md`, `search-specialist.md`, `growth-specialist.md`, `verification-specialist.md`).
- **Technical Critique:**
  - Good instinct in v1.0 to make them optional ("must not assume every compatible client supports autonomous subagent spawning").
  - However, maintaining separate prompt definitions in `agents/` that duplicate instructions in `references/` causes drift (observed in `claude-seo` where 20 agents + 29 skills drift over time).
- **Recommendation (v1.1):** Keep `agents/` as **thin role wrappers** (≤40 lines each) that simply declare scope, tool constraints, and which `references/` + `schemas/` to load—never duplicating domain knowledge. Reduce from 6 to **4 core optional roles**: `technical-auditor`, `content-ai-analyst`, `growth-strategist`, and `independent-verifier` (where `independent-verifier` runs the fail-closed verification pass).

### 1.3 Can a Single Skill Route Effectively?
- **Empirical Evidence:** `marketingskills`'s trigger-eval benchmark (`evals/triggers/README.md`) proved that Claude Code caps skill listings at ~30,000 chars and multi-skill packs (53 skills) suffer truncation and inter-skill confusion.
- **Verdict:** **VALIDATED.** A **single primary Agent Skill (`SKILL.md`)** with a concise ≤500-char description and an internal **Intent → Reference Routing Table** is demonstrably superior to 40+ separate skills for v1.0.

### 1.4 Does v1.0 Follow Agent Skills Conventions?
- **Technical Critique:** Almost, with two minor adjustments:
  - Agent Skills spec (`agentskills.io/specification`) expects `SKILL.md`, `scripts/`, `references/`, `assets/`.
  - v1.0 puts `templates/` and `schemas/` at root; keeping `schemas/` at root is fine for repo tooling, and `assets/` can hold report/schema templates to align strictly with the spec.
  - Also, `SKILL.md` frontmatter `name` MUST be `optivance` (matching parent directory `optivance/`).

### 1.5 Should Integrations Be Adapters or Independent Modules?
- **Technical Critique:** Independent vendor modules (as in `claude-seo/extensions/`) create fragmented CLI flags, inconsistent auth, and incompatible output formats.
- **Recommendation (v1.1):** Use a **unified `ProviderAdapter` interface** inside `integrations/` (`integrations/base.py` + `google/`, `bing/`, `optional/`) where every adapter declares capabilities, quota limits, auth status, and emits normalized JSON matching `DATA_CONTRACTS.md`. Optional commercial adapters remain installable without touching core scripts.

### 1.6 Do Scripts Need a Common Runtime?
- **Technical Critique:** Yes—without a shared core helper (`scripts/core/`), every script re-implements HTTP fetching, SSRF protection, JSON output, error handling, and exit codes inconsistently (a major weakness in `agentic-seo/scripts/`).
- **Recommendation (v1.1):** Create a lightweight, **zero-dependency stdlib package** `scripts/core/` containing:
  - `url_safety.py` (DNS-pinned SSRF guard + opt-in local allowlist)
  - `http_client.py` (rate-limited, honest User-Agent, robots.txt-aware fetcher)
  - `contracts.py` (dataclass/JSON serialization & validation for the 5 schemas)
  - `cache.py` (local file cache with TTL & freshness timestamps)
  - `budget.py` (API quota/cost ledger & guardrails)
  - `cli.py` (uniform `--json`, `--output`, `--mode`, exit codes)

### 1.7 Is a Database Necessary?
- **v1.0 Design:** "No mandatory database."
- **Technical Critique:** **VALIDATED.** For v1.0, **flat JSON / JSONL files** in a local workspace `.optivance/` directory are transparent, Git-diffable, inspectable by any AI agent via `read_file`, and require zero DB setup. Optional stdlib `sqlite3` indexing can be added in Phase 7+ only if inventories exceed ~10,000 URLs.

### 1.8 Should Python Be Mandatory?
- **Technical Critique:** Python 3.11+ is the best choice for deterministic scripts (rich stdlib: `urllib`, `http.client`, `html.parser`, `xml.etree.ElementTree`, `ipaddress`, `socket`, `json`, `sqlite3`, `unittest`).
- **Critical Caveat:** What if the host agent environment has **no shell or no Python** (e.g., web-only chat or restricted sandbox)?
- **Recommendation (v1.1):** Define **Tiered Execution Levels**:
  - **Tier 0 (Pure Knowledge / Read-Only):** Works with zero Python/shell using `SKILL.md` + `references/` + user-supplied exports/URLs (Confidence capped appropriately).
  - **Tier 1 (Core Deterministic — Recommended):** Python 3.11+ **stdlib only** (zero `pip install` needed).
  - **Tier 2 (Enhanced Optional):** Optional `beautifulsoup4`, `playwright` (JS rendering), and free/paid API adapters.

### 1.9 Should Browser Automation Be Optional?
- **Verdict:** **STRONGLY VALIDATED.** Playwright/Chromium adds ~300–500 MB and breaks in many containers/CI/Windows sandboxes. Keep it strictly Tier 2 optional, AND mandate that whenever a check runs without JS rendering (Tier 1), JS-dependent findings (like "missing schema" or "empty SPA body") are automatically capped at `Low`/`Medium` confidence with an explicit `js_rendering_not_verified` limitation flag.

### 1.10 Can Optivance Operate in Read-Only Environments?
- **Technical Critique:** v1.0 did not explicitly design for read-only filesystems (e.g., containerized sandboxes where writing cache/reports to the repo fails).
- **Recommendation (v1.1):** All Tier 1 scripts MUST default to **stdout JSON** (`--json`) and only write files when `--output` is explicitly specified or a writable cache dir (`OPTIVANCE_CACHE_DIR` / temp dir) is available; cache failures degrade silently to uncached mode.

---

## 2. Summary of Recommended Changes (v1.0 → v1.1)

| Area | v1.0 Baseline | v1.1 Revised Architecture |
|---|---|---|
| **Engine Taxonomy** | 7 engines, 76 modules (overlapping) | **5 streamlined engines, 26 non-overlapping modules** |
| **Runtime Tiers** | Python 3.11+ assumed | **3 explicit tiers** (Tier 0: Zero-code/Read-only, Tier 1: Python 3.11+ stdlib-only, Tier 2: Optional extras) |
| **Shared Script Core** | Separate script folders only | Added **`scripts/core/`** (SSRF guard, HTTP client, contracts, cache, budget, CLI) |
| **Specialist Agents** | 6 optional agent files | **4 thin role wrappers** referencing `references/` (zero instruction duplication) |
| **Verification Gate** | Conceptual step in workflow | **Mandatory fail-closed verification script** (`verify_findings.py` + `audit_gate.py`) |
| **Storage** | Unspecified | **Flat JSON/JSONL in `.optivance/`** (stdout-first in read-only environments; optional stdlib `sqlite3` for >10k URLs) |
| **Epistemic Tagging** | Severity + Confidence | Added **`rule_provenance`** (`official`, `industry`, `experimental`, `configurable`) + **`evidence_source`** separation |
| **Security** | High-level rules | Concrete **DNS-pinned SSRF**, **prompt-injection isolation**, **credential store isolation**, **API spend ledger**, and **rollback manifests** |
