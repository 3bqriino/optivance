# Benchmarks & test results

[Back to README](../README.md)

## At a Glance

| Dimension | Verified State (`v1.5.0-beta.1`, beta) |
|---|---|
| **Official Website & Docs** | [optivance.3bqriino.com](https://optivance.3bqriino.com) (Bilingual EN / AR) |
| **Runtime & Dependencies** | Python 3.11+ standard library only — **`0` mandatory third-party packages** (`dependencies = []`) |
| **Architecture** | **5 Engines** • **26 Modules** • **3 Runtime Tiers** • **5 Draft 2020-12 Schemas** • **4 Safety Modes** |
| **Test & Security Suites** | **`258/258`** strict tests passing (`-W error`) • **`154`** zero-dep `--without-pip` tests • **`59/59`** security tests |
| **Local Ground-Truth Benchmarks** | **`16/16`** synthetic fixtures (`F01`–`F16`) • **`100%`** 1-to-1 Precision & Recall • **`41/41`** `AuditGate` verified |
| **Held-Out Routing & Footprint** | **`97.78%`** (`44/45`) routing accuracy • `SKILL.md` **`890` tokens** (`< 3,500` target) |

## Benchmark Methodology

`evals/benchmark_runner.py` evaluates 16 local **synthetic** ground-truth fixtures (`F01`–`F16`) on ephemeral `127.0.0.1:0` servers with exact 1-to-1 maximum bipartite matching, explicit `allowed_findings`, independent `f01_critical_high_fp` control, and real Phase 3 `AuditGate.evaluate_finding()` verification:

- **Fixtures Passed:** `16/16` (`34` TP, `12` explicit allowed auxiliary, `0` FP, `0` FN → **100% Precision**, **100% Recall**)
- **F01 Critical/High FP:** `0` | **Evidence Completeness:** `100%` | **`AuditGate` Verification:** `100%` (`41/41` submitted; 3 `not_applicable`)
- **Held-Out Routing Accuracy:** `97.78%` (`44/45`) | **Execution Safety:** `100%` (`4/4`)

<details>
<summary><strong>Preview Synthetic Benchmark Results &amp; Generated Report Screenshots</strong></summary>
<br />
<p align="center">
  <img src="../assets/github/benchmark-results.png" alt="Synthetic Local Ground-Truth Benchmarks F01-F16" width="100%" />
</p>
<p align="center">
  <img src="../assets/github/report-example.png" alt="Generated Audit Report Example — Synthetic Fixture F10" width="100%" />
</p>
</details>
