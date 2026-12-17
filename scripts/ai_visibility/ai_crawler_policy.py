"""AI and Search crawler policy analysis using Phase 4 clean-room RFC 9309 parser (stdlib only).

Distinguishes search crawlers, AI training crawlers, AI search/retrieval crawlers,
and unknown bots; explains trade-offs and explicitly notes robots.txt is an
advisory protocol, NOT authentication or guaranteed enforcement.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from scripts.discovery.robots_parser import RobotsTxtParser

# Maintained crawler identity reference (last verified 2026-12-13).
# Format: token -> (category, operator, purpose_and_tradeoff, official_doc_url)
DOCUMENTED_CRAWLERS: dict[str, tuple[str, str, str, str]] = {
    "Googlebot": (
        "search_crawler",
        "Google",
        "Primary Google Search indexing crawler; blocking removes pages from Google Search.",
        "https://developers.google.com/search/docs/crawling-indexing/overview-google-crawlers",
    ),
    "Bingbot": (
        "search_crawler",
        "Microsoft",
        "Primary Bing Search crawler; blocking affects Bing Search and Bing-grounded AI answers.",
        "https://www.bing.com/webmasters/help/which-crawlers-does-bing-use-8c184ec0",
    ),
    "Google-Extended": (
        "ai_training_crawler",
        "Google",
        "Controls Gemini / Vertex AI training usage without blocking Google Search indexing.",
        "https://developers.google.com/search/docs/crawling-indexing/overview-google-crawlers",
    ),
    "GPTBot": (
        "ai_training_crawler",
        "OpenAI",
        "OpenAI model training crawler; blocking opts out of OpenAI training while keeping OAI-SearchBot independent.",
        "https://platform.openai.com/docs/bots",
    ),
    "OAI-SearchBot": (
        "ai_search_retrieval_crawler",
        "OpenAI",
        "OpenAI search/citation retrieval crawler; blocking reduces link visibility in ChatGPT search.",
        "https://platform.openai.com/docs/bots",
    ),
    "ChatGPT-User": (
        "ai_user_triggered_crawler",
        "OpenAI",
        "User-triggered live browsing in ChatGPT; blocking prevents on-demand page retrieval.",
        "https://platform.openai.com/docs/bots",
    ),
    "ClaudeBot": (
        "ai_training_crawler",
        "Anthropic",
        "Anthropic training crawler; blocking opts out of model training crawls.",
        "https://support.anthropic.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler",
    ),
    "PerplexityBot": (
        "ai_search_retrieval_crawler",
        "Perplexity",
        "Perplexity search index & citation retrieval crawler; blocking reduces citation visibility in Perplexity.",
        "https://docs.perplexity.ai/guides/bots",
    ),
    "Claude-SearchBot": (
        "ai_search_retrieval_crawler",
        "Anthropic",
        "Anthropic search crawler used to improve answer quality in Claude search; blocking can reduce Claude citations.",
        "https://support.anthropic.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler",
    ),
    "Claude-User": (
        "ai_user_triggered_crawler",
        "Anthropic",
        "Fetches pages when a Claude user asks; blocking prevents on-demand retrieval in Claude.",
        "https://support.anthropic.com/en/articles/8896518-does-anthropic-crawl-data-from-the-web-and-how-can-site-owners-block-the-crawler",
    ),
    "Perplexity-User": (
        "ai_user_triggered_crawler",
        "Perplexity",
        "User-triggered retrieval in Perplexity answers.",
        "https://docs.perplexity.ai/guides/bots",
    ),
    "CCBot": (
        "ai_training_crawler",
        "Common Crawl",
        "Open web archive frequently used in LLM pretraining corpora.",
        "https://commoncrawl.org/ccbot",
    ),
}


@dataclass(frozen=True)
class CrawlerPolicyEntry:
    user_agent: str
    category: str  # "search_crawler" | "ai_training_crawler" | "ai_search_retrieval_crawler" | "unknown_bot"
    operator: str
    root_allowed: bool
    matched_group: str | None
    matched_rule: str | None
    tradeoff_note: str
    reference_url: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_agent": self.user_agent,
            "category": self.category,
            "operator": self.operator,
            "root_allowed": self.root_allowed,
            "matched_group": self.matched_group,
            "matched_rule": self.matched_rule,
            "tradeoff_note": self.tradeoff_note,
            "reference_url": self.reference_url,
        }


@dataclass(frozen=True)
class AICrawlerPolicyReport:
    robots_fetch_status: str
    entries: tuple[CrawlerPolicyEntry, ...]
    advisory_notice: str = (
        "robots.txt (RFC 9309) is a voluntary crawler-signaling protocol, NOT authentication "
        "or guaranteed access enforcement. Blocking training crawlers vs. search/retrieval "
        "crawlers carries distinct visibility trade-offs."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "robots_fetch_status": self.robots_fetch_status,
            "entries": [e.to_dict() for e in self.entries],
            "advisory_notice": self.advisory_notice,
        }


def analyze_ai_crawler_policy(
    robots_parser: RobotsTxtParser,
    *,
    sample_path: str = "/",
    extra_user_agents: list[str] | None = None,
) -> AICrawlerPolicyReport:
    """Evaluate documented search and AI crawler permissions against parsed RFC 9309 robots.txt."""
    entries: list[CrawlerPolicyEntry] = []
    for ua, (category, operator, note, ref_url) in DOCUMENTED_CRAWLERS.items():
        ev = robots_parser.can_fetch(sample_path, user_agent=ua)
        entries.append(
            CrawlerPolicyEntry(
                user_agent=ua,
                category=category,
                operator=operator,
                root_allowed=ev.allowed,
                matched_group=ev.matched_group,
                matched_rule=ev.matched_rule,
                tradeoff_note=note,
                reference_url=ref_url,
            )
        )

    for extra in extra_user_agents or []:
        clean = extra.strip()
        if not clean or clean in DOCUMENTED_CRAWLERS:
            continue
        ev = robots_parser.can_fetch(sample_path, user_agent=clean)
        entries.append(
            CrawlerPolicyEntry(
                user_agent=clean,
                category="unknown_bot",
                operator="unknown",
                root_allowed=ev.allowed,
                matched_group=ev.matched_group,
                matched_rule=ev.matched_rule,
                tradeoff_note="Unclassified/unverified bot token; verify operator documentation before applying policy.",
                reference_url="",
            )
        )

    return AICrawlerPolicyReport(
        robots_fetch_status=robots_parser.fetch_status,
        entries=tuple(entries),
    )
