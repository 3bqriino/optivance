# Optivance v1.2.0-beta.1 — Stores & content (beta)

The first batch of the free roadmap. Everything runs on the Python standard library, read-only, with no paid data.

```bash
python -m optivance store audit https://your-site.com --format markdown
```

The same checks also run inside `audit`, the local GUI (`python -m optivance gui`) and client reports.

## What's new

| Feature | What it checks |
|---|---|
| **E-commerce SEO** | Product and category pages, Product markup (price, currency, stock, rating), the same product on several URLs, out-of-stock products, product canonicals, missing or copy-pasted descriptions. Sites without products get no store findings. |
| **Faceted navigation** | Indexable multi-filter URLs, sort/filter pages duplicating the category, reordered filters, session IDs and tracking parameters in internal links, crawl traps. |
| **Pagination** | Pages 2+ canonicalizing to page 1, missing links to the next page, unreachable pages, `#page=2` fragments. |
| **Keyword cannibalization** | Same-topic pages grouped, a page to keep, and redirect / merge / retarget suggestions. |
| **Content freshness** | Age from the site's own dates only, past years in titles, sentences with old years or figures to re-check, update queue. |
| **Image SEO** | File-name or generic alt text, files over 300 KB (bounded sample), BMP/TIFF, lazy-loaded first image. |

## 🔑 Needs your own account

**To confirm keyword cannibalization, sign in to your Google Search Console account.** Confirmation needs your site's real query data, and the account is free. Optivance only reads it and never changes anything in your account. Export page + query rows and pass them with `--gsc-csv`. Until then a group stays a *candidate*; it is never shown as confirmed.

## Honesty notes

- Structured data and links are read from raw HTML; anything added by JavaScript is not seen, and findings say so.
- Image sizes come from a small HEAD sample (default 15 images); 300 KB is a configurable default, not a Google limit.
- Dates are never guessed. Pages without declared dates are listed as undated.

## Verification

- `213/213` tests passing with `-W error` (17 new).
- Benchmarks `16/16`, precision and recall `100%`.
- Real-site check on a 30-page blog: no store false alarms, one Low finding.
