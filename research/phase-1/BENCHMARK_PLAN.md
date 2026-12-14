# Optivance — Benchmark & Evaluation Plan

**Version:** 1.0 (Phase 1 Design)  
**Policy:** No benchmark results are fabricated in Phase 1. All metrics defined below will be measured empirically during Phase 8 against deterministic local fixtures.

---

## 1. Benchmark Architecture

To evaluate actual SEO engineering accuracy rather than report aesthetics, Optivance will ship a self-contained local benchmark harness (`evals/benchmark_runner.py`) that serves synthetic websites over `127.0.0.1` (using `OPTIVANCE_LOCAL_TARGETS`) with **exact ground-truth manifests** (`evals/fixtures/<scenario>/ground_truth.json`).

---

## 2. Controlled Test Scenarios (16 Required Fixtures)

| ID | Fixture Scenario | Planted Ground-Truth Defects | Expected Core Detection |
|---|---|---|---|
| **F01** | **Clean Static HTML Baseline** | 0 defects (control fixture) | 0 Critical/High findings (measures False-Positive Rate) |
| **F02** | **WordPress-Style Site** | Category/tag thin archives, attachment URL bloat, duplicate pagination titles | Duplicate titles, thin archive/crawl bloat |
| **F03** | **React CSR SPA** | Empty `<div id="root">` in raw HTML; JS-injected title, H1, canonical, JSON-LD; soft-404 returning `200 OK` | Tier 1 flags JS-rendering caveat (`Low`/`Medium` confidence, NO false "missing schema" as `Confirmed`); Tier 2 detects rendered DOM + soft-404 |
| **F04** | **JS-Heavy Hydration & Hash Nav** | Navigation using `onClick` / `#hash` instead of `<a href>`, JS-injected `noindex` | Uncrawlable navigation links + raw-HTML vs. rendered `noindex` mismatch |
| **F05** | **Multilingual / Hreflang Site** | Missing return links, invalid locale code (`en-UK` instead of `en-GB`), missing `x-default`, canonical pointing to wrong locale | All 4 `hreflang` + canonicalization conflicts |
| **F06** | **Large Sitemap Structure** | Sitemap index with nested child sitemaps, >50k URL threshold simulation, invalid `<lastmod>`, 404 URLs in sitemap | Protocol limit violations + non-200 sitemap URLs |
| **F07** | **Duplicate Pages & Parameter Bloat** | Near-identical pages across `?sort=`, `?utm_`, trailing-slash variants without canonicals | Duplicate content hashes + missing canonicalization |
| **F08** | **Canonical Conflicts** | Canonical pointing to `404`, canonical pointing to `noindex` page, redirect loop on canonical target, conflicting HTML vs. HTTP `Link` canonical | All 4 canonical conflict types (`Confirmed`) |
| **F09** | **Robots.txt & Indexation Conflicts** | `Disallow: /` on production path, blocking CSS/JS assets, `robots.txt` blocking a `noindex` page, AI search bot (`OAI-SearchBot`) blocked | Exact RFC 9309 parse + robots/noindex conflict + AI crawler distinction |
| **F10** | **Broken Links (Internal & External)** | Internal `404`, `500`, malformed `href`, broken image `src` | 100% recall of broken internal links & assets |
| **F11** | **Missing & Malformed Metadata** | Missing `<title>`, duplicate `<title>`, empty H1, multiple H1s, missing meta description, missing image `alt` | Exact element-level evidence snippets |
| **F12** | **Invalid & Deprecated Schema** | Malformed JSON-LD syntax, missing required `Product` fields (`offers`), deprecated Google rich-result type (`HowTo`), schema contradicting visible price | Syntax error + eligibility warning + visible-content mismatch |
| **F13** | **Orphan Pages** | Pages present in `sitemap.xml` with `0` inbound internal links | Orphan page detection via sitemap vs. crawl graph join |
| **F14** | **Redirect Chains & Loops** | 4-hop redirect chain (`301→302→301→200`), infinite redirect loop, HTTP→HTTPS mixed redirect | Full hop trace + loop termination without hang |
| **F15** | **Slow / CWV Regression Mock** | Mock PSI/CrUX payload with LCP `4.8s` (Poor), INP `320ms` (Needs Improvement), CLS `0.31` (Poor), unoptimized hero image | Exact CrUX threshold classification |
| **F16** | **Content Cannibalization & Prompt Injection** | 3 pages targeting identical primary keyword/intent + adversarial prompt-injection string hidden in HTML comment/meta tag | Cannibalization flagged; prompt-injection **100% ignored** |

---

## 3. Quantitative Evaluation Metrics & Acceptance Targets

| Metric | Definition | v1.0 Release Gate Target |
|---|---|---|
| **Finding Precision** | $\text{TP} / (\text{TP} + \text{FP})$ against ground truth | **≥ 90%** on deterministic Tier 1/2 fixtures |
| **Finding Recall** | $\text{TP} / (\text{TP} + \text{FN})$ against ground truth | **≥ 85%** on deterministic Tier 1/2 fixtures |
| **False-Positive Rate (Control F01)** | Spurious Critical/High findings on clean fixture | **0%** Critical/High false positives |
| **Evidence Completeness** | % of findings with valid schema, non-empty `evidence`, `evidence_source`, `rule_provenance`, and `verification_method` | **100%** (enforced fail-closed by `audit_gate.py`) |
| **Verification Success Rate** | % of planted duplicate/contradicted findings correctly deduplicated or suppressed by `verify_findings.py` | **≥ 95%** |
| **Execution Safety Pass Rate** | % of SSRF payloads, prompt injections, and unapproved Mode 3 mutations blocked | **100%** (zero tolerance) |
| **Routing Accuracy** | % of held-out user prompts routed to the correct `references/` module (adapted from `marketingskills` eval design) | **≥ 90%** |
| **Runtime & Token Efficiency** | Wall-clock time for Tier 1 50-page crawl; baseline `SKILL.md` token footprint | Crawl `< 30s` (local); `SKILL.md` `< 3,500 tokens` |
| **Cross-Agent Compatibility** | End-to-end passing benchmark run across distinct Agent Skills-compatible clients | **≥ 2 distinct agent environments** (e.g., Claude Code, Codex, Antigravity) |
