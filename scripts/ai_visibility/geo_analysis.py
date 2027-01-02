"""GEO/AEO readiness analysis, AI citation observation ingestion, and decomposable heuristic scoring (stdlib only).

Epistemic invariants:
- NEVER fabricates AI citations or AI visibility percentages.
- External citation observations are strictly separated from heuristic readiness scores.
- If no external citation source is supplied, AI citation visibility is reported as ``not_observed``.
- Public, versioned, decomposable heuristic readiness score explicitly labeled as an
  internal Optivance readiness indicator — NEVER a Google or AI-platform ranking score.
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.ai_visibility.ai_crawler_policy import AICrawlerPolicyReport, analyze_ai_crawler_policy
from scripts.ai_visibility.answer_readiness import AnswerReadinessResult, evaluate_answer_readiness
from scripts.ai_visibility.entity_consistency import EntityConsistencyReport, check_entity_consistency
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult, is_redirect_alias
from scripts.discovery.robots_parser import RobotsTxtParser

GEO_SCORE_VERSION = "1.1.0"

ALLOWED_CITATION_SOURCES: frozenset[str] = frozenset(
    {"manual_observation", "user_export", "authorized_provider"}
)


@dataclass(frozen=True)
class AICitationObservation:
    """Externally observed AI citation record (never model-predicted)."""

    ai_platform: str
    query: str
    locale: str
    observed_at: str
    target_domain: str
    citation_url: str
    citation_context: str
    source_type: str
    verification_status: str  # "verified_external" | "unverified"
    evidence_reference: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "ai_platform": self.ai_platform,
            "query": self.query,
            "locale": self.locale,
            "observed_at": self.observed_at,
            "target_domain": self.target_domain,
            "citation_url": redact_url(self.citation_url),
            "citation_context": self.citation_context,
            "source_type": self.source_type,
            "verification_status": self.verification_status,
            "evidence_reference": self.evidence_reference,
        }


def import_ai_citations(raw_input: str | Path | dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any]:
    """Validate and ingest externally observed AI citation records (rejects model predictions)."""
    if isinstance(raw_input, Path) or (
        isinstance(raw_input, str) and not raw_input.lstrip().startswith(("[", "{")) and Path(raw_input).is_file()
    ):
        payload = json.loads(Path(raw_input).read_text(encoding="utf-8-sig"))
    elif isinstance(raw_input, str):
        payload = json.loads(raw_input)
    else:
        payload = raw_input

    items = payload.get("citations", []) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        return {
            "visibility_status": "invalid",
            "observations": [],
            "rejected": [{"reason": "Payload must be a list or an object with a 'citations' list."}],
        }

    observations: list[AICitationObservation] = []
    rejected: list[dict[str, Any]] = []

    for idx, rec in enumerate(items):
        if not isinstance(rec, dict):
            rejected.append({"index": idx, "reason": "Record must be a JSON object."})
            continue
        source_type = str(rec.get("source_type", "")).strip()
        if source_type not in ALLOWED_CITATION_SOURCES:
            rejected.append(
                {
                    "index": idx,
                    "reason": (
                        f"Rejected source_type={source_type!r}; model predictions cannot be "
                        f"imported as observed AI citations (allowed: {sorted(ALLOWED_CITATION_SOURCES)})."
                    ),
                }
            )
            continue
        platform = str(rec.get("ai_platform", "")).strip()
        query = str(rec.get("query", "")).strip()
        locale = str(rec.get("locale", "")).strip()
        observed_at = str(rec.get("observed_at", "")).strip()
        target_domain = str(rec.get("target_domain", "")).strip().lower()
        citation_url = str(rec.get("citation_url", "")).strip()
        ev_ref = str(rec.get("evidence_reference", "")).strip()
        if not all((platform, query, locale, observed_at, target_domain, citation_url, ev_ref)):
            rejected.append({"index": idx, "reason": "Missing one or more required citation observation fields."})
            continue
        try:
            _dt.datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        except ValueError:
            rejected.append({"index": idx, "reason": "Invalid ISO 8601 'observed_at' timestamp."})
            continue

        observations.append(
            AICitationObservation(
                ai_platform=platform,
                query=query,
                locale=locale,
                observed_at=observed_at,
                target_domain=target_domain,
                citation_url=citation_url,
                citation_context=str(rec.get("citation_context", "")).strip(),
                source_type=source_type,
                verification_status="verified_external" if source_type == "authorized_provider" else "unverified",
                evidence_reference=ev_ref,
            )
        )

    return {
        "visibility_status": "observed" if observations else "not_observed",
        "observed_count": len(observations),
        "observations": [o.to_dict() for o in observations],
        "rejected": rejected,
    }


@dataclass(frozen=True)
class GEOReadinessReport:
    score_version: str
    heuristic_readiness_score: float  # 0..100 normalized against evaluated_max_points
    score_components: dict[str, float | None]
    evaluated_max_points: float
    raw_points_earned: float
    not_evaluated_components: tuple[str, ...]
    score_denominator_note: str
    ai_citation_visibility_status: str  # "not_observed" | "observed"
    citation_observations: tuple[AICitationObservation, ...]
    page_readiness: tuple[AnswerReadinessResult, ...]
    entity_consistency: EntityConsistencyReport
    crawler_policy: AICrawlerPolicyReport | None
    disclaimer: str = (
        "Decomposable internal Optivance GEO/AEO readiness heuristic (v1.1.0) based on observable "
        "page structure, entity consistency, and crawler access. Unevaluated components are excluded "
        "from both numerator and denominator. NOT a Google or AI-platform score, and does NOT guarantee "
        "inclusion or citation in AI answers."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "score_version": self.score_version,
            "heuristic_readiness_score": self.heuristic_readiness_score,
            "raw_points_earned": self.raw_points_earned,
            "evaluated_max_points": self.evaluated_max_points,
            "not_evaluated_components": list(self.not_evaluated_components),
            "score_denominator_note": self.score_denominator_note,
            "score_components": dict(self.score_components),
            "ai_citation_visibility_status": self.ai_citation_visibility_status,
            "citation_observations": [c.to_dict() for c in self.citation_observations],
            "page_readiness": [p.to_dict() for p in self.page_readiness],
            "entity_consistency": self.entity_consistency.to_dict(),
            "crawler_policy": self.crawler_policy.to_dict() if self.crawler_policy else None,
            "disclaimer": self.disclaimer,
        }


def analyze_geo_readiness(
    crawl: CrawlResult,
    *,
    robots_parser: RobotsTxtParser | None = None,
    expected_organization_name: str | None = None,
    citation_observations: list[AICitationObservation] | None = None,
) -> GEOReadinessReport:
    """Compute evidence-based GEO/AEO readiness without fabricating citations or rankings."""
    pages_200 = [crawl.pages[u] for u in sorted(crawl.pages)
                 if crawl.pages[u].http_status == 200 and not is_redirect_alias(crawl, u)]
    readiness_list = [evaluate_answer_readiness(p) for p in pages_200]
    entity_report = check_entity_consistency(
        crawl,
        expected_organization_name=expected_organization_name,
    )

    r_parser = robots_parser
    if r_parser is None and crawl.robots_results:
        r_parser = next(iter(crawl.robots_results.values())).parser
    crawler_policy = analyze_ai_crawler_policy(r_parser) if r_parser is not None else None

    # Public, decomposable heuristic readiness formula (dynamic denominator per OPT-06):
    # - Answer structure & accessibility (60 pts): average (signals_met / signals_total) * 60
    # - Entity consistency (20 pts): 20 if consistent, 0 if inconsistent, excluded (not_evaluated) if insufficient_entities
    # - AI search/retrieval crawler accessibility (20 pts): fraction of retrieval crawlers allowed * 20 (excluded if no robots)
    evaluated_max = 0.0
    raw_earned = 0.0
    not_evaluated: list[str] = []

    structure_pts: float | None
    if readiness_list:
        avg_ratio = sum(r.readiness_signals_met / r.readiness_signals_total for r in readiness_list) / len(readiness_list)
        structure_pts = round(avg_ratio * 60.0, 2)
        evaluated_max += 60.0
        raw_earned += structure_pts
    else:
        structure_pts = None
        not_evaluated.append("answer_structure_and_accessibility")

    entity_pts: float | None
    if entity_report.status == "not_evaluated":
        entity_pts = None
        not_evaluated.append("entity_consistency")
    elif entity_report.consistent is True:
        entity_pts = 20.0
        evaluated_max += 20.0
        raw_earned += 20.0
    else:
        entity_pts = 0.0
        evaluated_max += 20.0

    crawler_pts: float | None
    if crawler_policy is not None:
        retrieval_bots = [
            e
            for e in crawler_policy.entries
            if e.category in {"search_crawler", "ai_search_retrieval_crawler", "ai_user_triggered_crawler"}
        ]
        allowed_ratio = (
            sum(1 for e in retrieval_bots if e.root_allowed) / len(retrieval_bots) if retrieval_bots else 0.0
        )
        crawler_pts = round(allowed_ratio * 20.0, 2)
        evaluated_max += 20.0
        raw_earned += crawler_pts
    else:
        crawler_pts = None
        not_evaluated.append("retrieval_crawler_access")

    raw_earned = round(raw_earned, 2)
    total_score = round((raw_earned / evaluated_max) * 100.0, 2) if evaluated_max > 0 else 0.0
    denom_note = (
        f"Computed from {raw_earned}/{evaluated_max:.0f} evaluated points (normalized to 0-100)."
        if not not_evaluated
        else (
            f"Computed from {raw_earned}/{evaluated_max:.0f} evaluated points (normalized to 0-100); "
            f"excluded not_evaluated component(s): {', '.join(not_evaluated)}."
        )
    )
    cites = tuple(citation_observations or ())

    return GEOReadinessReport(
        score_version=GEO_SCORE_VERSION,
        heuristic_readiness_score=total_score,
        score_components={
            "answer_structure_and_accessibility_max_60": structure_pts,
            "entity_consistency_max_20": entity_pts,
            "retrieval_crawler_access_max_20": crawler_pts,
        },
        evaluated_max_points=evaluated_max,
        raw_points_earned=raw_earned,
        not_evaluated_components=tuple(not_evaluated),
        score_denominator_note=denom_note,
        ai_citation_visibility_status="observed" if cites else "not_observed",
        citation_observations=cites,
        page_readiness=tuple(readiness_list),
        entity_consistency=entity_report,
        crawler_policy=crawler_policy,
    )
