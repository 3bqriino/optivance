"""Claude thin client adapter (SKILL.md + optional hooks with graceful fallback)."""

from __future__ import annotations

from adapters.base import AdapterCapabilities, AgentAdapter


class ClaudeAdapter(AgentAdapter):
    capabilities = AdapterCapabilities(
        client_name="claude",
        display_name="Claude / Claude Code",
        supports_skill_md=True,
        supports_cli=True,
        supports_optional_hooks=True,
        supports_optional_mcp=True,
        tier_support=("tier_0", "tier_1", "tier_2"),
        fallback_mode="cli_and_skill_md",
        notes="Thin adapter using SKILL.md and optional Claude hooks; degrades cleanly to CLI/Tier 0.",
    )
