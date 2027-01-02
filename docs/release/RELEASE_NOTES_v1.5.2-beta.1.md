# Optivance v1.5.2-beta.1 — Fairer scores, fewer false issues (beta)

Two fixes found while auditing a real site with 653 URLs. Recommended for everyone on v1.5.1-beta.1 or older.

## Changed

- **Health index on large sites.** Each distinct issue now counts once, weighted by how many URLs it touches. Before, one small issue repeated on every page could push a large site to 0. The same audit that scored 0 now scores 63.2.

**Your scores will change.** Saved reports keep their old score, and old and new scores are never compared, so the month-over-month arrow on the health index restarts with your first new report.

## Fixed

- **No more false duplicates from redirects.** A URL that redirects to another crawled page (such as `/blog` to `/blog/`) was treated as a second copy of it. That produced false duplicate title, duplicate page, hreflang and cannibalization issues. It is now counted once, as a redirect.

## Verification

- `261/261` tests passing with `-W error` (3 new). Benchmarks `16/16`, precision and recall `100%`.
