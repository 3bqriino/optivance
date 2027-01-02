# Everything Optivance does

[العربية](features.ar.md) · [Back to README](../README.md) · [All commands](commands.md)

## Agency workflow, changes & migrations (`v1.5.0-beta.1`)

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

## Structure & links (`v1.3.0-beta.1`)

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

## Stores & content (`v1.2.0-beta.1`)

One command runs all six checks: `optivance store audit https://your-site.com`. They are also part of `audit`, the GUI and client reports.

| Feature | What it checks |
|---|---|
| **E-commerce SEO** | Product and category pages, Product markup (price, currency, stock, rating), the same product on several URLs, out-of-stock and discontinued products, product canonicals, missing or copy-pasted product descriptions. Sites without products are left alone. |
| **Faceted navigation** | Multi-filter URLs left indexable, sort/filter pages that duplicate the category, filters in a different order, session IDs and tracking parameters in internal links, possible crawl traps. |
| **Pagination** | Pages 2+ that canonicalize to page 1, pages without an `<a href>` to the next page, pages no link reaches, `#page=2` fragments. |
| **Keyword cannibalization** | Groups pages that target the same topic, picks the page to keep and suggests redirect, merge or re-targeting. 🔑 **To confirm, sign in to your own Search Console account** and pass your export with `--gsc-csv`; without it a group stays a *candidate*. |
| **Content freshness** | Article age from the site's own dates (never guessed), past years in titles, sentences with old years or figures to re-check, and an update queue with a transparent priority score. |
| **Image SEO** | Alt text that is a file name or one generic word, image files over 300 KB (bounded HEAD sample), BMP/TIFF formats, a lazy-loaded first image, image-heavy pages with no lazy loading. |

## Arabic, competitors, AI answers, clients & GUI (`v1.1.0-beta.1`)

| Feature | Command | What it does |
|---|---|---|
| **Arabic query intelligence** | `keywords arabic` | Folds hamza / taa marbuta / alef maqsura variants, bridges Arabic and English spellings (سيو = SEO), detects Egyptian / Gulf / Levantine / MSA wording, classifies the searcher's need (information, product, service), and groups differently-worded queries that mean the same thing ("شركة تصميم موقع" = "حد يعمل موقع إلكتروني"). |
| **Deep competitor analysis** | `competitors deep` | Topics, page types (pricing, FAQ, services, comparisons…), content structure and the strongest internal-link pages competitors have and you don't, turned into content opportunities with evidence URLs. Ranking gaps appear **only** from a `--rankings` export whose every row names its source. |
| **AI answer-engine readiness** | `geo discoverability` | Can ChatGPT, Gemini / AI Overviews, Claude, Perplexity and Copilot reach and quote each page? Robots rules per engine, snippet blocks, content in raw HTML, question-led answers, sources, dates, authors, structured data, FAQ pages, `llms.txt`. |
| **AI Tracker** | `geo tracker`, `geo visibility` | Records documented tests (screenshot, share link or saved API response) of whether AI answers actually cite your site, and reports citation rates per platform and prompt against the previous period. Readiness and observed presence are always reported separately. |
| **Change monitoring** | `monitor watch` | Re-audits on a schedule and alerts when an important page disappears or becomes noindex, an SEO title / H1 / canonical changes, new broken links appear, or indexable pages drop. `--fail-on critical` for schedulers and CI. |
| **Multi-site client reports** | `clients run` | Audits 10-20+ client sites one after another, compares each with last month, and writes white-label HTML and PDF reports with your agency's name and logo, plus a portfolio overview. |
| **Local GUI** | `gui` | Paste a URL, start the audit, sort issues by priority, open one to see why it matters and how to fix it, and download HTML / PDF / JSON. |
