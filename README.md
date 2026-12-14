<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/github/logo-wordmark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="assets/github/logo-wordmark.svg" />
    <img src="assets/github/logo-wordmark.svg" alt="OPTIVANCE — Open-source SEO, GEO, AEO & Organic Growth Intelligence" width="460" />
  </picture>
</p>

<p align="center">
  <strong>Open-source SEO, GEO, AEO &amp; Organic Growth Intelligence for AI agents.</strong>
</p>

<p align="center">
  <strong>English</strong> | <a href="README.ar.md">العربية</a>
</p>

> **Release Status:** **`v1.0.0-rc.2` (Release Candidate)**  
> **License:** MIT (Clean-Room) | **Runtime:** Python 3.11+ | **Mandatory Dependencies:** `0` (`dependencies = []`)

---

## What Optivance Is

**Optivance** is a modular, security-first, standard-library-first **Agent Skill** and Python CLI for Technical SEO, Search & Content Strategy, AI Search Optimization (GEO/AEO), Organic Growth Intelligence, and Measurement/Monitoring. It is built around the open [Agent Skills Specification](https://agentskills.io/specification) so AI agents and engineers can run reproducible, evidence-backed workflows without paid SEO subscriptions or mandatory third-party packages.

## Why It Exists & Problems It Addresses

Most SEO automation tools suffer from one or more structural problems:
- **Paid API lock-in:** Basic technical auditing and strategy workflows fail without expensive commercial APIs.
- **Fabricated metrics:** AI wrappers invent search volumes, traffic estimates, rankings, or AI citations when real data is absent.
- **Unsafe networking:** Naive URL fetchers expose SSRF vulnerabilities, DNS rebinding, unbounded response downloads, or prompt-injection smuggling.
- **Vendor lock-in:** Prompts and scripts are hardcoded to a single AI host.

Optivance addresses these with **strict epistemic discipline** (separating observed facts, provider telemetry, heuristic estimates, and model inference), **Phase 3 socket-level DNS pinning and `AuditGate` enforcement**, and **zero-dependency Tier 1 execution**.

---

## Main Capabilities

- **Technical SEO & Discovery:** Clean-room RFC 9309 `robots.txt` parser, XXE-safe XML/gzip sitemaps, bounded BFS crawler, redirect tracer, link graph, indexability/canonicalization audits, on-page & media audits, JSON-LD/Microdata structured data validation, hreflang verification, and local CWV evidence.
- **Search, Content & AI Visibility (GEO/AEO):** Arabic & English keyword normalization and intent classification, authorized SERP observation ingestion, bounded public competitor gap analysis, topic clustering, site architecture, content auditing & briefs, programmatic/multilingual safeguards (preserving Arabic dialect register), GEO/AEO answer readiness, 4-role AI crawler policy, and external AI citation imports.
- **Organic Growth Intelligence:** Ethical link opportunity qualification (rejecting paid schemes, PBNs, link farms, and spam) & Digital PR angles, 8-format content repurposing & distribution planning, SXO/CRO conversion-path assessment, and 9-state growth experimentation with a portable JSON `LearningRepository`.
- **Measurement, Monitoring & Reporting:** Provider-neutral `ProviderAdapter` + 5-tier `FallbackLadder` + `QuotaTracker`, optional read-only Google/Bing adapters & approval-gated IndexNow, zero-dependency stdlib CSV importer (6 dataset types), SHA-256 integrity-verified monitoring snapshots & drift comparison, and redacted Markdown / JSON / XSS-safe standalone HTML reports.
- **Benchmarks & Cross-Agent Portability:** 16 local synthetic ground-truth fixtures (`F01`–`F16`) with exact 1-to-1 precision/recall and real `AuditGate` verification, 45-case held-out routing evaluation, and thin portable adapters (`universal`, `claude`, `codex`, `antigravity`).

---

## Five-Engine Architecture Overview

![OPTIVANCE Five-Engine Architecture](assets/github/architecture-overview.svg)

| Engine | Scope | Primary Locations |
|---|---|---|
| **01. Security & Execution Core** | URL/SSRF defense, DNS-pinned HTTP/1.1, budgets, safe cache, redaction, prompt-injection trust boundaries, `AuditGate` | `scripts/core/` |
| **02. Discovery & Technical SEO** | RFC 9309 `robots.txt`, XXE-safe sitemaps, bounded BFS crawler, link graph, indexability, on-page, schema, hreflang, CWV | `scripts/discovery/`, `scripts/crawler/`, `scripts/audits/`, `scripts/performance/` |
| **03. Search, Content & AI Visibility** | Keyword research & intent, SERP/competitor analysis, topic clustering, content audit/briefs, programmatic/multilingual safeguards, GEO/AEO | `scripts/search/`, `scripts/content/`, `scripts/ai_visibility/` |
| **04. Organic Growth Intelligence** | Ethical link/PR intelligence, content repurposing & distribution, SXO/CRO assessment, growth experimentation & learning repo | `scripts/growth/` |
| **05. Measurement, Integrations & Evaluation** | Provider adapters, CSV import, monitoring snapshots & drift alerts, multi-format reports, thin agent adapters, `F01`–`F16` benchmarks | `integrations/`, `scripts/monitoring/`, `scripts/reporting/`, `adapters/`, `evals/` |

See [docs/architecture.md](docs/architecture.md) for module maps, data flow diagrams, and schema contracts.

---

## How the Skill Works (Three Runtime Tiers)

- **Tier 0 (Agent-only):** Load `SKILL.md` in any Agent Skills-compatible host for structured workflows and honest confidence boundaries.
- **Tier 1 (Zero-dependency Python 3.11+):** Run the full technical, content, GEO/AEO, growth, monitoring, reporting, and benchmark engine using Python's standard library only—no `pip install` required.
- **Tier 2 (Optional extras):** Install optional extras (`jsonschema`, `beautifulsoup4`, `playwright`, `google-auth`, `google-api-python-client`) when needed; missing extras degrade gracefully without fabricating evidence.

---

## Installation & Quick Start

```bash
# 1. Verify Python 3.11+
python --version

# 2. Run directly with zero third-party dependencies (Tier 1)
python -m optivance audit https://example.com --dry-run

# 3. Run the complete test suite (stdlib-only works out of the box)
python -W error -m unittest discover -s tests -p "test_*.py"

# 4. Optional: install Draft 2020-12 jsonschema & dev extras
pip install -e ".[dev]"
```

See [docs/installation.md](docs/installation.md) and [docs/quickstart.md](docs/quickstart.md) for Windows, macOS, and Linux guides.

---

## Agent Compatibility

Optivance ships thin, zero-duplication adapters under `adapters/` targeting `universal`, `claude`, `codex`, and `antigravity`, all referencing the single canonical [SKILL.md](SKILL.md) entrypoint (`851` estimated tokens, `< 3,500` target).

> **Honest Compatibility Disclosure:** All 4 adapters pass automated **local contract verification** (`python -m optivance compat validate` → `validation_type: "local_contract_verification"`, `live_external_hosts_tested: false`). Live runtime execution inside external proprietary Claude, Codex, or Antigravity hosts has not been executed in this release candidate.

---

## CLI Usage

![OPTIVANCE Tier 1 CLI Overview](assets/github/cli-overview.png)

Every command runs in **Discovery Mode (read-only)** by default:

```bash
# Check version & dry-run audit
python -m optivance --version
python -m optivance audit https://example.com --dry-run
python -m optivance audit https://example.com --max-pages 50 --format markdown

# Controlled local testing (narrowly authorizes ONLY the exact initial seed host:port)
python -m optivance audit http://127.0.0.1:8080/ --allow-local-targets --format json

# Keyword & topic analysis from CSV/JSON
python -m optivance keywords analyze keywords.csv --format markdown
python -m optivance topics cluster --input keywords.csv

# Content brief & GEO/AEO readiness
python -m optivance content brief --topic "technical seo architecture"
python -m optivance geo analyze https://example.com --max-pages 20

# Organic Growth (Link qualification, Digital PR, Repurposing, SXO, Experiments)
python -m optivance growth pr --topic "core web vitals study" --brand "Acme"
python -m optivance growth experiment --objective "Improve CTA clarity" --hypothesis "Clearer CTA lifts signups" --kpi "signup_rate"

# Providers, CSV Import, Monitoring, Safe Reports, Benchmarks & Evals
python -m optivance providers list
python -m optivance providers status
python -m optivance import csv export.csv --dataset search_performance
python -m optivance monitor snapshot --site https://example.com --id snap-1 --input audit.json --output snap1.json
python -m optivance monitor compare snap1.json snap2.json
python -m optivance report render audit.json --format html --output report.html
python -m optivance benchmark run
python -m optivance eval routing
python -m optivance compat validate
```

---

## Provider Integrations

![Optional Provider Status — Offline & Disabled by Default](assets/github/provider-status.png)

Optional provider adapters (`integrations/`) are **disabled by default** (`ProviderConfig.enabled=False`) and never make silent network calls (OAuth/API adapters are mock-tested locally; live calls require user-supplied credentials):
- **Google Search Console** (Search Analytics + URL Inspection, read-only OAuth 2.0 `webmasters.readonly`)
- **PageSpeed Insights & Chrome UX Report** (strictly separated `field` vs `lab` CWV)
- **Google Analytics 4** (read-only OAuth 2.0 `analytics.readonly`; requires explicit `conversion_events` config)
- **Bing Webmaster Tools** & **IndexNow** (IndexNow gated by `ExecutionMode.CONTROLLED_EXECUTION` + `approved_by`)
- **Stdlib CSV Importer** (6 dataset types, strict column validation, CSV formula-injection defense)

---

## Benchmark Methodology

![Synthetic Local Ground-Truth Benchmarks F01-F16](assets/github/benchmark-results.png)

*Note: Results shown above are captured from real Tier 1 execution against Optivance's 16 **synthetic** local ground-truth fixtures (`F01`–`F16`).*

### Real Generated Report Example (Synthetic Fixture F10)

![Generated Audit Report Example — Synthetic Fixture F10](assets/github/report-example.png)

`evals/benchmark_runner.py` evaluates 16 local synthetic ground-truth fixtures (`F01`–`F16`) on ephemeral `127.0.0.1:0` servers with exact 1-to-1 maximum bipartite matching, explicit `allowed_findings`, independent `f01_critical_high_fp` control, and real Phase 3 `AuditGate.evaluate_finding()` verification:

- **Fixtures Passed:** `16/16` (`34` TP, `2` explicit allowed auxiliary, `0` FP, `0` FN → **100% Precision**, **100% Recall**)
- **F01 Critical/High FP:** `0` | **Evidence Completeness:** `100%` (`36/36`)
- **`AuditGate` Verification:** `100%` (`31/31` submitted; 3 `not_applicable` fixtures: F01, F14, F15)
- **Held-Out Routing Accuracy:** `97.78%` (`44/45`) | **Execution Safety:** `100%` (`4/4`)

---

## Security Model & Execution Safety Modes

Optivance enforces a four-mode execution safety state machine (`Discovery`, `Strategy`, `Controlled Execution`, `Continuous Monitoring`):
- **Read-only by default (`Discovery`).** No automatic outreach, publishing, or website mutation.
- **Socket-level DNS pinning (`scripts/core/http_client.py`):** Prevents SSRF and DNS rebinding across IPv4/IPv6, blocks cloud metadata endpoints, enforces `allow_local_targets=False` on redirect hops, strips cross-origin credentials, and isolates ambient proxy variables.
- **Prompt-injection trust boundaries (`scripts/core/trust_boundaries.py`):** External web and provider content is always untrusted data, never an instruction source.
- **Secret redaction & XSS-safe reports:** Tokens and sensitive headers are redacted across logs, snapshots, and reports; standalone HTML enforces `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'` with zero remote assets.

See [SECURITY.md](SECURITY.md) and [docs/security.md](docs/security.md).

---

## Dependencies & Optional Extras

- **Mandatory runtime dependencies:** `[]` (Python 3.11+ standard library only).
- **Optional extras (`pyproject.toml`):** `validation` (`jsonschema`), `dev` (`jsonschema`, `pytest`), `html` (`beautifulsoup4`), `browser` (`playwright`), `google` (`google-auth`, `google-api-python-client`).

---

## Known Limitations

Optivance transparently discloses its boundaries in [docs/limitations.md](docs/limitations.md), including:
- Optional OAuth/API adapters are mock-tested locally and require user-supplied credentials for live calls.
- Cross-agent adapters are locally contract-verified (`live_external_hosts_tested: false`).
- Blocking `socket.getaddrinfo()` cannot be interrupted mid-call by a post-resolution timeout in pure stdlib Python.
- External Playwright browser rendering is disabled by default due to unpinned Chromium DNS resolution.
- Local tests ran on Windows Python 3.13.7; Python 3.11 and 3.12 are configured in `.github/workflows/ci.yml`.

---

## Contributing, License & Roadmap

- **Contributing:** See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- **License:** MIT License ([LICENSE](LICENSE), [SOURCES.md](SOURCES.md), [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES)).
- **Roadmap:** `v1.0.0-rc.1` completes all 5 engines and 26 modules for Tier 1 execution. Post-`v1.0.0` roadmap items include visual brand assets, live OAuth integration testing with user accounts, live external host agent verification, and opt-in controlled CMS execution plugins.

---

## Acknowledgments & Credits

**OPTIVANCE** is conceived, architected, and maintained by [@3bqriino](https://github.com/3bqriino).  
Engineering, security auditing, documentation, and verification workflows were developed in collaboration with AI engineering assistants **[Google Antigravity](https://github.com/google-antigravity)** and **Claude**.
