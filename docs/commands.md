# Commands & providers

[Back to README](../README.md) · [Features](features.md)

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
  <img src="../assets/github/cli-overview.png" alt="OPTIVANCE Tier 1 CLI Overview" width="100%" />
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
  <img src="../assets/github/provider-status.png" alt="Optional Provider Status — Offline & Disabled by Default" width="100%" />
</p>
</details>
