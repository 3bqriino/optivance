"""Original, source-aware structured content brief generator (stdlib only).

Never copies competitor prose; guides original, fact-checked content creation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from scripts.search.keyword_research import classify_search_intent, detect_query_language, normalize_keyword


@dataclass(frozen=True)
class ContentBrief:
    """Structured content brief guiding original, evidence-backed writing."""

    proposed_title: str
    target_audience: str
    audience_confidence: str
    primary_intent: str
    primary_keyword: str
    secondary_keywords: tuple[str, ...]
    related_entities: tuple[str, ...]
    language: str
    questions_to_answer: tuple[str, ...]
    suggested_headings: tuple[str, ...]
    differentiation_angle: str
    competitor_observations: tuple[str, ...]
    internal_link_suggestions: tuple[str, ...]
    supporting_sources: tuple[str, ...]
    required_fact_checking: tuple[str, ...]
    schema_opportunities: tuple[str, ...]
    limitations: tuple[str, ...]
    verification_checklist: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "proposed_title": self.proposed_title,
            "target_audience": self.target_audience,
            "audience_confidence": self.audience_confidence,
            "primary_intent": self.primary_intent,
            "primary_keyword": self.primary_keyword,
            "secondary_keywords": list(self.secondary_keywords),
            "related_entities": list(self.related_entities),
            "language": self.language,
            "questions_to_answer": list(self.questions_to_answer),
            "suggested_headings": list(self.suggested_headings),
            "differentiation_angle": self.differentiation_angle,
            "competitor_observations": list(self.competitor_observations),
            "internal_link_suggestions": list(self.internal_link_suggestions),
            "supporting_sources": list(self.supporting_sources),
            "required_fact_checking": list(self.required_fact_checking),
            "schema_opportunities": list(self.schema_opportunities),
            "limitations": list(self.limitations),
            "verification_checklist": list(self.verification_checklist),
        }


def generate_content_brief(
    topic: str,
    *,
    secondary_keywords: list[str] | None = None,
    related_entities: list[str] | None = None,
    target_audience: str | None = None,
    competitor_observations: list[str] | None = None,
    internal_link_suggestions: list[str] | None = None,
    supporting_sources: list[str] | None = None,
    manual_intent: str | None = None,
) -> ContentBrief:
    """Generate a structured, original content brief for ``topic``."""
    norm_topic, _, lang = normalize_keyword(topic)
    intent_res = classify_search_intent(topic, manual_intent=manual_intent)
    sec_kws = tuple(dict.fromkeys(k.strip() for k in (secondary_keywords or []) if k.strip()))
    entities = tuple(dict.fromkeys(e.strip() for e in (related_entities or []) if e.strip()))

    if lang == "ar":
        proposed_title = f"دليل عملي حول {topic.strip()}"
        questions = (
            f"ما هو {topic.strip()} ولماذا يهم؟",
            f"ما هي الخطوات العملية لتطبيق {topic.strip()}؟",
            f"ما هي الأخطاء الشائعة التي يجب تجنبها في {topic.strip()}؟",
        )
        headings = (
            f"مقدمة وتعريف مباشر: {topic.strip()}",
            "المتطلبات والمعايير الأساسية",
            "خطوات التطبيق العملية",
            "الأخطاء الشائعة وكيفية التحقق",
        )
    else:
        proposed_title = f"{topic.strip().title()}: Practical Evidence-Based Guide"
        questions = (
            f"What is {topic.strip()} and who needs it?",
            f"How do you implement or evaluate {topic.strip()} step by step?",
            f"What are the key trade-offs, limitations, and common mistakes?",
        )
        headings = (
            f"Direct Answer & Definition: {topic.strip().title()}",
            "Core Requirements & Evidence",
            "Step-by-Step Implementation or Evaluation",
            "Trade-Offs, Limitations & Verification",
        )

    schema_ops = ["Article", "BreadcrumbList"]
    if intent_res.intent == "commercial_investigation":
        schema_ops.append("Product")
    elif intent_res.intent == "local":
        schema_ops.append("LocalBusiness")

    limitations: list[str] = []
    if not competitor_observations:
        limitations.append("No competitor public content observations supplied; differentiation is structural only.")
    if not supporting_sources:
        limitations.append("No primary supporting sources supplied yet; author must attach authoritative citations before publication.")

    return ContentBrief(
        proposed_title=proposed_title,
        target_audience=target_audience or "Practitioners and decision-makers researching this topic (inferred)",
        audience_confidence="High" if target_audience else "Low",
        primary_intent=intent_res.intent,
        primary_keyword=norm_topic or topic.strip(),
        secondary_keywords=sec_kws,
        related_entities=entities,
        language=detect_query_language(topic),
        questions_to_answer=questions,
        suggested_headings=headings,
        differentiation_angle=(
            "Provide original first-party examples, concrete verification steps, explicit limitations, "
            "and primary-source citations rather than repeating generic summaries."
        ),
        competitor_observations=tuple(competitor_observations or ()),
        internal_link_suggestions=tuple(internal_link_suggestions or ()),
        supporting_sources=tuple(supporting_sources or ()),
        required_fact_checking=(
            "Verify every statistic, date, and official policy claim against primary documentation.",
            "Confirm zero verbatim text copied from competitor pages.",
        ),
        schema_opportunities=tuple(schema_ops),
        limitations=tuple(limitations),
        verification_checklist=(
            "Direct answer appears clearly near the top of the page.",
            "Title, H1, canonical, and meta description align with primary intent.",
            "All claims cite primary sources and specify dates for time-sensitive facts.",
            "Internal links connect to relevant parent/sibling pages.",
        ),
    )
