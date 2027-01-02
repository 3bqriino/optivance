# Optivance v1.5.1-beta.1 — No score without evidence (beta)

A small fix release. Update if you use v1.5.0-beta.1.

## Fixed

- **Offline sites no longer get a health index of 100.** When Optivance cannot read a single page (the site is down, returns only errors, or blocks crawlers), the GUI says so, and audit commands stop with a clear message and no score.
- **Monitoring survives an outage.** `monitor watch` raises one critical alert and keeps the last good snapshot, so changes made while the site was down are still found afterwards.
- The priority badge in the GUI issue details is no longer squashed.

Monthly client reports (`clients run`) already refused to score unreadable sites, so they are not affected.

## Changed

- The [README](https://github.com/3bqriino/optivance#readme) is now short and visual, in English and Arabic. Details moved to [features](https://github.com/3bqriino/optivance/blob/main/docs/features.md), [commands](https://github.com/3bqriino/optivance/blob/main/docs/commands.md) and [benchmarks](https://github.com/3bqriino/optivance/blob/main/docs/benchmarks.md).
- **For scripts:** audit commands now exit with code 1 (`SITE_NOT_READ`) when no page could be read. They used to exit with 0.

## Verification

- `258/258` tests passing with `-W error` (5 new). Benchmarks `16/16`, precision and recall `100%`.
