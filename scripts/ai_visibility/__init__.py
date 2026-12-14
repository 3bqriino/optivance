"""Optivance Phase 5 GEO/AEO and AI Search Visibility modules."""

from scripts.ai_visibility.ai_crawler_policy import (
    DOCUMENTED_CRAWLERS,
    AICrawlerPolicyReport,
    analyze_ai_crawler_policy,
)
from scripts.ai_visibility.answer_readiness import AnswerReadinessResult, evaluate_answer_readiness
from scripts.ai_visibility.entity_consistency import EntityConsistencyReport, check_entity_consistency
from scripts.ai_visibility.geo_analysis import (
    GEO_SCORE_VERSION,
    AICitationObservation,
    GEOReadinessReport,
    analyze_geo_readiness,
    import_ai_citations,
)

__all__ = [
    "DOCUMENTED_CRAWLERS",
    "AICrawlerPolicyReport",
    "analyze_ai_crawler_policy",
    "AnswerReadinessResult",
    "evaluate_answer_readiness",
    "EntityConsistencyReport",
    "check_entity_consistency",
    "GEO_SCORE_VERSION",
    "AICitationObservation",
    "GEOReadinessReport",
    "import_ai_citations",
    "analyze_geo_readiness",
]
