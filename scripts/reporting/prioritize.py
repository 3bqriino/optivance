"""Explainable issue prioritization and a site health index (stdlib only).

Priority = how bad (severity) x how sure (confidence) + how much it matters (impact) +
how widespread (affected URLs) - how hard (effort). Every component is returned so the order
can be audited. The health index is an internal Optivance heuristic, not a search-engine score.
"""

from __future__ import annotations

import math
import re
from typing import Any

SEVERITY_WEIGHT = {"Critical": 100.0, "High": 70.0, "Medium": 40.0, "Low": 20.0, "Informational": 5.0}
CONFIDENCE_FACTOR = {"Confirmed": 1.0, "High": 0.9, "Medium": 0.7, "Low": 0.5, "Unknown": 0.4}
IMPACT_BONUS = {"High": 15.0, "Medium": 8.0, "Low": 0.0}
EFFORT_PENALTY = {"High": 10.0, "Medium": 5.0, "Low": 0.0}
HEALTH_PENALTY = {"Critical": 12.0, "High": 6.0, "Medium": 2.5, "Low": 0.75, "Informational": 0.0}
BUCKETS = (("P1", 85.0, "Fix now"), ("P2", 50.0, "Fix next"), ("P3", 20.0, "Plan"), ("P4", 0.0, "Nice to have"))


# Counts inside titles ("104 image(s) ...", "35% of ...") change every month while the issue stays the same.
# HTTP status codes are part of the issue and are kept.
# Names inside titles (Topic "x") tell copies of one issue apart; the health index treats them as one.
_QUOTED = re.compile(r'"[^"]*"')
# 1 = every finding penalized separately (up to v1.5.1-beta.1); 2 = each distinct issue once.
# Scores from different versions are not comparable.
HEALTH_METHOD = 2
_COUNT = re.compile(r"(?<!HTTP )\b\d+(?:\.\d+)?\b")


def normalize_key(key: str) -> str:
    return _COUNT.sub("#", key)


def finding_key(f: dict[str, Any], *, with_url: bool = False) -> str:
    """Stable identity of an issue across audits."""
    key = normalize_key(f"{f.get('category')}|{f.get('finding_title')}")
    return f"{key}|{f.get('affected_url')}" if with_url else key


def _affected(f: dict[str, Any]) -> int:
    try:
        n = int(f.get("affected_url_count") or 0)
    except (TypeError, ValueError):
        n = 0
    return max(n, 1)


def score_finding(f: dict[str, Any]) -> dict[str, Any]:
    sev = str(f.get("severity") or "Medium")
    base = SEVERITY_WEIGHT.get(sev, 40.0) * CONFIDENCE_FACTOR.get(str(f.get("confidence") or "Medium"), 0.7)
    impact = IMPACT_BONUS.get(str(f.get("impact") or "Low"), 0.0)
    reach = min(20.0, round(4.0 * math.log2(_affected(f) + 1), 2))
    effort = EFFORT_PENALTY.get(str(f.get("effort") or "Medium"), 5.0)
    total = round(max(0.0, base + impact + reach - effort), 1)
    bucket = next((b for b, threshold, _ in BUCKETS if total >= threshold), "P4")
    if sev == "Informational" and bucket in {"P1", "P2"}:
        bucket = "P3"
    return {
        "priority_score": total,
        "priority": bucket,
        "priority_label": next(label for b, _, label in BUCKETS if b == bucket),
        "priority_components": {
            "severity_x_confidence": round(base, 1),
            "impact_bonus": impact,
            "reach_bonus": reach,
            "effort_penalty": -effort,
        },
    }


def prioritize_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = [{**f, **score_finding(f)} for f in findings]
    out.sort(key=lambda f: (-f["priority_score"], str(f.get("finding_id") or "")))
    return out


def comparable_health(summary: dict[str, Any] | None) -> float | None:
    """A saved summary's health index, or ``None`` when it was calculated with another method."""
    if not summary or int(summary.get("health_method") or 1) != HEALTH_METHOD:
        return None
    return summary.get("health_index")


def health_index(findings: list[dict[str, Any]]) -> dict[str, Any]:
    # One issue counts once, weighted by how many URLs it touches. Counting every page's copy of the
    # same small issue separately pushed any large site to 0.
    worst: dict[str, float] = {}
    reach: dict[str, int] = {}
    for f in findings:
        key = _QUOTED.sub("", finding_key(f))
        worst[key] = max(worst.get(key, 0.0), HEALTH_PENALTY.get(str(f.get("severity") or "Medium"), 2.5))
        reach[key] = reach.get(key, 0) + _affected(f)
    penalty = sum(w * min(3.0, 1.0 + math.log10(reach[k])) for k, w in worst.items())
    score = round(max(0.0, 100.0 - penalty), 1)
    counts: dict[str, int] = {k: 0 for k in SEVERITY_WEIGHT}
    for f in findings:
        counts[str(f.get("severity") or "Medium")] = counts.get(str(f.get("severity") or "Medium"), 0) + 1
    return {
        "health_index": score,
        "severity_counts": counts,
        "method_version": HEALTH_METHOD,
        "method": "100 minus one severity-weighted penalty per distinct issue, scaled by affected URLs (internal Optivance heuristic).",
    }
