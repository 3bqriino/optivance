# Optivance v1.5.0-beta.1 — Agency workflow, changes & migrations (beta)

Two roadmap batches in one release. Python standard library only, no paid data, everything stored on your computer.

## Agency workflow (v1.4)

- **Fix proposals**: cause, before/after and ready code. Optivance never edits your live site. `fixes apply` changes only a local folder of HTML files, only the proposals you name, with a log, a backup and `fixes revert`.
- **Tasks**: priority, owner, due date, status, notes and CSV export.
- **Project comparison**: all clients side by side and their progress over the months.
- **Knowledge base**: decisions, reports, finished tasks and experiments per client.
- **White-label reports**: your colors, contact details and logo, with no mention of Optivance unless you turn it on.

## Changes & migrations (v1.5)

- **Migration assistant**: old-site snapshot, suggested redirect map, map check, server rules, live check, old vs new report.
- **Competitor changes**: what changed on their public pages since your last visit.
- **Change impact** and **SEO experiments**: a timeline of changes, and before/after next to the rest of the site.
- **JavaScript pages**: pages that look empty without JavaScript, and raw vs rendered comparison.

```bash
python -m optivance fixes suggest https://your-site.com --output fixes.json
python -m optivance migrate snapshot https://old-site.com --output old.json
python -m optivance gui
```

## 🔑 Needs your own account

**To see what happened to clicks after a change, or to finish an experiment, sign in to your Google Search Console account** and export rows with `date`, `landing_page`, `clicks` and `impressions`. The account is free and Optivance only reads the file you give it. Until then that part stays "Unavailable"; it is never estimated.

## Honesty notes

- Before/after is an observation, not proof of cause.
- Redirect suggestions carry a confidence and a reason; review them. Pages with no clear match are left empty, not sent to the home page.
- If a crawl was cut short, competitor pages are reported as "newly seen", not "new".

## Fixed

- Client reports no longer count an issue as new and resolved when only its number changed.

## Verification

- `253/253` tests passing with `-W error` (30 new). Benchmarks `16/16`, precision and recall `100%`.
