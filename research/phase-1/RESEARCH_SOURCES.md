# Optivance — Research Sources & Provenance Log

**Research Date:** 2026-12-13  
**Timestamp (UTC):** `2026-12-13T19:20:24Z`  
**Research Environment:** Windows, Git 2.56.1, Python 3.13.7

---

## 1. Inspected Reference Repositories (Exact Commit Provenance)

| Project | Repository URL | Branch | Exact Commit SHA | Commit Timestamp | Root License |
|---|---|---|---|---|---|
| Corey Haines — Marketing Skills | `https://github.com/coreyhaines31/marketingskills` | `main` | `64d38bd2457a813a7c8db1f2f7d0a0cd87bdecb1` | `2026-12-11 10:26:58 -0800` | MIT |
| AgriciDaniel — Claude SEO | `https://github.com/AgriciDaniel/claude-seo` | `main` | `ab9fe9f15fc835683e1b22cb78ffa6547cfe6bf6` | `2026-12-13 14:50:56 +0000` | MIT (embeds CC BY 4.0 & CC BY-SA 4.0) |
| B12Labs — Skills (`skills/agentic-seo`) | `https://github.com/B12Labs/skills` | `main` | `dba5858480240029bd2e82636f0b1d025f47f855` | `2026-04-14 21:50:52 -0500` | MIT root (mixed vendored collections); `agentic-seo` MIT (`.upstream-sha: 337069435d16c68071523f488841b882e35d9767`) |
| Semrush — Skills | `https://github.com/semrush/skills` | `main` | `019ab369403c0e816707edae6194fa3bb47dfcd0` | `2026-10-20 15:58:43 +0200` | Apache-2.0 + `NOTICE` |

---

## 2. Official Technical Documentation & Standards

| Source | Official URL | Verification Date | Classification | Applicable Optivance Module(s) |
|---|---|---|---|---|
| Agent Skills Specification | `https://agentskills.io/specification` | 2026-12-13 | Official Standard | Core Skill (`SKILL.md`), Adapters |
| Google Search Central Documentation | `https://developers.google.com/search/docs` | 2026-12-13 | Official Requirement | Technical SEO, Indexing, Content |
| Google Search Essentials | `https://developers.google.com/search/docs/essentials` | 2026-12-13 | Official Requirement | Technical SEO, Content Intelligence |
| Google Spam Policies | `https://developers.google.com/search/docs/essentials/spam-policies` | 2026-12-13 | Official Requirement | Programmatic SEO, Link Building, Schema |
| Google AI Features & Your Website | `https://developers.google.com/search/docs/appearance/ai-features` | 2026-12-13 | Official Requirement | AI Search (GEO/AEO), `/llms.txt` policy |
| Google JavaScript SEO Basics | `https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics` | 2026-12-13 | Official Requirement | JavaScript Rendering Analysis |
| Google Crawl Budget Management | `https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget` | 2026-12-13 | Official Requirement | Discovery & Crawling |
| Google Search Console API & URL Inspection API | `https://developers.google.com/webmaster-tools` | 2026-12-13 | Official API Spec | Analytics & Indexing Integrations |
| Google PageSpeed Insights API v5 | `https://developers.google.com/speed/docs/insights/v5/get-started` | 2026-12-13 | Official API Spec | Core Web Vitals & Performance |
| Web Vitals (LCP, INP, CLS) | `https://web.dev/articles/vitals` | 2026-12-13 | Official Standard | Core Web Vitals & Performance |
| Bing Webmaster Tools | `https://www.bing.com/webmasters/` | 2026-12-13 | Official API Spec | Bing Integration & Indexing |
| IndexNow Protocol | `https://www.indexnow.org/` | 2026-12-13 | Official Protocol | Indexing & Push Notifications |
| Schema.org Vocabulary | `https://schema.org/` | 2026-12-13 | Official Standard | Structured Data |
| Robots Exclusion Protocol (RFC 9309) | `https://www.rfc-editor.org/rfc/rfc9309` | 2026-12-13 | Official IETF Standard | Discovery & Crawlability |
| Sitemaps XML Protocol 0.9 | `https://www.sitemaps.org/protocol.html` | 2026-12-13 | Official Standard | URL Discovery & Sitemaps |
| JSON Schema Draft 2020-12 | `https://json-schema.org/` | 2026-12-13 | Official Standard | Universal Data Contracts (`schemas/`) |
