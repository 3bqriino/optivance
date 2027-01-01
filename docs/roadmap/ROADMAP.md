# Optivance roadmap after v1.1 beta

Last updated: 2 January 2027. Batches v1.2 to v1.5 are done; v1.6 is still a plan.
Arabic version: [ROADMAP.ar.md](ROADMAP.ar.md).

## Rules

- Every feature here is **completely free**. Nothing requires a subscription or paid data.
- No invented numbers. When data is missing, the report says "Unavailable" and why.
- Read-only by default. Any change to a real site needs explicit approval, a log entry and a way back.
- Each feature ships with tests and docs, and reuses existing modules instead of duplicating them.

## Features that need your own account

Some features work from your site's real data, which only lives in your own Google or Bing accounts. Those accounts are **free**, but you must sign in yourself. Optivance never asks for your password and only requests read-only access.

The exact message shown when an account is not connected:

> **To use this feature, sign in to your {service} account.**
> This feature needs your site's real data from {service}, and the account is free. Optivance only asks for read-only access and never changes anything in your account.
> Until you sign in, this part of the report stays "Unavailable". We never fill it with an estimate.

These features are marked 🔑 below.

---

## Batch 1: v1.2 "Stores & content" ✅ Done in `v1.2.0-beta.1`

Run it with `optivance store audit https://your-site.com` (also part of `audit`, the GUI and client reports).

| # | Feature | What it does | Builds on |
|---|---|---|---|
| 34 | **E-commerce SEO** | Product and category pages, Product schema (price, availability, rating), duplicate products, out-of-stock products, product canonicals, better product descriptions | crawler, `structured_data.py`, `competitor_deep.classify_page_type` |
| 15 | Faceted navigation | Multi-filter URLs, duplicate pages, crawl traps | `link_graph.py`, `indexability.py` |
| 16 | Pagination | Links between pages, canonicals, unreachable pages | `link_graph.py` |
| 9 | Keyword cannibalization | Strengthen the existing `cannibalization_candidate`; suggest merge, redirect or re-targeting. 🔑 **Final confirmation needs Search Console** | `content_audit.py`, `arabic_seo.py` |
| 10 | Content freshness | Old articles from publish/update dates, sentences with years or figures to review, update priority | `html_extract.time_datetimes`, `content_audit.py` |
| 17 | Image SEO | Alt text, large files, formats, dimensions, lazy loading | `on_page.py` |

## Batch 2: v1.3 "Structure & links" ✅ Done in `v1.3.0-beta.1`

Run it with `optivance structure audit https://your-site.com` (also part of `audit`, the GUI and client reports).

| # | Feature | What it does | Builds on |
|---|---|---|---|
| 32 | **Internal link suggestions** | Related pages with no link between them, suggested anchor text, pages that need more links | `link_graph.py`, `topic_clustering.py`, `arabic_seo.py` |
| 31 | **Schema generator** | Suggests the right type per page, generates copy-ready JSON-LD, validates it | `structured_data.py` |
| 8 | Topical authority | Main and sub-topics, gaps, a map of supporting pages | `topic_clustering.py`, `site_architecture.py` |
| 12 | Crawl budget | Pages not worth crawling, duplicates, wasteful links; optional server-log import | `crawl_site.py`, `sitemap_parser.py`, `robots_parser.py` |
| 41 | E-E-A-T evidence | Author pages, About/Contact, sources, publish/update dates, editorial responsibility | `ai_discoverability.py`, `entity_consistency.py` |
| 7 | Content quality | Duplicates, answer completeness, structure and clarity (no claims about factual accuracy) | `content_audit.py`, `answer_readiness.py` |

## Batch 3: v1.4 "Agency workflow" ✅ Done in `v1.5.0-beta.1`

| # | Feature | What it does | Builds on |
|---|---|---|---|
| 21 | Tasks manager | Each issue becomes a task with priority, owner, due date, status, notes; stored locally, CSV export | `prioritize.py`, `portfolio.py` |
| 25 | Project comparison | All clients side by side and each client's progress over months | `portfolio.py`, `site_watch.py` |
| 23 | White-label, finished | Company colors, contact details, option to hide Optivance branding | `client_report.py` |
| 29 | **Fix suggestions** | Cause, proposed before/after change, ready code; never applied to a site without approval, always logged and reversible | `verify_findings.py`, `audit_gate.py` |
| 42 | Project knowledge base | Past reports, recommendations, decisions and completed tasks per client, stored locally | `LearningRepository` |

## Batch 4: v1.5 "Changes & migrations" ✅ Done in `v1.5.0-beta.1`

JavaScript pages (11) shipped without running a browser on remote sites: you save the rendered page from your own browser and Optivance compares it with the raw HTML. In-tool rendering stays off for security.

| # | Feature | What it does | Builds on |
|---|---|---|---|
| 37 | **Migration assistant** | Pre-move snapshot, old URL list, redirect-map check, old vs new comparison, post-move report | `site_watch.py`, `redirect_trace.py` |
| 39 | Competitor change monitor | Your watch feature pointed at competitors' key pages: titles, content, structure | `site_watch.py`, `competitor_deep.py` |
| 35 | Change impact | A timeline of every change on your site and which ones deserve a look. 🔑 **Linking it to performance needs Search Console** | `site_watch.py` |
| 38 | SEO experiment tracker | Hypothesis, pages, change, duration, before/after, with a clear note that this is not proof of cause | `growth/experiments.py` |
| 11 | JavaScript pages | Raw HTML vs rendered page. **Condition:** only enabled once network isolation is safe; it is off today for security reasons | `rendering/render_page.py` |

## Batch 5: v1.6 "Connected accounts" 🔑

Every item here needs the user's own account and shows the message above when it is missing.

| # | Feature | Needs | What it does |
|---|---|---|---|
| 33 | Content decay | 🔑 Google Search Console | Pages losing performance, when the drop started, update suggestions |
| 36 | Forecasting | 🔑 Google Search Console | Expected trend as a **range**, never a single number; says "not enough data" when it isn't |
| 9 | Cannibalization confirmation | 🔑 Google Search Console | Confirms two pages really appear for the same searches |
| 40 | Your own backlinks | 🔑 Bing Webmaster Tools (API), or a Links-report export you download from Search Console | Links pointing to your own site, anchors, new and lost links (Search Console has no links API, so that path uses its export file) |
| 30 | Local SEO | 🔑 Google Business Profile for your verified business (the rest needs no account) | Without account: name/address/phone consistency, LocalBusiness schema, area pages. With it: your business data |
| 26 | AI SEO consultant | No account, or 🔑 a free Gemini API key, or a local model | Without account: rule-based plan and explanations. With Gemini or a local model: ask about your site in plain language; answers come only from your audit data |
| 28 | Automatic Gemini tests | 🔑 Free Gemini API key | Runs AI Tracker prompts on Gemini automatically |

Search Console, Bing and GA4 adapters already exist in `integrations/` for performance data; the Bing links endpoint and the Search Console links-export importer are new.

---

## Already done (not repeated)

Internal link suggestions, schema generator, topical authority, crawl budget, E-E-A-T evidence, content quality (v1.3), E-commerce SEO, faceted navigation, pagination, keyword cannibalization (🔑 confirmed with your Search Console export), content freshness, image SEO (v1.2), Arabic SEO, competitor analysis, AI visibility and AI Tracker, multi-site client reports, change monitoring, GUI, redirect chains, orphan pages, hreflang, month-over-month comparison, content briefs.
