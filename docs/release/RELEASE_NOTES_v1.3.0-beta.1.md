# Optivance v1.3.0-beta.1 — Structure & links (beta)

The second batch of the free roadmap, plus a redesigned local interface. Python standard library only, read-only, no paid data.

```bash
python -m optivance structure audit https://your-site.com --format markdown
python -m optivance gui
```

## What's new

| Feature | What it does |
|---|---|
| **Internal link suggestions** | Related pages with no link between them, a suggested anchor, pages that need more links, vague anchors. Same-language only; menu and sidebar words ignored. |
| **Schema generator** | The right type per page and copy-ready JSON-LD built from the page itself. Missing values are visible `FILL_IN` placeholders, never invented. |
| **Topical authority** | Topics your pages cover, the hub page of each, pages left out, and sub-topics with no page of their own. |
| **Crawl budget** | Redirects, errors, noindex, parameter and duplicate URLs; links to redirects; optional server-log import. |
| **E-E-A-T evidence** | About/Contact/privacy/editorial pages, authors and author pages, dates, outside sources. Evidence only. |
| **Content quality** | Near-duplicate pages, unanswered question headings, skipped heading levels, thin articles. |
| **New GUI** | Dark Optivance design, health ring, issue search, and tabs for Stores & content, Structure & links and AI. |

## Honesty notes

- Topical "authority" is structural (coverage and links between your own pages); it does not predict rankings.
- E-E-A-T is reported as observable evidence; Optivance does not score expertise or check facts.
- Server-log bots are identified by user-agent only and labelled "claimed".
- Schema values come only from the page; you complete every `FILL_IN` field.

## Verification

- `223/223` tests passing with `-W error` (10 new).
- Benchmarks `16/16`, precision and recall `100%`.
- Checked on a real 120-page blog; false positives found there (menu links, listing pages, template words, cross-language links) were fixed before release.
