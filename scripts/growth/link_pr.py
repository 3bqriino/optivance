"""Module 6.1 — Ethical Link Building & Digital PR Intelligence (stdlib only).

Safety & epistemic invariants:
- Rejects paid link schemes, PBNs, link farms, irrelevant mass directories,
  automated spam outreach, forced reciprocal schemes, hidden placements, and
  manipulative anchor-text requirements.
- Never presents third-party Domain Authority / Authority Score as a Google ranking factor.
- Reports backlink evidence as ``unavailable`` when no authorized backlink dataset is supplied.
- All outreach drafts remain strictly in ``draft`` state (``auto_send_permitted=False``).
- Imported text is wrapped in Phase 3 ``UntrustedContent`` and redacted via ``redact_text()``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from scripts.core.errors import URLValidationError
from scripts.core.redaction import redact_text, redact_url
from scripts.core.trust_boundaries import TrustLevel, wrap_untrusted_content
from scripts.core.url_safety import classify_ip_address, validate_url_syntax
from scripts.crawler.crawl_site import CrawlResult

DISALLOWED_LINK_SCHEMES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("paid_link_scheme", re.compile(r"\b(buy backlinks?|paid link|sponsored dofollow|link placement fee|pay for link)\b", re.I)),
    ("pbn_network", re.compile(r"\b(pbn|private blog network)\b", re.I)),
    ("link_farm", re.compile(r"\b(link farm|mass directory|automated directory submission|1000 backlinks)\b", re.I)),
    ("automated_spam_outreach", re.compile(r"\b(mass cold email blast|automated spam|scrape and blast)\b", re.I)),
    ("forced_reciprocal_scheme", re.compile(r"\b(link exchange ring|mandatory reciprocal|3-way link swap)\b", re.I)),
    ("hidden_or_deceptive_placement", re.compile(r"\b(hidden link|invisible anchor|injected footer link|cloaked link)\b", re.I)),
    ("manipulative_anchor_requirement", re.compile(r"\b(exact-match money anchor only|guaranteed dofollow anchor)\b", re.I)),
)

VALID_OPPORTUNITY_TYPES: frozenset[str] = frozenset(
    {
        "industry_publication",
        "resource_page",
        "editorial_opportunity",
        "unlinked_brand_mention",
        "broken_link_replacement",
        "competitor_backlink_gap",
        "partnership_association",
        "expert_commentary",
    }
)


@dataclass(frozen=True)
class LinkOpportunity:
    opportunity_id: str
    source_identifier: str
    target_website: str
    opportunity_type: str
    topical_relevance: str  # "High" | "Medium" | "Low"
    evidence: tuple[str, ...]
    evidence_provenance: str
    estimated_effort: str  # "Low" | "Medium" | "High"
    potential_value_estimate: str  # Explicitly labeled estimate
    confidence: str
    risk_indicators: tuple[str, ...]
    ethical_qualified: bool
    recommended_next_action: str
    status: str  # "qualified" | "flagged_rejected" | "needs_review"

    def to_dict(self) -> dict[str, Any]:
        return {
            "opportunity_id": self.opportunity_id,
            "source_identifier": redact_url(self.source_identifier)
            if self.source_identifier.startswith(("http://", "https://"))
            else redact_text(self.source_identifier),
            "target_website": redact_text(self.target_website),
            "opportunity_type": self.opportunity_type,
            "topical_relevance": self.topical_relevance,
            "evidence": [redact_text(e) for e in self.evidence],
            "evidence_provenance": self.evidence_provenance,
            "estimated_effort": self.estimated_effort,
            "potential_value_estimate": self.potential_value_estimate,
            "confidence": self.confidence,
            "risk_indicators": list(self.risk_indicators),
            "ethical_qualified": self.ethical_qualified,
            "recommended_next_action": self.recommended_next_action,
            "status": self.status,
            "disclaimer": (
                "Potential value is a qualitative estimate only. Third-party authority scores "
                "(DA/DR/AS) are NOT Google ranking factors."
            ),
        }


def qualify_link_opportunity(
    raw: dict[str, Any],
    *,
    seq: int = 1,
) -> LinkOpportunity:
    """Qualify a single candidate link opportunity against ethical & spam-policy rules."""
    source_id = str(raw.get("source_url") or raw.get("source_identifier") or "").strip()
    target_site = str(raw.get("target_website") or "").strip()
    opp_type = str(raw.get("opportunity_type") or "editorial_opportunity").strip().lower()
    notes = str(raw.get("notes") or raw.get("description") or "").strip()
    evidence_list = [str(e).strip() for e in (raw.get("evidence") or []) if str(e).strip()]
    provenance = str(raw.get("evidence_provenance") or "user_supplied").strip()

    # Wrap untrusted imported text for prompt-injection telemetry & redaction
    wrapped = wrap_untrusted_content(
        f"{target_site} {notes} {' '.join(evidence_list)}",
        source_url=source_id if source_id.startswith(("http://", "https://")) else "https://untrusted.local/input",
        content_type="text/plain",
        evidence_source="user_export",
        trust_level=TrustLevel.THIRD_PARTY_PROVIDER,
        redact_secrets=True,
    )

    risks: list[str] = []
    if "://" in source_id or source_id.lower().startswith(("javascript:", "data:", "file:")):
        try:
            parsed_src = validate_url_syntax(source_id)
            if parsed_src.is_ip_literal:
                ip_cls = classify_ip_address(parsed_src.hostname)
                if not ip_cls.is_public:
                    risks.append(f"invalid_or_unsafe_url:{ip_cls.reason}")
        except URLValidationError as exc:
            risks.append(f"invalid_or_unsafe_url:{exc.reason}")

    if opp_type not in VALID_OPPORTUNITY_TYPES:
        risks.append(f"unrecognized_opportunity_type:{opp_type}")

    combined_text = f"{notes} {' '.join(evidence_list)}"
    for risk_label, pattern in DISALLOWED_LINK_SCHEMES:
        if pattern.search(combined_text):
            risks.append(risk_label)

    if raw.get("requires_payment") is True or raw.get("is_pbn") is True:
        risks.append("paid_or_pbn_explicitly_flagged")

    if raw.get("claimed_da") is not None or raw.get("authority_score") is not None:
        if not evidence_list:
            risks.append("unverifiable_third_party_authority_claim")

    if wrapped.has_injection_signals:
        risks.append("prompt_injection_signal_in_imported_data")

    if not evidence_list:
        risks.append("missing_supporting_evidence")

    disqualifying = any(
        r
        in {
            "paid_link_scheme",
            "pbn_network",
            "link_farm",
            "automated_spam_outreach",
            "forced_reciprocal_scheme",
            "hidden_or_deceptive_placement",
            "manipulative_anchor_requirement",
            "paid_or_pbn_explicitly_flagged",
        }
        or r.startswith("invalid_or_unsafe_url:")
        for r in risks
    )

    qualified = not disqualifying and bool(evidence_list)
    status = "flagged_rejected" if disqualifying else ("qualified" if qualified else "needs_review")
    confidence = "Medium" if qualified else "Low"

    next_action = (
        "Reject opportunity: violates Google Link Spam policies and Optivance ethical guidelines."
        if disqualifying
        else (
            "Verify editorial fit manually and prepare a personalized human-reviewed outreach draft."
            if qualified
            else "Collect primary supporting evidence before considering outreach."
        )
    )

    return LinkOpportunity(
        opportunity_id=f"LNK-{seq:04d}",
        source_identifier=source_id or "unspecified",
        target_website=target_site or "unspecified",
        opportunity_type=opp_type if opp_type in VALID_OPPORTUNITY_TYPES else "editorial_opportunity",
        topical_relevance=str(raw.get("topical_relevance") or "Medium"),
        evidence=tuple(evidence_list) if evidence_list else ("No primary evidence provided.",),
        evidence_provenance=provenance,
        estimated_effort=str(raw.get("estimated_effort") or "Medium"),
        potential_value_estimate=str(raw.get("potential_value_estimate") or "Estimated editorial referral value (unverified)"),
        confidence=confidence,
        risk_indicators=tuple(dict.fromkeys(risks)),
        ethical_qualified=qualified,
        recommended_next_action=next_action,
        status=status,
    )


def discover_link_opportunities(
    candidates: list[dict[str, Any]] | None = None,
    *,
    backlink_dataset_supplied: bool = False,
) -> dict[str, Any]:
    """Qualify supplied candidate opportunities and report missing backlink providers honestly."""
    items = [qualify_link_opportunity(c, seq=i) for i, c in enumerate(candidates or [], start=1)]
    qualified = [i for i in items if i.ethical_qualified]
    rejected = [i for i in items if i.status == "flagged_rejected"]
    return {
        "backlink_provider_status": "supplied" if backlink_dataset_supplied else "unavailable",
        "total_candidates": len(items),
        "qualified_count": len(qualified),
        "rejected_count": len(rejected),
        "opportunities": [i.to_dict() for i in items],
        "missing_evidence_notice": (
            ""
            if backlink_dataset_supplied
            else "No authorized backlink dataset configured; competitor backlink counts and gap lists are unavailable (never fabricated)."
        ),
    }


@dataclass(frozen=True)
class DigitalPROpportunity:
    pr_id: str
    story_angle: str
    supporting_evidence: tuple[str, ...]
    relevant_audience: str
    publication_categories: tuple[str, ...]
    expert_positioning: str
    editorial_pitch_outline: tuple[str, ...]
    missing_evidence_warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "pr_id": self.pr_id,
            "story_angle": self.story_angle,
            "supporting_evidence": list(self.supporting_evidence),
            "relevant_audience": self.relevant_audience,
            "publication_categories": list(self.publication_categories),
            "expert_positioning": self.expert_positioning,
            "editorial_pitch_outline": list(self.editorial_pitch_outline),
            "missing_evidence_warnings": list(self.missing_evidence_warnings),
        }


def generate_pr_angles(
    *,
    topic: str,
    crawl: CrawlResult | None = None,
    user_research_facts: list[str] | None = None,
    brand_name: str | None = None,
) -> list[DigitalPROpportunity]:
    """Generate evidence-backed Digital PR story angles without fabricating quotes or stats."""
    facts = [redact_text(f.strip()) for f in (user_research_facts or []) if f.strip()]
    warnings: list[str] = []
    if not facts:
        warnings.append(
            "No user-supplied original research or verified dataset provided; attach primary data before pitching journalists."
        )

    site_refs: list[str] = []
    if crawl is not None:
        for url, page in sorted(crawl.pages.items()):
            if page.http_status == 200 and page.extracted and page.extracted.title:
                site_refs.append(f"Observed site resource: {redact_url(url)} ({page.extracted.title[:60]})")
            if len(site_refs) >= 3:
                break

    evidence = tuple(facts + site_refs) if (facts or site_refs) else ("Topic brief supplied by user only.",)
    brand_label = brand_name.strip() if brand_name and brand_name.strip() else "Subject-Matter Expert (brand unspecified)"

    return [
        DigitalPROpportunity(
            pr_id="PR-0001",
            story_angle=f"Evidence-based analysis and practical benchmark insights on {topic.strip()}",
            supporting_evidence=evidence,
            relevant_audience=f"Industry editors, analysts, and practitioners covering {topic.strip()}",
            publication_categories=("Industry trade publications", "Technical practitioner blogs", "Research newsletters"),
            expert_positioning=f"{brand_label} offering verifiable methodology and transparent limitations.",
            editorial_pitch_outline=(
                "1. Concise, transparent reason for reaching out (no fabricated prior relationship).",
                f"2. Core factual finding or practical framework related to {topic.strip()}.",
                "3. Link to public, verifiable supporting resource or methodology.",
                "4. Offer of concise expert commentary on request (zero pressure).",
            ),
            missing_evidence_warnings=tuple(warnings),
        )
    ]


@dataclass(frozen=True)
class OutreachDraft:
    draft_id: str
    opportunity_id: str
    recipient_publication: str
    subject_line: str
    body_draft: str
    evidence_used: tuple[str, ...]
    status: str = "draft"
    human_review_required: bool = True
    auto_send_permitted: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "draft_id": self.draft_id,
            "opportunity_id": self.opportunity_id,
            "recipient_publication": self.recipient_publication,
            "subject_line": self.subject_line,
            "body_draft": self.body_draft,
            "evidence_used": list(self.evidence_used),
            "status": self.status,
            "human_review_required": self.human_review_required,
            "auto_send_permitted": self.auto_send_permitted,
        }


def prepare_outreach_draft(
    opportunity: LinkOpportunity,
    *,
    sender_name: str = "[Your Name]",
    resource_url: str = "[Your Verified Resource URL]",
) -> OutreachDraft:
    """Prepare a human-reviewable, honest outreach draft (refuses disqualified opportunities)."""
    if not opportunity.ethical_qualified:
        raise ValueError(
            f"Cannot prepare outreach draft for disqualified/unverified opportunity {opportunity.opportunity_id} "
            f"(status={opportunity.status}, risks={opportunity.risk_indicators})."
        )

    safe_resource = redact_url(resource_url) if resource_url.startswith(("http://", "https://")) else resource_url
    ev_text = redact_text(opportunity.evidence[0]) if opportunity.evidence else "public resource reference"
    subject = f"Resource note regarding {opportunity.target_website} ({opportunity.opportunity_type.replace('_', ' ')})"
    body = (
        f"Hello Editorial Team at {opportunity.target_website},\n\n"
        f"I am reaching out regarding {opportunity.source_identifier}. "
        f"Based on our review ({ev_text}), we published a factual reference that may be useful "
        f"for your readers: {safe_resource}.\n\n"
        "There is no obligation—please review only if it adds clear value for your audience.\n\n"
        f"Best regards,\n{sender_name}\n"
    )
    return OutreachDraft(
        draft_id=f"OUT-{opportunity.opportunity_id.split('-')[-1]}",
        opportunity_id=opportunity.opportunity_id,
        recipient_publication=opportunity.target_website,
        subject_line=subject,
        body_draft=redact_text(body),
        evidence_used=opportunity.evidence,
        status="draft",
        human_review_required=True,
        auto_send_permitted=False,
    )
