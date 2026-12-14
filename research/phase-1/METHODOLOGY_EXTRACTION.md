# Optivance — Methodology Extraction

**Research Date:** 2026-12-13  
**Policy:** This document extracts operational methodologies, inputs, validation mechanisms, failure modes, and limitations from the four reference repositories in original engineering prose. No protected source code or verbatim prompt libraries are copied.

---

## 1. Progressive Disclosure & Context-Budgeted Routing

- **Source:** `coreyhaines31/marketingskills` (`64d38bd`, `evals/triggers/README.md`, `skills/seo-audit/SKILL.md`, `skills/ai-seo/SKILL.md`)
- **Problem Solved:** AI coding agents cap the skill metadata index injected into the system prompt (empirically measured in `marketingskills` at ~30,000 characters in Claude Code). When dozens of separate skills are installed, descriptions get truncated to bare names, causing routing failures on advice/judgment queries.
- **How It Operates:**
  - Keeps top-level `SKILL.md` descriptions concise (≤500 chars) and phrasing-oriented (what the user wants + judgment questions answered + negative routing to neighboring modules).
  - Inside `SKILL.md`, uses a **Reference Routing table** mapping user intent to local `references/*.md` files loaded strictly on demand.
  - Checks for a shared project context file (e.g., `.agents/product-marketing.md`) before asking repetitive intake questions.
- **Validation Method:** Held-out trigger eval suites (`prompts.json`, `heldout.json`..`heldout4.json`) run under both isolated and crowded (+90 other skills) conditions.
- **Failure Cases / Limitations:** Multi-skill packs still suffer ~7% missed triggers on open-ended judgment prompts in crowded environments; a single primary skill with internal routing eliminates inter-skill competition at the host level.
- **License Restrictions:** MIT (concepts are general engineering practices; write original routing tables).

---

## 2. DNS-Pinned SSRF Protection & Browser Egress Guard

- **Source:** `AgriciDaniel/claude-seo` (`ab9fe9f`, `scripts/url_safety.py`, `scripts/browser_proxy.py`)
- **Problem Solved:** SEO crawlers and page fetchers accept arbitrary user-supplied URLs and follow redirects, creating severe Server-Side Request Forgery (SSRF) and DNS rebinding risks against `localhost`, RFC 1918 private networks, Tailscale/CGNAT, IPv6 transition ranges (NAT64, 6to4, Teredo), and cloud metadata endpoints (`169.254.169.254`).
- **How It Operates:**
  1. Rejects non-`http(s)` schemes, missing hostnames, hard-blocked metadata/localhost hostnames, and non-public IP literals.
  2. Resolves both `A` and `AAAA` records via `socket.getaddrinfo`, validating every returned IP before connecting.
  3. Pins the validated IP at the socket/connection layer while preserving the original hostname in the HTTP `Host` header and TLS SNI, preventing TOCTOU DNS rebinding.
  4. Supports an explicit opt-in local target allowlist (`LOCAL_TARGETS`) **only** for the top-level user URL—never for redirect hops, subresources, or browser egress, and never for cloud metadata IPs.
- **Failure Cases / Limitations:** Threading requires synchronization around resolver overrides; stdlib-only HTTP clients need clean socket-level or custom `HTTPConnection` pinning without requiring `requests`.
- **License Restrictions:** MIT (implement cleanly in stdlib-first Python for Optivance).

---

## 3. Fail-Closed Audit Honesty & Verification Pipeline

- **Sources:**
  - `AgriciDaniel/claude-seo` (`ab9fe9f`, `scripts/validate_audit_data.py`)
  - `B12Labs/skills` → `skills/agentic-seo` (`dba5858`, `scripts/finding_verifier.py`, `resources/agents/seo-verifier.md`)
  - `semrush/skills` (`019ab36`, all 8 `SKILL.md` files)
- **Problem Solved:** LLMs frequently hallucinate numeric search volumes, invent keyword difficulty scores, fabricate Google PAA questions, report duplicate findings across subagents, or contradict measured script data (e.g., claiming "no schema" when JSON-LD was injected by JS or already detected).
- **How It Operates (Combined Pattern):**
  1. **Rule vs. Evidence Provenance Separation (Semrush):** Every claim carries both rule provenance (official platform requirement / industry heuristic / configurable default) and evidence provenance (first-party API / direct HTTP / rendered DOM / commercial provider / user export / model inference).
  2. **Deterministic Verification (`finding_verifier.py`):** Deduplicates findings by normalized issue key + URL, cross-checks claims against measured evidence context, suppresses contradicted findings with logged reasons, downgrades evidence-less claims to `Hypothesis`, and prevents environment/network failures from being reported as site defects.
  3. **Fail-Closed Honesty Gate (`validate_audit_data.py`):** Blocks report generation if numeric keyword metrics come from unmeasured sources (`web_search`, `autocomplete`, `inferred`), if arithmetic totals mismatch, or if fix kits contain unreplaced placeholders.
- **Failure Cases / Limitations:** Rule-based verifiers can miss semantic contradictions unless findings adhere to a strict JSON schema with typed `evidence_source` and `confidence` fields.
- **License Restrictions:** MIT (`claude-seo`, `agentic-seo`) and Apache-2.0 (`semrush/skills`). Optivance must author an original unified schema and verifier.

---

## 4. Deterministic Pre-Tool Security & Budget Gates

- **Source:** `AgriciDaniel/claude-seo` (`ab9fe9f`, `hooks/hooks.json`, `hooks/pretool-guard.py`, `scripts/dataforseo_costs.py`)
- **Problem Solved:** Autonomous agents can accidentally mutate analytics databases, blow through paid API budgets in loops, or read/leak local credential stores into LLM context and reports.
- **How It Operates:**
  - **Read-only query gate:** Parses SQL/HogQL calls and allows only `SELECT`/`WITH`, blocking stacked statements and mutating keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, etc.).
  - **API spend ledger & budget cap:** Tracks daily API spend locally; hard-blocks calls when daily budget is exceeded or the ledger is corrupted; requires user confirmation for high-cost endpoints.
  - **Credential isolation gate:** Blocks direct LLM file reads/edits of credential directories and `.env`/secret files so credentials are only accessed inside scripts and never enter model context.
- **Failure Cases / Limitations:** Hook formats (`PreToolUse`/`PostToolUse`) are client-specific (Claude Code / Copilot CLI). Optivance must enforce equivalent safety inside its own Python scripts AND expose optional client hooks via `adapters/`.
- **License Restrictions:** MIT (original implementation required).

---

## 5. Graceful Degradation & Provider Fallback Ladders

- **Source:** `semrush/skills` (`019ab36`, `keyword-research`, `serp-analysis`, `technical-seo-audit`, `content-brief`, `backlink-audit`)
- **Problem Solved:** Commercial SEO APIs/MCPs may be unconnected, unauthenticated, read-only, or out of quota. Skills that hard-depend on paid tools fail completely.
- **How It Operates:**
  - Defines an explicit ranked **Fallback Ladder** per workflow (e.g., 1. Connected Provider API/MCP → 2. User-supplied CSV/JSON export → 3. Free first-party APIs [GSC/PSI/Bing] + direct HTTP/DOM crawl → 4. Manual sample + user context).
  - Stops only the failed branch, discloses what is unavailable and which conclusions are impacted, marks missing metrics `unknown` (never guessed), and proceeds with appropriately reduced confidence.
  - Preserves conflicting values across providers with report name, locale, and timestamp instead of silently merging them.
- **License Restrictions:** Apache-2.0 in `semrush/skills` (do not copy text; independently design Optivance's provider-adapter fallback contract).

---

## 6. SEO Drift & Regression Monitoring

- **Source:** `AgriciDaniel/claude-seo` (`ab9fe9f`, `skills/seo-drift/`, `scripts/drift_baseline.py`, `drift_compare.py`, `drift_history.py`)
- **Problem Solved:** Point-in-time audits miss silent regressions introduced by deployments (accidental `noindex`, canonical flips, title rewrites, schema removal, CWV degradation, content drops).
- **How It Operates:**
  - Stores normalized URL snapshots (HTTP status, canonical, robots directives, title/meta/H1, content hash, JSON-LD types, CWV metrics) in local storage (SQLite in `claude-seo`).
  - Applies deterministic comparison rules categorized by severity (`CRITICAL`, `WARNING`, `INFO`) between current state and baseline.
- **Failure Cases / Limitations:** SQLite works well locally (stdlib `sqlite3`, zero external DB server), though flat JSON snapshots are even simpler for Git-tracked CI diffing.
- **License Restrictions:** MIT (author original diff engine in Optivance).

---

## 7. Evidence-Based AI Search (GEO/AEO) & Agent Readiness

- **Sources:**
  - `AgriciDaniel/claude-seo` (`ab9fe9f`, `skills/seo-geo/references/llmstxt-evidence.md`, `skills/seo-agentic/`)
  - `coreyhaines31/marketingskills` (`64d38bd`, `skills/ai-seo/` + 16 references)
- **Problem Solved:** The GEO/AEO space is flooded with hype (e.g., claiming `/llms.txt` boosts Google rankings or that schema guarantees ChatGPT citations).
- **How It Operates:**
  - Separates **AI search engines by underlying index** (Google Search index for AI Overviews/AI Mode; Bing/web index for ChatGPT/Copilot; independent/Brave/web indexes for Perplexity/Claude).
  - Separates **training crawlers** (`GPTBot`, `ClaudeBot`, `Google-Extended`) from **search/user-fetch crawlers** (`OAI-SearchBot`, `ChatGPT-User`, `Claude-SearchBot`, `Claude-User`, `PerplexityBot`, `Perplexity-User`).
  - Audits `/llms.txt` strictly as an **informational / developer-docs optionality check**, explicitly citing Google's official documentation that Google Search ignores it.
  - Audits **fact consistency** (pricing, limits, specs matching across pages/docs) and **citation vs. recommendation** gaps.
- **Failure Cases / Limitations:** AI answer visibility is inherently stochastic and cannot be measured with deterministic precision from a single prompt; multi-run prompt portfolios and branded search/delayed attribution proxies are required.
- **License Restrictions:** MIT (author original evidence-tiered references with direct official citations).

---

## 8. Information-Gain Gate & Programmatic SEO Safeguards

- **Source:** `coreyhaines31/marketingskills` (`64d38bd`, `skills/content-strategy/SKILL.md`, `skills/programmatic-seo/SKILL.md`)
- **Problem Solved:** Prevents agents from generating thin, repetitive SEO content that violates Google's Scaled Content Abuse spam policy.
- **How It Operates:**
  - **Information-Gain Gate:** Requires articulating in one concrete sentence what a new piece adds over current top-ranking results (original data, real product example, interactive tool/template, clearer synthesis) before writing.
  - **Data Defensibility Hierarchy:** Ranks programmatic data sources (1. Proprietary → 2. Product-derived → 3. User-generated → 4. Licensed → 5. Public/weakest) and enforces subfolder architecture and unique value per URL.
- **License Restrictions:** MIT (original implementation).

---

## 9. Prompt-Injection & Static-HTML Schema Limitations

- **Source:** `coreyhaines31/marketingskills` (`64d38bd`, `skills/seo-audit/SKILL.md`)
- **Problem Solved:** Two common agentic SEO failure modes: (1) executing adversarial instructions hidden in crawled web pages, and (2) falsely reporting "missing schema" because `curl`/`web_fetch` cannot see client-side JS-injected JSON-LD.
- **How It Operates:**
  - Explicitly classifies all fetched HTML, meta tags, and page copy as **untrusted data**.
  - Forbids reporting "no schema found" as `Confirmed` from raw static HTML alone without rendered-DOM verification or Rich Results Test evidence (must be labeled `Low`/`Medium` confidence with JS-rendering caveat).
- **License Restrictions:** MIT (original implementation).
