"""Codex thin client adapter (SKILL.md + CLI execution)."""

from __future__ import annotations

from adapters.base import AdapterCapabilities, AgentAdapter


class CodexAdapter(AgentAdapter):
    capabilities = AdapterCapabilities(
        client_name="codex",
        display_name="OpenAI Codex",
        supports_skill_md=True,
        supports_cli=True,
        supports_optional_hooks=False,
        supports_optional_mcp=True,
        tier_support=("tier_0", "tier_1", "tier_2"),
        fallback_mode="cli_and_skill_md",
        notes="Thin adapter using SKILL.md and python -m optivance CLI.",
    )
