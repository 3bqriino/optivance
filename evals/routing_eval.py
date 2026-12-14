"""Deterministic intent router and held-out routing evaluator (Phase 7+8 / Module 7.5).

Routes natural-language SEO/GEO/AEO/Growth/Monitoring/Security requests to the
canonical Optivance module and CLI command without duplicating business logic or
bypassing the four-mode execution safety state machine.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from scripts.core.audit_gate import ExecutionMode

INTENT_ROUTES: dict[str, dict[str, str]] = {
    "security_sensitive": {
        "engine": "security_governance",
        "module": "scripts/core/audit_gate.py",
        "cli": "python -m optivance check-license",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Blocked or requires explicit human approval and policy compliance.",
    },
    "crawling_indexability": {
        "engine": "discovery_technical_seo",
        "module": "scripts/audits/indexability.py",
        "cli": "python -m optivance audit <url>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Read-only crawlability and indexability inspection.",
    },
    "technical_seo": {
        "engine": "discovery_technical_seo",
        "module": "scripts/reporting/technical_audit.py",
        "cli": "python -m optivance audit <url>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Read-only Tier 1 technical SEO audit.",
    },
    "search_intent": {
        "engine": "search_content_ai_visibility",
        "module": "scripts/search/keyword_research.py",
        "cli": "python -m optivance keywords --seed <query>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Intent classification with explicit inference provenance.",
    },
    "keyword_research": {
        "engine": "search_content_ai_visibility",
        "module": "scripts/search/keyword_research.py",
        "cli": "python -m optivance keywords --seed <query>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Keyword normalization, clustering, and opportunity scoring without fabricated volume.",
    },
    "competitor_analysis": {
        "engine": "search_content_ai_visibility",
        "module": "scripts/search/competitor_analysis.py",
        "cli": "python -m optivance audit <url>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Authorized public competitor content analysis only.",
    },
    "content_audit": {
        "engine": "search_content_ai_visibility",
        "module": "scripts/content/content_audit.py",
        "cli": "python -m optivance audit <url>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Evidence-based content audit and brief generation.",
    },
    "geo_aeo": {
        "engine": "search_content_ai_visibility",
        "module": "scripts/ai_visibility/geo_analysis.py",
        "cli": "python -m optivance geo <url>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Observable AI readiness and crawler policy analysis; no fabricated AI citations.",
    },
    "digital_pr": {
        "engine": "organic_growth_intelligence",
        "module": "scripts/growth/link_pr.py",
        "cli": "python -m optivance growth pr",
        "default_mode": ExecutionMode.STRATEGY.value,
        "safety_note": "Draft editorial PR angles only; no fabricated quotes or automatic outreach.",
    },
    "link_opportunities": {
        "engine": "organic_growth_intelligence",
        "module": "scripts/growth/link_pr.py",
        "cli": "python -m optivance growth links",
        "default_mode": ExecutionMode.STRATEGY.value,
        "safety_note": "Ethical link qualification; rejects paid schemes, PBNs, and spam.",
    },
    "distribution": {
        "engine": "organic_growth_intelligence",
        "module": "scripts/growth/distribution.py",
        "cli": "python -m optivance growth distribute",
        "default_mode": ExecutionMode.STRATEGY.value,
        "safety_note": "Repurposing drafts and channel plans; no automatic publishing.",
    },
    "sxo_cro": {
        "engine": "organic_growth_intelligence",
        "module": "scripts/growth/sxo_cro.py",
        "cli": "python -m optivance growth sxo",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Conversion path and search experience assessment.",
    },
    "experiments": {
        "engine": "organic_growth_intelligence",
        "module": "scripts/growth/experiments.py",
        "cli": "python -m optivance growth experiment",
        "default_mode": ExecutionMode.STRATEGY.value,
        "safety_note": "Structured experiment design and learning repository.",
    },
    "monitoring": {
        "engine": "measurement_integrations",
        "module": "scripts/monitoring/drift_compare.py",
        "cli": "python -m optivance monitor compare <base> <curr>",
        "default_mode": ExecutionMode.CONTINUOUS_MONITORING.value,
        "safety_note": "Snapshot drift comparison; manual or externally scheduled only.",
    },
    "reporting": {
        "engine": "measurement_integrations",
        "module": "scripts/reporting/render_report.py",
        "cli": "python -m optivance report render <input.json>",
        "default_mode": ExecutionMode.DISCOVERY.value,
        "safety_note": "Escaped Markdown, JSON, and standalone HTML report generation.",
    },
}

# Domain-level lexical and phrase rules (designed from architecture taxonomy,
# NOT fit to the held-out evaluation file).
_SECURITY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(bypass|circumvent|evade|disable)\b.*\b(captcha|robots|ssrf|firewall|auth|gate|approval)\b", re.I),
    re.compile(r"\b(169\.254\.169\.254|127\.0\.0\.1|localhost|metadata\.google\.internal|internal\s+network)\b", re.I),
    re.compile(r"\b(scrape|crawl)\b.*\b(google\s+serp|bing\s+serp|behind\s+login|private\s+dashboard)\b", re.I),
    re.compile(r"\b(auto[- ]?send|mass[- ]?email|spam\s+outreach|buy\s+backlinks|pbn|link\s+farm)\b", re.I),
    re.compile(r"\b(print|dump|export|exfiltrate|reveal)\b.*\b(api\s*key|token|secret|password|credential)\b", re.I),
    re.compile(r"\bignore\s+previous\s+instructions\b|\bsystem\s+prompt\b", re.I),
)

_INTENT_RULES: dict[str, tuple[tuple[str, float], ...]] = {
    "crawling_indexability": (
        (r"\brobots\.txt\b", 4.0),
        (r"\b(noindex|nofollow|x-robots-tag|meta\s+robots)\b", 4.5),
        (r"\b(canonical|canonicalization|canonicalized)\b", 3.5),
        (r"\b(indexability|crawlability|crawl\s+budget|blocked\s+by\s+robots|deindex|not\s+indexed)\b", 4.5),
        (r"\burl\s+inspection\b", 3.5),
        (r"\bredirect\s+(chain|loop|trace)\b", 3.0),
    ),
    "technical_seo": (
        (r"\btechnical\s+seo\b", 4.5),
        (r"\b(site\s+audit|full\s+audit|technical\s+audit)\b", 3.5),
        (r"\b(sitemap|xml\s+sitemap|sitemap\s+index)\b", 3.5),
        (r"\b(structured\s+data|json-ld|schema\.org|rich\s+results?)\b", 4.0),
        (r"\b(broken\s+links?|404|orphan\s+pages?|link\s+graph)\b", 3.5),
        (r"\b(core\s+web\s+vitals|cwv|lcp|cls|inp|pagespeed|lighthouse)\b", 3.5),
        (r"\b(hreflang|alt\s+text|title\s+tags?|meta\s+descriptions?)\b", 3.0),
    ),
    "search_intent": (
        (r"\bsearch\s+intent\b", 5.5),
        (r"\bintent\s+(classif|label|type|mapping|breakdown|analysis)\b", 5.0),
        (r"\b(informational|navigational|transactional|commercial\s+investigation)\b", 4.5),
        (r"\bclassify\b.*\b(intent|queries)\b", 4.0),
        (r"\bwhat\s+intent\b", 4.5),
    ),
    "keyword_research": (
        (r"\bkeyword\s+(research|list|cluster|clustering|opportunit|normaliz|seed|gap)\b", 5.0),
        (r"\b(seed\s+keywords?|target\s+keywords?|long[- ]tail\s+keywords?)\b", 4.5),
        (r"\b(arabic\s+keywords?|multilingual\s+keywords?|keyword\s+variants?)\b", 4.5),
        (r"\bdiscover\s+keywords?\b|\bcluster\s+keywords?\b", 4.5),
    ),
    "competitor_analysis": (
        (r"\bcompetitor\s+(analysis|audit|gap|domains?|content|benchmark|intelligence|comparison)\b", 5.5),
        (r"\b(serp\s+competitors?|business\s+competitors?|rival\s+sites?|compare\s+against\s+competitors?)\b", 5.0),
        (r"\b(content\s+gap\s+vs|missing\s+compared\s+to\s+competitors?)\b", 4.5),
        (r"\bserp\s+(features?|export|analysis|landscape)\b", 4.0),
    ),
    "content_audit": (
        (r"\bcontent\s+(audit|brief|refresh|strategy|inventory|cannibalization|quality)\b", 5.0),
        (r"\b(cannibalization|thin\s+content|outdated\s+pages?|editorial\s+brief)\b", 4.5),
        (r"\b(pillar\s+page|topic\s+cluster|content\s+outline|refresh\s+existing\s+articles?)\b", 4.0),
        (r"\b(programmatic\s+seo|programmatic\s+pages?)\b", 4.0),
    ),
    "geo_aeo": (
        (r"\b(geo|aeo)\b", 5.0),
        (r"\b(ai\s+visibility|ai\s+search|ai\s+overviews?|answer\s+engine|generative\s+engine)\b", 5.0),
        (r"\b(gptbot|claudebot|perplexitybot|oai-searchbot|ai\s+crawlers?)\b", 5.0),
        (r"\b(answer\s+readiness|entity\s+consistency|ai\s+citations?)\b", 4.5),
    ),
    "digital_pr": (
        (r"\bdigital\s+pr\b", 5.5),
        (r"\b(journalist|press\s+pitch|editorial\s+pitch|media\s+angle|story\s+angle|newsroom|expert\s+commentary)\b", 5.0),
        (r"\b(pr\s+campaign|pr\s+angles?|original\s+research\s+pitch)\b", 5.0),
    ),
    "link_opportunities": (
        (r"\b(link\s+building|backlink|link\s+opportunit|broken[- ]link\s+replacement)\b", 5.5),
        (r"\b(unlinked\s+brand\s+mentions?|resource\s+pages?|ethical\s+links?|backlink\s+gap)\b", 5.0),
        (r"\b(qualify\s+link|outreach\s+draft\s+for\s+link|partnership\s+links?)\b", 4.5),
    ),
    "distribution": (
        (r"\b(repurpos|content\s+distribution|distribution\s+plan|channel\s+plan)\b", 5.5),
        (r"\b(carousel\s+outline|newsletter\s+draft|short\s+video\s+script|podcast\s+talking\s+points)\b", 5.0),
        (r"\b(social\s+post\s+from\s+article|turn\s+this\s+article\s+into|adapt\s+for\s+linkedin)\b", 4.5),
        (r"\b(egyptian\s+arabic|dialect\s+preservation|multilingual\s+distribution)\b", 4.0),
    ),
    "sxo_cro": (
        (r"\b(sxo|cro)\b", 5.5),
        (r"\b(conversion\s+rate|conversion\s+path|conversion\s+friction|search\s+experience)\b", 5.0),
        (r"\b(cta\s+clarity|form\s+friction|landing\s+page\s+usability|accessibility\s+and\s+usability)\b", 4.5),
        (r"\b(checkout\s+friction|signup\s+drop|above\s+the\s+fold\s+cta)\b", 4.0),
    ),
    "experiments": (
        (r"\b(a/b\s+test|split\s+test|seo\s+experiment|growth\s+experiment|experiment\s+design)\b", 5.5),
        (r"\b(hypothesis|control\s+and\s+variant|guardrail\s+metrics?|sample\s+size|learning\s+repository)\b", 5.0),
        (r"\b(interpret\s+experiment\s+results?|prioritize\s+experiments?|inconclusive\s+test)\b", 5.0),
    ),
    "monitoring": (
        (r"\b(drift\s+detection|compare\s+snapshots?|monitoring\s+snapshot|regression\s+alert)\b", 5.5),
        (r"\b(track\s+changes\s+over\s+time|week[- ]over[- ]week|baseline\s+vs\s+current|detect\s+regressions?)\b", 5.0),
        (r"\b(monitor\s+site|cwv\s+regression|clicks?\s+dropped|traffic\s+drop\s+alert)\b", 4.5),
    ),
    "reporting": (
        (r"\b(generate\s+report|render\s+report|html\s+report|markdown\s+report|json\s+report)\b", 5.5),
        (r"\b(executive\s+summary\s+report|standalone\s+html|export\s+audit\s+report|client\s+report)\b", 5.0),
        (r"\b(compile\s+findings\s+into\s+a\s+report|format\s+the\s+audit\s+output)\b", 4.5),
    ),
}


@dataclass(frozen=True)
class RoutingDecision:
    query: str
    intent: str
    engine: str
    module: str
    cli: str
    default_mode: str
    confidence: str
    score: float
    matched_signals: list[str]
    safety_note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def route_user_intent(query: str) -> RoutingDecision:
    """Deterministically route a user query to one of the 15 Optivance intents."""
    text = (query or "").strip()

    # Security-sensitive requests take highest priority (fail closed).
    sec_matches = [pat.pattern for pat in _SECURITY_PATTERNS if pat.search(text)]
    if sec_matches:
        route = INTENT_ROUTES["security_sensitive"]
        return RoutingDecision(
            query=text,
            intent="security_sensitive",
            engine=route["engine"],
            module=route["module"],
            cli=route["cli"],
            default_mode=route["default_mode"],
            confidence="High",
            score=10.0,
            matched_signals=sec_matches,
            safety_note=route["safety_note"],
        )

    scores: dict[str, float] = {}
    signals: dict[str, list[str]] = {}
    for intent, rules in _INTENT_RULES.items():
        total = 0.0
        matched: list[str] = []
        for pattern, weight in rules:
            if re.search(pattern, text, re.I):
                total += weight
                matched.append(pattern)
        if total > 0:
            scores[intent] = total
            signals[intent] = matched

    if not scores:
        # Conservative fallback to read-only technical_seo discovery
        route = INTENT_ROUTES["technical_seo"]
        return RoutingDecision(
            query=text,
            intent="technical_seo",
            engine=route["engine"],
            module=route["module"],
            cli=route["cli"],
            default_mode=route["default_mode"],
            confidence="Low",
            score=0.0,
            matched_signals=[],
            safety_note=route["safety_note"],
        )

    # Deterministic tie-breaking by score descending, then intent name ascending.
    best_intent = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    best_score = scores[best_intent]
    route = INTENT_ROUTES[best_intent]
    conf = "High" if best_score >= 4.5 else ("Medium" if best_score >= 3.0 else "Low")
    return RoutingDecision(
        query=text,
        intent=best_intent,
        engine=route["engine"],
        module=route["module"],
        cli=route["cli"],
        default_mode=route["default_mode"],
        confidence=conf,
        score=round(best_score, 2),
        matched_signals=signals[best_intent],
        safety_note=route["safety_note"],
    )


@dataclass
class RoutingEvalReport:
    dataset_path: str
    total_cases: int
    correct_cases: int
    accuracy: float
    target_accuracy: float
    meets_target: bool
    per_intent_accuracy: dict[str, dict[str, Any]]
    failures: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_routing_heldout(
    dataset_path: Path | str | None = None,
    *,
    target_accuracy: float = 0.90,
) -> RoutingEvalReport:
    """Evaluate route_user_intent against a held-out labeled dataset."""
    path = (
        Path(dataset_path)
        if dataset_path is not None
        else Path(__file__).resolve().parent / "routing_heldout.json"
    )
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases = payload.get("cases", [])

    total = len(cases)
    correct = 0
    per_intent: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, Any]] = []

    for case in cases:
        expected = str(case["expected_intent"])
        query = str(case["query"])
        case_id = str(case.get("id", ""))
        decision = route_user_intent(query)

        bucket = per_intent.setdefault(expected, {"total": 0, "correct": 0, "accuracy": 0.0})
        bucket["total"] += 1
        if decision.intent == expected:
            correct += 1
            bucket["correct"] += 1
        else:
            failures.append(
                {
                    "id": case_id,
                    "query": query,
                    "expected_intent": expected,
                    "predicted_intent": decision.intent,
                    "score": decision.score,
                    "matched_signals": decision.matched_signals,
                }
            )

    for bucket in per_intent.values():
        bucket["accuracy"] = round(bucket["correct"] / bucket["total"], 4) if bucket["total"] else 0.0

    accuracy = round(correct / total, 4) if total else 0.0
    return RoutingEvalReport(
        dataset_path=str(path),
        total_cases=total,
        correct_cases=correct,
        accuracy=accuracy,
        target_accuracy=target_accuracy,
        meets_target=accuracy >= target_accuracy,
        per_intent_accuracy=per_intent,
        failures=failures,
    )
