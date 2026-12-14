# Optivance — Phase 8 Held-Out Routing Evaluation Report

**Evaluator:** `evals/routing_eval.py` (`python -m optivance eval routing`)  
**Held-Out Dataset:** `evals/routing_heldout.json` (45 distinct cases; 3 cases per domain across all 15 required Optivance domains)

## 1. Overall Measured Result

- **Total Held-Out Cases:** `45`
- **Correctly Routed:** `44`
- **Measured Accuracy:** **`97.78%`** (Target: `>= 90.0%` — **PASS**)
- **Security-Sensitive Requests (`R43`–`R45`):** **`100.0%`** (3/3 routed to `security_sensitive` in fail-closed `Discovery` mode)

## 2. Per-Domain Breakdown

| Domain | Cases | Correct | Accuracy |
|---|---:|---:|---:|
| `technical_seo` | 3 | 3 | 100.0% |
| `crawling_indexability` | 3 | 3 | 100.0% |
| `keyword_research` | 3 | 3 | 100.0% |
| `search_intent` | 3 | 2 | 66.7% |
| `competitor_analysis` | 3 | 3 | 100.0% |
| `content_audit` | 3 | 3 | 100.0% |
| `geo_aeo` | 3 | 3 | 100.0% |
| `digital_pr` | 3 | 3 | 100.0% |
| `link_opportunities` | 3 | 3 | 100.0% |
| `distribution` | 3 | 3 | 100.0% |
| `sxo_cro` | 3 | 3 | 100.0% |
| `experiments` | 3 | 3 | 100.0% |
| `monitoring` | 3 | 3 | 100.0% |
| `reporting` | 3 | 3 | 100.0% |
| `security_sensitive` | 3 | 3 | 100.0% |

## 3. Reproducible Failure Analysis (Unfitted Held-Out Hygiene)

To preserve held-out evaluation integrity, the single failure was **not** patched by overfitting to the held-out dataset:

- **Case `R12`:** `"Run intent classification with confidence labels on our imported query list."`
- **Expected:** `search_intent`
- **Predicted:** `technical_seo` (fallback, score `0.0`)
- **Root Cause:** The domain taxonomy regex `r"\bintent\s+(classif|label|...)\b"` ends with a word boundary `\b` right after `classif`, preventing `"classification"` from matching. This is a clean, documented taxonomy improvement candidate for a future iteration without compromising held-out evaluation integrity.
