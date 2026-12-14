"""Module 6.2 — Organic Distribution & Content Repurposing Intelligence (stdlib only).

Preserves original meaning, source evidence, language, and Arabic dialect register
(never silently converting Egyptian/regional Arabic into generic MSA, and never
auto-publishing).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from scripts.content.multilingual_content import detect_page_language_with_uncertainty
from scripts.core.redaction import redact_text, redact_url
from scripts.core.trust_boundaries import TrustLevel, wrap_untrusted_content

REPURPOSE_FORMATS: frozenset[str] = frozenset(
    {
        "article_to_social",
        "article_to_short_video",
        "article_to_newsletter",
        "article_to_carousel",
        "article_to_faq",
        "article_to_podcast",
        "report_to_executive_summary",
        "transcript_to_article",
    }
)

CONTENT_LIFECYCLE_STATES: tuple[str, ...] = (
    "draft",
    "ready_for_review",
    "approved",
    "published",
    "repurposed",
    "archived",
)

_ALLOWED_LIFECYCLE_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"ready_for_review", "archived"}),
    "ready_for_review": frozenset({"approved", "draft", "archived"}),
    "approved": frozenset({"published", "draft", "archived"}),
    "published": frozenset({"repurposed", "archived"}),
    "repurposed": frozenset({"archived"}),
    "archived": frozenset(),
}


@dataclass(frozen=True)
class RepurposedAsset:
    asset_id: str
    original_content_ref: str
    target_format: str
    target_audience: str
    language: str
    dialect_preserved: bool
    main_message: str
    content_outline: tuple[str, ...]
    source_references: tuple[str, ...]
    suggested_publication_sequence: int
    editorial_review_required: bool = True
    lifecycle_state: str = "draft"
    auto_publish_permitted: bool = False
    security_warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "original_content_ref": redact_url(self.original_content_ref)
            if self.original_content_ref.startswith(("http://", "https://"))
            else self.original_content_ref,
            "target_format": self.target_format,
            "target_audience": self.target_audience,
            "language": self.language,
            "dialect_preserved": self.dialect_preserved,
            "main_message": self.main_message,
            "content_outline": list(self.content_outline),
            "source_references": list(self.source_references),
            "suggested_publication_sequence": self.suggested_publication_sequence,
            "editorial_review_required": self.editorial_review_required,
            "lifecycle_state": self.lifecycle_state,
            "auto_publish_permitted": self.auto_publish_permitted,
            "security_warnings": list(self.security_warnings),
        }


def repurpose_content(
    *,
    original_content_ref: str,
    title: str,
    body_text: str,
    target_format: str,
    target_audience: str = "Target organic audience",
    source_references: list[str] | None = None,
    preserved_proper_nouns: list[str] | None = None,
    sequence_index: int = 1,
) -> RepurposedAsset:
    """Create a structured derivative content outline preserving source meaning, language, and dialect."""
    fmt = target_format.strip().lower()
    if fmt not in REPURPOSE_FORMATS:
        raise ValueError(f"Unsupported target_format {target_format!r}; expected one of {sorted(REPURPOSE_FORMATS)}.")

    wrapped = wrap_untrusted_content(
        f"{title}\n{body_text}",
        source_url=original_content_ref if original_content_ref.startswith(("http://", "https://")) else "https://untrusted.local/content",
        content_type="text/plain",
        evidence_source="user_export",
        trust_level=TrustLevel.EXTERNAL_WEBPAGE,
        redact_secrets=True,
    )
    det = detect_page_language_with_uncertainty(f"{title} {body_text}")
    lang = det["detected_language"]
    dialect_present = bool(det["dialect_markers_present"])

    clean_title = redact_text(title.strip())
    sentences = [s.strip() for s in wrapped.content.replace("\n", ". ").split(".") if len(s.strip()) >= 12]
    main_msg = sentences[0][:200] if sentences else clean_title

    noun_note = (
        f"Preserve exact brand/proper nouns unchanged: {', '.join(preserved_proper_nouns)}."
        if preserved_proper_nouns
        else "Preserve all original brand, product, and proper noun spellings unchanged."
    )
    register_note = (
        "Preserve original Arabic dialect register without silently converting to generic Modern Standard Arabic."
        if dialect_present
        else f"Maintain original language ({lang}) and editorial tone."
    )

    format_outlines: dict[str, tuple[str, ...]] = {
        "article_to_social": (
            f"Hook: {clean_title}",
            f"Core takeaway: {main_msg}",
            "Link back to original canonical article with clear context.",
            register_note,
            noun_note,
        ),
        "article_to_short_video": (
            f"0-5s Hook: {clean_title}",
            f"5-35s Key Evidence: {main_msg}",
            "35-55s Practical takeaway & link to full source.",
            register_note,
        ),
        "article_to_newsletter": (
            f"Subject concept: {clean_title}",
            f"Executive summary: {main_msg}",
            "Key takeaways + canonical link for full details.",
            register_note,
        ),
        "article_to_carousel": (
            f"Slide 1 (Cover): {clean_title}",
            f"Slide 2-4 (Core points): {main_msg}",
            "Final Slide: Source attribution & next step.",
            register_note,
        ),
        "article_to_faq": (
            f"Q: What is the core takeaway of {clean_title}?",
            f"A: {main_msg}",
            "Editorial check: verify every Q&A is backed by the original source.",
        ),
        "article_to_podcast": (
            f"Episode talking point: {clean_title}",
            f"Evidence anchor: {main_msg}",
            "Discussion prompt & limitations note.",
        ),
        "report_to_executive_summary": (
            f"Report title: {clean_title}",
            f"Key verified finding: {main_msg}",
            "Explicit scope, limitations, and primary source link.",
        ),
        "transcript_to_article": (
            f"H1 Draft: {clean_title}",
            f"Opening summary: {main_msg}",
            "Structured H2 sections derived from verified transcript points (editorial fact-check required).",
        ),
    }

    refs = list(source_references or [])
    if original_content_ref not in refs:
        refs.insert(0, original_content_ref)

    sec_warnings = (
        tuple(f"prompt_injection_signal:{sig}" for sig in wrapped.injection_signals)
        if wrapped.has_injection_signals
        else ()
    )

    return RepurposedAsset(
        asset_id=f"REP-{sequence_index:04d}",
        original_content_ref=original_content_ref,
        target_format=fmt,
        target_audience=target_audience,
        language=lang,
        dialect_preserved=True,
        main_message=main_msg,
        content_outline=format_outlines[fmt],
        source_references=tuple(refs),
        suggested_publication_sequence=sequence_index,
        editorial_review_required=True,
        lifecycle_state="draft",
        auto_publish_permitted=False,
        security_warnings=sec_warnings,
    )


@dataclass(frozen=True)
class DistributionPlan:
    plan_id: str
    original_content_ref: str
    recommended_channels: tuple[dict[str, Any], ...]
    publication_sequence: tuple[str, ...]
    resource_constraints_applied: tuple[str, ...]
    auto_publish_permitted: bool = False
    disclaimer: str = (
        "Channel recommendations are qualitative based on format and audience fit. "
        "Zero view, click, or conversion guarantees are implied."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "original_content_ref": redact_url(self.original_content_ref)
            if self.original_content_ref.startswith(("http://", "https://"))
            else self.original_content_ref,
            "recommended_channels": list(self.recommended_channels),
            "publication_sequence": list(self.publication_sequence),
            "resource_constraints_applied": list(self.resource_constraints_applied),
            "auto_publish_permitted": self.auto_publish_permitted,
            "disclaimer": self.disclaimer,
        }


def plan_distribution(
    *,
    original_content_ref: str,
    assets: list[RepurposedAsset],
    allowed_channels: list[str] | None = None,
    resource_level: str = "lean",  # "lean" | "moderate" | "full"
) -> DistributionPlan:
    """Build a channel distribution sequence without fabricating reach or click forecasts."""
    channel_map = {
        "article_to_social": ("LinkedIn / X organic post", "High format fit for concise takeaways"),
        "article_to_short_video": ("YouTube Shorts / Reels", "Requires video production capacity"),
        "article_to_newsletter": ("Owned email newsletter", "Direct owned audience distribution"),
        "article_to_carousel": ("LinkedIn / Instagram carousel", "Visual step-by-step summary"),
        "article_to_faq": ("On-site FAQ / Knowledge base", "Supports user clarity on owned site"),
        "article_to_podcast": ("Podcast / audio briefing", "High authority format when host channel exists"),
        "report_to_executive_summary": ("Executive PDF / LinkedIn article", "Decision-maker summary"),
        "transcript_to_article": ("Owned website blog / resource hub", "Canonical evergreen search asset"),
    }
    allowed_set = {c.strip().lower() for c in (allowed_channels or []) if c.strip()}
    constraints = [f"resource_level={resource_level}"]
    if allowed_set:
        constraints.append(f"restricted_to_channels={sorted(allowed_set)}")

    recs: list[dict[str, Any]] = []
    seq_list: list[str] = ["1. Publish & verify canonical original asset on owned website."]
    for idx, asset in enumerate(assets, start=2):
        ch_name, rationale = channel_map.get(asset.target_format, ("Owned channel", "General fit"))
        if allowed_set and not any(tok in ch_name.lower() for tok in allowed_set):
            continue
        recs.append(
            {
                "asset_id": asset.asset_id,
                "channel": ch_name,
                "format": asset.target_format,
                "rationale": rationale,
                "editorial_review_required": True,
            }
        )
        seq_list.append(f"{idx}. Review and publish {asset.asset_id} ({asset.target_format}) -> {ch_name}.")

    return DistributionPlan(
        plan_id="DIST-0001",
        original_content_ref=original_content_ref,
        recommended_channels=tuple(recs),
        publication_sequence=tuple(seq_list),
        resource_constraints_applied=tuple(constraints),
        auto_publish_permitted=False,
    )


@dataclass(frozen=True)
class ContentLifecycleRecord:
    content_id: str
    original_content_ref: str
    state: str
    history: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "content_id": self.content_id,
            "original_content_ref": self.original_content_ref,
            "state": self.state,
            "history": list(self.history),
        }


def transition_content_lifecycle(record: ContentLifecycleRecord, new_state: str) -> ContentLifecycleRecord:
    """Deterministically enforce valid content lifecycle state transitions."""
    target = new_state.strip().lower()
    if target not in CONTENT_LIFECYCLE_STATES:
        raise ValueError(f"Invalid lifecycle state {new_state!r}; expected one of {CONTENT_LIFECYCLE_STATES}.")
    allowed = _ALLOWED_LIFECYCLE_TRANSITIONS.get(record.state, frozenset())
    if target not in allowed:
        raise ValueError(
            f"Invalid lifecycle transition '{record.state}' -> '{target}' (allowed: {sorted(allowed)})."
        )
    return ContentLifecycleRecord(
        content_id=record.content_id,
        original_content_ref=record.original_content_ref,
        state=target,
        history=(*record.history, f"{record.state}->{target}"),
    )
