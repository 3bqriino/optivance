# Optivance — Official Standards & Technical Research

**Research Date:** 2026-12-13  
**Epistemic Classification Legend:**
- **[OFFICIAL]:** Documented search-engine, API, or IETF/open-standard requirement.
- **[INDUSTRY]:** Established practitioner best practice supported by broad consensus.
- **[EXPERIMENTAL]:** Emerging practice with partial or evolving platform support; never presented as a guaranteed ranking factor.
- **[UNVERIFIED]:** Speculative claim lacking official confirmation or reproducible evidence.

---

## 1. Agent Skills Specification

- **Source:** `https://agentskills.io/specification` (Verified: 2026-12-13)
- **Status:** **[OFFICIAL]**
- **Required Structure:** Self-contained skill directory matching the frontmatter `name`, containing mandatory `SKILL.md` and optional `scripts/`, `references/`, `assets/`.
- **YAML Frontmatter Contract:**
  - `name` (Required): max 64 chars, lowercase `a-z`, `0-9`, `-` only, no leading/trailing hyphen, must match parent folder name.
  - `description` (Required): max 1,024 chars (recommended ≤500 chars based on empirical host truncation limits), explains what the skill does and when to activate.
  - `license` (Optional): license name or bundled license reference.
  - `compatibility` (Optional): max 500 chars, runtime/environment constraints.
  - `metadata` (Optional): string-to-string key-value map (`author`, `version`, etc.).
  - `allowed-tools` (Optional / Experimental): space-separated pre-approved tool list.
- **Progressive Disclosure:** Host agents index only `name` + `description` at startup and load `SKILL.md` + `references/` on demand.

---

## 2. Google Search Essentials, Spam Policies & Canonicalization

- **Sources:**
  - Google Search Central: `https://developers.google.com/search/docs`
  - Google Search Essentials: `https://developers.google.com/search/docs/essentials`
  - Google Spam Policies: `https://developers.google.com/search/docs/essentials/spam-policies`
  - Verified: 2026-12-13
- **Key Requirements ([OFFICIAL]):**
  - **Scaled Content Abuse:** Generating many unoriginal pages primarily to manipulate rankings—whether via AI, automation, scraping, or humans—violates Google Spam Policies. Programmatic SEO is permitted ONLY when each URL delivers distinct, original, user-focused value.
  - **Canonicalization:** `rel="canonical"` (HTML `<link>` or HTTP `Link` header) is a **strong hint**, not an absolute directive. Self-referencing canonicals prevent parameter duplication, but canonicals cannot launder thin/spammy pages.
  - **Structured Data Eligibility:** Valid Schema.org markup does **not** guarantee rich results and is **not** a direct ranking factor. Markup must accurately reflect visible page content; misleading/hidden markup risks manual action or rich-result ineligibility. Deprecated/restricted Google rich-result types (e.g., `HowTo`, general `FAQPage` outside authoritative gov/health sites) must be flagged separately from Schema.org syntax validity (`https://schema.org/`).

---

## 3. JavaScript SEO & Crawl Budget

- **Sources:**
  - Google Search Central (JavaScript SEO & Crawl Budget): `https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics` and `https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget` (Verified: 2026-12-13)
- **Key Requirements ([OFFICIAL]):**
  - Googlebot uses evergreen Chromium in a 3-stage pipeline: **Crawling (raw HTML) → Rendering (JS execution queue) → Indexing (rendered DOM)**.
  - Critical directives (`noindex`, canonicals, HTTP status codes `200`/`404`/`500`) MUST be present in the raw HTTP/HTML response; relying on client-side JS to inject `noindex` or soft-404s causes crawl/render waste and indexing errors.
  - Internal links MUST use standard `<a href="...">` elements, not JS `onClick` handlers or `#hash` fragments.
  - Crawl budget (Crawl Capacity Limit + Crawl Demand) primarily constrains large sites (1M+ URLs or 10,000+ rapidly changing pages); faceted parameters and infinite scroll cause render/crawl waste.

---

## 4. Robots Exclusion Protocol (RFC 9309) & Sitemap Protocol

- **Sources:**
  - IETF RFC 9309: `https://www.rfc-editor.org/rfc/rfc9309`
  - Google Robots.txt Docs: `https://developers.google.com/search/docs/crawling-indexing/robots/intro`
  - Sitemaps Protocol: `https://www.sitemaps.org/protocol.html`
  - Verified: 2026-12-13
- **Key Requirements ([OFFICIAL]):**
  - **`robots.txt` (RFC 9309):** Governs *crawling*, NOT indexing or access security. Must be UTF-8 at `/robots.txt`. Crawlers enforce size limits (Google enforces 500 KiB) and redirect-hop limits. Blocking a URL in `robots.txt` prevents Google from seeing a `<meta name="robots" content="noindex">` tag on that page.
  - **XML Sitemaps:** Max **50,000 URLs** and **50 MB uncompressed** per sitemap file; sitemap index files can reference up to **50,000 child sitemaps** (max 2.5B URLs). `<lastmod>` must use valid ISO 8601 and reflect genuine content modifications; `<priority>` and `<changefreq>` are ignored by Google.

---

## 5. Core Web Vitals & PageSpeed Insights API v5

- **Sources:**
  - Web Vitals: `https://web.dev/articles/vitals`
  - PageSpeed Insights API v5: `https://developers.google.com/speed/docs/insights/v5/get-started`
  - Verified: 2026-12-13
- **Thresholds at 75th Percentile of Field Loads (CrUX, mobile & desktop separate) ([OFFICIAL]):**
  - **LCP (Largest Contentful Paint):** Good `≤ 2.5 s` | Needs Improvement `2.5–4.0 s` | Poor `> 4.0 s`
  - **INP (Interaction to Next Paint):** Good `≤ 200 ms` | Needs Improvement `200–500 ms` | Poor `> 500 ms`
  - **CLS (Cumulative Layout Shift):** Good `≤ 0.1` | Needs Improvement `0.1–0.25` | Poor `> 0.25`
- **PSI API v5 Quotas ([OFFICIAL] / [INDUSTRY]):**
  - Free API key recommended (anonymous shared quota exhausts rapidly).
  - Standard project quota: ~**25,000 requests/day**, with strict per-second/per-minute concurrency throttling (`HTTP 429`). Optivance must pace requests and implement exponential backoff with jitter.

---

## 6. Google Search Console API, URL Inspection API, Bing Webmaster & IndexNow

- **Sources:**
  - Google Search Console API: `https://developers.google.com/webmaster-tools`
  - Bing Webmaster Tools: `https://www.bing.com/webmasters/`
  - IndexNow: `https://www.indexnow.org/`
  - Verified: 2026-12-13
- **Search Analytics API (`searchAnalytics.query`) ([OFFICIAL]):**
  - **Quotas:** 1,200 QPM per site, 1,200 QPM per user, 40,000 QPM / 30,000,000 QPD per Cloud project.
  - **Row Limits:** Max **25,000 rows per request** (default 1,000; paginate via `startRow`); internal daily cap ~50,000 rows/day per search type (long-tail truncation occurs on multi-dimension queries).
  - **Retention & Freshness:** **16 months** historical retention; typical **2–3 day** freshness lag (must be surfaced via `data_freshness` metadata).
- **URL Inspection API ([OFFICIAL]):**
  - **Quotas:** **2,000 queries/day (QPD)** and **600 QPM per Search Console property** (shared across all tools/projects inspecting that site; resets midnight PT).
  - **Semantics:** Returns **indexed state**, NOT a live fetch, and does **not** trigger re-indexing. Freshness is indicated by `lastCrawlTime`.
- **Bing Webmaster Tools API & IndexNow ([OFFICIAL]):**
  - **IndexNow:** Open push protocol (Bing, Yandex, Seznam, etc.); supports up to **10,000 URLs per POST batch**; requires root host verification key file (8–128 chars `[a-zA-Z0-9-]`).
  - **Bing Webmaster API:** User-level API key covering verified sites; `SubmitUrlBatch` supports up to **500 URLs/batch**; rate-limited per account/endpoint.

---

## 7. AI Search (GEO / AEO), AI Crawlers & Measurement Limitations

- **Sources:**
  - Google Search Central (AI features & your website): `https://developers.google.com/search/docs/appearance/ai-features`
  - Verified: 2026-12-13
- **Officially Documented Requirements ([OFFICIAL]):**
  - **Google AI Overviews & AI Mode:** Powered by standard Google Search index + RAG/query fan-out. Standard SEO fundamentals and `Googlebot` access apply. **No special AI markup, Markdown mirrors, or `/llms.txt` files are required.**
  - **Google's Official Stance on `/llms.txt`:** Google Search **ignores `/llms.txt`**; publishing it neither helps nor harms Google Search or AI Overviews visibility.
  - **Crawler Distinction:**
    - *Search / User-Fetch Crawlers (control AI search citation eligibility):* `Googlebot`, `OAI-SearchBot`, `ChatGPT-User`, `Claude-SearchBot`, `Claude-User`, `PerplexityBot`, `Perplexity-User`.
    - *Model Training Crawlers (blocking does not remove standard search visibility):* `Google-Extended`, `GPTBot`, `ClaudeBot`.
- **Experimental vs. Unverified Claims:**
  - **[EXPERIMENTAL]:** `/llms.txt` for developer documentation consumed by AI coding assistants (Cursor, Claude Code, etc.); WebMCP / agentic checkout specs; structured Q&A/definition blocks for RAG extraction.
  - **[UNVERIFIED]:** Claims that `/llms.txt` boosts Google/ChatGPT citations, that JSON-LD directly increases LLM citation share, or that single-run prompt checks provide statistically reliable AI share-of-voice.
- **AI Search Measurement Limitations ([INDUSTRY]):**
  - Generative answers are non-deterministic (temperature, personalization, locale, live search drift).
  - Referral attribution is structurally undercounted (zero-click answers, stripped referrers, delayed branded search). Optivance must treat AI visibility metrics as directional/sampled indicators, never exact traffic counts.
