"""Antigravity thin client adapter (SKILL.md + optional hooks/MCP bridge)."""

from __future__ import annotations

from adapters.base import AdapterCapabilities, AgentAdapter


class AntigravityAdapter(AgentAdapter):
    capabilities = AdapterCapabilities(
        client_name="antigravity",
        display_name="Google Antigravity",
        supports_skill_md=True,
        supports_cli=True,
        supports_optional_hooks=True,
        supports_optional_mcp=True,
        tier_support=("tier_0", "tier_1", "tier_2"),
        fallback_mode="cli_and_skill_md",
        notes="Thin adapter using SKILL.md, optional hooks, and python -m optivance CLI.",
    )
