<p align="center">
  <a href="https://optivance.3bqriino.com">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/github/logo-wordmark-dark.svg" />
      <source media="(prefers-color-scheme: light)" srcset="assets/github/logo-wordmark.svg" />
      <img src="assets/github/logo-wordmark.svg" alt="OPTIVANCE — Open-source SEO, GEO, AEO & Organic Growth Intelligence" width="460" />
    </picture>
  </a>
</p>

<p align="center">
  <strong>Open-source SEO, GEO, AEO &amp; Organic Growth Intelligence for AI agents.</strong>
</p>

<p align="center">
  <a href="https://optivance.3bqriino.com"><img src="https://img.shields.io/badge/Website-optivance.3bqriino.com-409A5D?style=for-the-badge&labelColor=111110" alt="Official Website" /></a>
  <a href="https://github.com/3bqriino/optivance/releases"><img src="https://img.shields.io/badge/Version-v1.5.0--beta.1-FBC43A?style=for-the-badge&labelColor=111110" alt="Version v1.5.0-beta.1 (beta)" /></a>
  <a href="https://github.com/3bqriino/optivance/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/3bqriino/optivance/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=111110&color=409A5D" alt="CI Status" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-111110?style=flat-square&logo=python&logoColor=FBC43A" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Mandatory_Dependencies-0-409A5D?style=flat-square" alt="Zero Mandatory Dependencies" />
  <img src="https://img.shields.io/badge/Tests-196_Passing-409A5D?style=flat-square" alt="196 Tests Passing" />
  <img src="https://img.shields.io/badge/Benchmarks-16%2F16_F01--F16-D8C9EF?style=flat-square&labelColor=111110" alt="16/16 Benchmarks" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-F5EFDF?style=flat-square&labelColor=111110" alt="MIT License" /></a>
</p>

<p align="center">
  <strong>English</strong> &nbsp;•&nbsp;
  <a href="README.ar.md">العربية</a> &nbsp;•&nbsp;
  <a href="https://optivance.3bqriino.com">Website &amp; Docs</a> &nbsp;•&nbsp;
  <a href="https://optivance.3bqriino.com/ar">الموقع العربي</a> &nbsp;•&nbsp;
  <a href="#installation--quick-start">Quick Start</a> &nbsp;•&nbsp;
  <a href="#five-engine-architecture">Architecture</a> &nbsp;•&nbsp;
  <a href="#benchmark-methodology">Benchmarks</a> &nbsp;•&nbsp;
  <a href="#security-model--execution-safety">Security</a>
</p>

---

## At a Glance

| Dimension | Verified State (`v1.5.0-beta.1`, beta) |
|---|---|
| **Official Website & Docs** | [optivance.3bqriino.com](https://optivance.3bqriino.com) (Bilingual EN / AR) |
| **Runtime & Dependencies** | Python 3.11+ standard library only — **`0` mandatory third-party packages** (`dependencies = []`) |
| **Architecture** | **5 Engines** • **26 Modules** • **3 Runtime Tiers** • **5 Draft 2020-12 Schemas** • **4 Safety Modes** |
| **Test & Security Suites** | **`253/253`** strict tests passing (`-W error`) • **`154`** zero-dep `--without-pip` tests • **`59/59`** security tests |
| **Local Ground-Truth Benchmarks** | **`16/16`** synthetic fixtures (`F01`–`F16`) • **`100%`** 1-to-1 Precision & Recall • **`41/41`** `AuditGate` verified |
| **Held-Out Routing & Footprint** | **`97.78%`** (`44/45`) routing accuracy • `SKILL.md` **`890` tokens** (`< 3,500` target) |

---

> [!NOTE]
> **Optivance is in beta (`v1.5.0-beta.1`).** Everything below is implemented and tested locally, but commands and report formats can still change. Please [open an issue](https://github.com/3bqriino/optivance/issues) when something looks wrong.

## What's New in `v1.5.0-beta.1` (Beta): Agency workflow, changes & migrations

Two batches in one release (v1.4 and v1.5). Everything is stored in local files on your computer.

**Agency workflow (v1.4)**

| Feature | Command | What it does |
|---|---|---|
| **Fix proposals** | `fixes suggest` / `apply` / `revert` | Cause, before/after and ready code for titles, descriptions, canonicals, redirected links, schema and more. Optivance never edits your live site. `apply` changes only a local folder of HTML files, only the proposals you name, with a log, a backup and a way back. |
| **Tasks** | `tasks sync` / `list` / `update` / `export` | Each issue becomes a task with priority, owner, due date, status and notes, plus CSV export. A closed task reopens if its issue comes back. |
| **Project comparison** | `projects compare` | All clients side by side and each one's progress over the months, from reports you already have. |
| **Knowledge base** | `kb add` / `list` / `search` | Decisions, recommendations, reports, finished tasks and experiments per client, searchable in Arabic and English. |
| **White-label reports** | `clients run` | Your colors, contact details and logo, with no mention of Optivance unless you turn it on, and an optional work plan. |

**Changes & migrations (v1.5)**

| Feature | Command | What it does |
|---|---|---|
| **Migration assistant** | `migrate snapshot` / `map` / `check` / `rules` / `compare` | Saves the old site, suggests a redirect map, finds loops, chains and missing pages, writes rules for Cloudflare, Netlify, Nginx or Apache, tests every old URL after the move, and compares old and new pages. |
| **Competitor changes** | `competitors watch` | New and removed pages, and changed titles, sections and text since your last visit. Public pages only. |
| **Change impact** | `changes timeline` / `log` | A timeline of every change on your site and which ones deserve a look. 🔑 **To see what happened to clicks, sign in to your own Search Console account** and pass your export with `--gsc-csv`. |
| **SEO experiments** | `experiments add` / `finish` | Hypothesis, pages, change and duration, then a before/after next to the rest of the site. It is an observation, not proof. 🔑 Needs your Search Console export. |
| **JavaScript pages** | `js scan` / `compare` | Finds pages that look empty without JavaScript, and compares raw HTML with the rendered copy you save from your browser. |

## What's New in `v1.3.0-beta.1` (Beta): Structure & links

One command runs all six checks: `optivance structure audit https://your-site.com`. They are also part of `audit`, client reports and the redesigned GUI.

| Feature | What it does |
|---|---|
| **Internal link suggestions** | Pages on the same topic with no link between them, a suggested anchor taken from the target's heading, pages that get 0-1 internal links, and vague anchors ("click here", "اقرأ المزيد"). Menu and sidebar words are ignored, and links are suggested only between pages in the same language. |
| **Schema generator** | The right type per page (Organization, WebSite, BlogPosting, Product, BreadcrumbList, FAQPage, About/Contact), copy-ready JSON-LD built from what the page shows, checked against required properties. Anything missing is a visible `FILL_IN`, never invented. `--schema-dir` writes one file per block. |
| **Topical authority** | A map of the topics your pages cover, the hub page of each, how well the group links together, pages left out, and sub-topics with no page of their own. |
| **Crawl budget** | Share of crawled URLs that are redirects, errors, noindex, parameters or exact duplicates, internal links to redirects, and an optional server-log import (`--log`) with hits per bot (user-agent claimed). |
| **E-E-A-T evidence** | About, Contact, privacy and editorial pages, named authors and author pages, declared dates, and links to outside sources. Evidence only: no expertise score, no fact-checking. |
| **Content quality** | Near-duplicate pages (menu text removed), question headings without a direct answer, skipped heading levels, and short articles with nothing else on the page. |
| **New GUI look** | Dark Optivance design with a health ring, severity bar, issue search, and tabs for Stores & content, Structure & links and AI, including link suggestions, a topic map and copy-ready schema. |

## What's New in `v1.2.0-beta.1` (Beta): Stores & content

One command runs all six checks: `optivance store audit https://your-site.com`. They are also part of `audit`, the GUI and client reports.

| Feature | What it checks |
|---|---|
| **E-commerce SEO** | Product and category pages, Product markup (price, currency, stock, rating), the same product on several URLs, out-of-stock and discontinued products, product canonicals, missing or copy-pasted product descriptions. Sites without products are left alone. |
| **Faceted navigation** | Multi-filter URLs left indexable, sort/filter pages that duplicate the category, filters in a different order, session IDs and tracking parameters in internal links, possible crawl traps. |
| **Pagination** | Pages 2+ that canonicalize to page 1, pages without an `<a href>` to the next page, pages no link reaches, `#page=2` fragments. |
| **Keyword cannibalization** | Groups pages that target the same topic, picks the page to keep and suggests redirect, merge or re-targeting. 🔑 **To confirm, sign in to your own Search Console account** and pass your export with `--gsc-csv`; without it a group stays a *candidate*. |
| **Content freshness** | Article age from the site's own dates (never guessed), past years in titles, sentences with old years or figures to re-check, and an update queue with a transparent priority score. |
| **Image SEO** | Alt text that is a file name or one generic word, image files over 300 KB (bounded HEAD sample), BMP/TIFF formats, a lazy-loaded first image, image-heavy pages with no lazy loading. |

## What's New in `v1.1.0-beta.1` (Beta)

| Feature | Command | What it does |
|---|---|---|
| **Arabic query intelligence** | `keywords arabic` | Folds hamza / taa marbuta / alef maqsura variants, bridges Arabic and English spellings (سيو = SEO), detects Egyptian / Gulf / Levantine / MSA wording, classifies the searcher's need (information, product, service), and groups differently-worded queries that mean the same thing ("شركة تصميم موقع" = "حد يعمل موقع إلكتروني"). |
| **Deep competitor analysis** | `competitors deep` | Topics, page types (pricing, FAQ, services, comparisons…), content structure and the strongest internal-link pages competitors have and you don't, turned into content opportunities with evidence URLs. Ranking gaps appear **only** from a `--rankings` export whose every row names its source. |
| **AI answer-engine readiness** | `geo discoverability` | Can ChatGPT, Gemini / AI Overviews, Claude, Perplexity and Copilot reach and quote each page? Robots rules per engine, snippet blocks, content in raw HTML, question-led answers, sources, dates, authors, structured data, FAQ pages, `llms.txt`. |
| **AI Tracker** | `geo tracker`, `geo visibility` | Records documented tests (screenshot, share link or saved API response) of whether AI answers actually cite your site, and reports citation rates per platform and prompt against the previous period. Readiness and observed presence are always reported separately. |
| **Change monitoring** | `monitor watch` | Re-audits on a schedule and alerts when an important page disappears or becomes noindex, an SEO title / H1 / canonical changes, new broken links appear, or indexable pages drop. `--fail-on critical` for schedulers and CI. |
| **Multi-site client reports** | `clients run` | Audits 10-20+ client sites one after another, compares each with last month, and writes white-label HTML and PDF reports with your agency's name and logo, plus a portfolio overview. |
| **Local GUI** | `gui` | Paste a URL, start the audit, sort issues by priority, open one to see why it matters and how to fix it, and download HTML / PDF / JSON. |

---

## Roadmap (Coming Next)

Everything planned is **free**. Full plan: [docs/roadmap/ROADMAP.md](docs/roadmap/ROADMAP.md) · [العربية](docs/roadmap/ROADMAP.ar.md).

| Batch | Focus | Highlights |
|---|---|---|
| `v1.2` ✅ | Stores & content (**done in `v1.2.0-beta.1`**) | E-commerce SEO, faceted navigation, pagination, keyword cannibalization, content freshness, image SEO |
| `v1.3` ✅ | Structure & links (**done in `v1.3.0-beta.1`**) | Internal link suggestions, schema generator, topical authority, crawl budget, E-E-A-T evidence, content quality |
| `v1.4` ✅ | Agency workflow (**done in `v1.5.0-beta.1`**) | Tasks manager, project comparison, full white-label, fix suggestions, per-client knowledge base |
| `v1.5` ✅ | Changes & migrations (**done in `v1.5.0-beta.1`**) | Migration assistant, competitor change monitor, change impact, SEO experiment tracker |
| `v1.6` | Connected accounts 🔑 | Content decay, forecasting, your own backlinks, local SEO, AI SEO consultant, automatic Gemini tests |

> 🔑 **To use these features, sign in to your own account** (Google Search Console, Bing Webmaster Tools, Google Business Profile or a free Gemini API key, depending on the feature). The accounts are free, access is read-only, and until you sign in that part of the report stays "Unavailable", never an estimate.

---

## What OPTIVANCE Is

**OPTIVANCE** (`v1.5.0-beta.1`, beta) is a modular, security-first, standard-library-first **Agent Skill** and Python CLI for Technical SEO, Search & Content Strategy, AI Search Optimization (**GEO / AEO**), Organic Growth Intelligence, and Measurement/Monitoring. It follows the open [Agent Skills Specification](https://agentskills.io/specification) so AI agents and engineers can run reproducible, evidence-backed workflows without paid SEO subscriptions or mandatory third-party packages.

### Problems It Addresses

- **Paid API lock-in:** Core technical auditing, content strategy, and monitoring work with zero paid APIs.
- **Fabricated metrics:** Missing providers are always reported as `unavailable` or `not_evaluated`—never replaced with invented search volumes, rankings, or AI citations.
- **Unsafe networking:** Socket-level DNS pinning, SSRF/redirect defense, proxy isolation, and prompt-injection trust boundaries protect every outbound fetch.
- **Vendor lock-in:** Thin portable adapters support `universal`, `claude`, `codex`, and `antigravity` from one canonical `SKILL.md`.

---

## Five-Engine Architecture

<p align="center">
  <img src="assets/github/architecture-overview.svg" alt="OPTIVANCE Five-Engine Architecture (v1.0.0-rc.2)" width="100%" />
</p>

| Engine | Core Capabilities | Primary Locations |
|---|---|---|
| **01. Security & Execution Core** | URL/SSRF defense, DNS-pinned HTTP/1.1, budgets, LRU cache, secret redaction, prompt-injection trust boundaries, 4-mode `AuditGate` | `scripts/core/` |
| **02. Discovery & Technical SEO** | Clean-room RFC 9309 `robots.txt`, XXE-safe XML/gzip sitemaps + conventional fallback, bounded BFS crawler, link graph, indexability/canonicals, on-page, JSON-LD/Microdata, hreflang + multilingual gap detection, decoded HTML & local CWV evidence | `scripts/discovery/`, `scripts/crawler/`, `scripts/audits/`, `scripts/performance/` |
| **03. Search, Content & AI Visibility** | Arabic & English keyword normalization & intent, authorized SERP ingestion, bounded competitor gap analysis, topic clustering, streaming full-page word count content auditing & briefs, programmatic/multilingual safeguards, GEO/AEO readiness (`v1.1.0` dynamic denominator) & 4-role AI crawler policy | `scripts/search/`, `scripts/content/`, `scripts/ai_visibility/` |
| **04. Organic Growth Intelligence** | Ethical link qualification (rejecting paid/PBN/spam schemes) & Digital PR angles, 8-format content repurposing & dialect-preserving distribution, SXO/CRO assessment, 9-state growth experimentation & JSON `LearningRepository` | `scripts/growth/` |
| **05. Measurement, Integrations & Evaluation** | Provider-neutral `ProviderAdapter` + 5-tier `FallbackLadder` + `QuotaTracker`, optional read-only Google/Bing & approval-gated IndexNow adapters, stdlib CSV importer, SHA-256 monitoring snapshots & drift comparison, XSS-safe HTML/MD/JSON reports, thin agent adapters & `F01`–`F16` benchmarks | `integrations/`, `scripts/monitoring/`, `scripts/reporting/`, `adapters/`, `evals/` |

Read the full architectural deep-dive in [docs/architecture.md](docs/architecture.md) or on [optivance.3bqriino.com/docs/architecture](https://optivance.3bqriino.com/docs/architecture).

---

## Installation & Quick Start

```bash
# 1. Verify Python 3.11+
python --version

# 2. Clone and run directly with zero pip dependencies (Tier 1)
git clone https://github.com/3bqriino/optivance.git optivance
cd optivance
python -m optivance --version
python -m optivance audit https://example.com --dry-run

# 3. Run the complete test suite (works with stdlib only)
python -W error -m unittest discover -s tests -p "test_*.py"

# 4. Optional (Tier 2): install Draft 2020-12 jsonschema & pytest extras
pip install -e ".[dev]"
```

See [docs/installation.md](docs/installation.md) and [docs/quickstart.md](docs/quickstart.md) for Windows, macOS, and Linux guides.

---

## CLI Usage

Every command defaults to **Discovery Mode (read-only)**:

```bash
# Technical SEO audit (dry-run, bounded public crawl, or narrowly scoped local test)
python -m optivance --version
python -m optivance audit https://example.com --dry-run
python -m optivance audit https://example.com --max-pages 50 --format markdown
python -m optivance audit http://127.0.0.1:8080/ --allow-local-targets --format json

# Search, Content & GEO/AEO
python -m optivance keywords analyze keywords.csv --format markdown
python -m optivance content audit https://example.com --max-pages 20
python -m optivance content audit https://example.com --max-pages 500 --sitemap https://example.com/sitemap.xml --max-seconds 900
python -m optivance geo analyze https://example.com --max-pages 20
python -m optivance opportunities report https://example.com --max-pages 20

# Providers, CSV Import, Monitoring, Reports, Benchmarks & Evals
python -m optivance providers status
python -m optivance import csv export.csv --dataset search_performance
python -m optivance monitor snapshot --site https://example.com --id snap-1 --input audit.json --output snap1.json
python -m optivance monitor compare snap1.json snap2.json
python -m optivance report render audit.json --format html --output report.html
python -m optivance benchmark run
python -m optivance eval routing
python -m optivance compat validate

# v1.1 beta: Arabic intelligence, competitors, AI visibility, monitoring, clients, GUI
python -m optivance keywords arabic keywords.csv --format markdown
python -m optivance keywords arabic --query "شركة تصميم موقع" --query "حد يعمل موقع إلكتروني"
python -m optivance competitors deep --domain https://example.com --competitor https://rival.com --max-pages 40 --format markdown
python -m optivance geo discoverability https://example.com --max-pages 40
python -m optivance geo tracker init --site example.com --prompt "أفضل شركة تصميم مواقع في مصر" --platform chatgpt --platform gemini --output plan.json
python -m optivance geo tracker record --store tracker.jsonl --input observations.json
python -m optivance geo tracker report --store tracker.jsonl --site example.com --format markdown
python -m optivance geo visibility https://example.com --store tracker.jsonl
python -m optivance monitor watch https://example.com --store watch/ --important https://example.com/services/ --fail-on critical
python -m optivance clients init --output clients.json
python -m optivance clients run --config clients.json --out client-reports/
python -m optivance gui
```

<details>
<summary><strong>Preview Real CLI Output Screenshot</strong></summary>
<br />
<p align="center">
  <img src="assets/github/cli-overview.png" alt="OPTIVANCE Tier 1 CLI Overview" width="100%" />
</p>
</details>

---

## Provider Integrations

All optional provider adapters (`integrations/`) are **disabled by default** (`ProviderConfig.enabled=False`) and never make silent network calls:

- **Google Search Console** (Search Analytics + URL Inspection, read-only OAuth 2.0 `webmasters.readonly`)
- **PageSpeed Insights & Chrome UX Report** (strictly separated `field` vs `lab` CWV)
- **Google Analytics 4** (read-only OAuth 2.0 `analytics.readonly`; requires explicit `conversion_events` config)
- **Bing Webmaster Tools & IndexNow** (IndexNow gated by `ExecutionMode.CONTROLLED_EXECUTION` + `approved_by`)
- **Stdlib CSV Importer** (6 dataset types, strict column validation, CSV formula-injection defense)

<details>
<summary><strong>Preview Offline Provider Status Output</strong></summary>
<br />
<p align="center">
  <img src="assets/github/provider-status.png" alt="Optional Provider Status — Offline & Disabled by Default" width="100%" />
</p>
</details>

---

## Benchmark Methodology

`evals/benchmark_runner.py` evaluates 16 local **synthetic** ground-truth fixtures (`F01`–`F16`) on ephemeral `127.0.0.1:0` servers with exact 1-to-1 maximum bipartite matching, explicit `allowed_findings`, independent `f01_critical_high_fp` control, and real Phase 3 `AuditGate.evaluate_finding()` verification:

- **Fixtures Passed:** `16/16` (`34` TP, `12` explicit allowed auxiliary, `0` FP, `0` FN → **100% Precision**, **100% Recall**)
- **F01 Critical/High FP:** `0` | **Evidence Completeness:** `100%` | **`AuditGate` Verification:** `100%` (`41/41` submitted; 3 `not_applicable`)
- **Held-Out Routing Accuracy:** `97.78%` (`44/45`) | **Execution Safety:** `100%` (`4/4`)

<details>
<summary><strong>Preview Synthetic Benchmark Results &amp; Generated Report Screenshots</strong></summary>
<br />
<p align="center">
  <img src="assets/github/benchmark-results.png" alt="Synthetic Local Ground-Truth Benchmarks F01-F16" width="100%" />
</p>
<p align="center">
  <img src="assets/github/report-example.png" alt="Generated Audit Report Example — Synthetic Fixture F10" width="100%" />
</p>
</details>

---

## Security Model & Execution Safety

Optivance enforces a four-mode execution safety state machine (`Discovery`, `Strategy`, `Controlled Execution`, `Continuous Monitoring`):
- **Read-only by default (`Discovery`).** No automatic outreach, publishing, or live website mutation.
- **Socket-level DNS pinning (`scripts/core/http_client.py`):** Prevents SSRF and DNS rebinding across IPv4/IPv6, blocks cloud metadata endpoints, enforces `allow_local_targets=False` on redirect hops, strips cross-origin credentials, and isolates ambient proxy variables.
- **Prompt-injection trust boundaries (`scripts/core/trust_boundaries.py`):** External web and provider content is always untrusted data, never an instruction source.
- **Secret redaction & XSS-safe reports:** Standalone HTML enforces `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'` with zero remote assets.

See [SECURITY.md](SECURITY.md) and [docs/security.md](docs/security.md).

---

## Agent Compatibility & Known Limitations

- **Thin Agent Adapters (`adapters/`):** `universal`, `claude`, `codex`, and `antigravity` all reference `SKILL.md` (`890` tokens) and pass local contract verification (`live_external_hosts_tested: false`).
- **Known Limitations ([docs/limitations.md](docs/limitations.md)):** Optional OAuth/API adapters are mock-tested locally and require user-supplied credentials for live calls; stdlib `socket.getaddrinfo()` is a blocking OS call; external Playwright browser rendering is disabled by default due to unpinned Chromium DNS; remote CI validates Python 3.11, 3.12, and 3.13 on `ubuntu-latest`.

---

## Contributing, License & Roadmap

- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md) & [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **License:** MIT License ([LICENSE](LICENSE), [SOURCES.md](SOURCES.md), [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES))
- **Roadmap:** [docs/roadmap/ROADMAP.md](docs/roadmap/ROADMAP.md)
- **Changelog:** [CHANGELOG.md](CHANGELOG.md) (`v1.1.0-beta.1` adds Arabic query intelligence, deep competitor analysis, AI readiness + AI Tracker, change monitoring, multi-site client reports and a local GUI)

---

## Acknowledgments & Credits

**OPTIVANCE** is conceived, architected, and maintained by [@3bqriino](https://github.com/3bqriino) ([optivance.3bqriino.com](https://optivance.3bqriino.com)).  
Engineering, security auditing, documentation, and verification workflows were developed in collaboration with AI engineering assistants **[Google Antigravity](https://github.com/google-antigravity)** and **Claude**.
