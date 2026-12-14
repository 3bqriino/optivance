"""Universal Agent Skills adapter (vendor-neutral baseline)."""

from __future__ import annotations

from adapters.base import AdapterCapabilities, AgentAdapter


class UniversalAdapter(AgentAdapter):
    capabilities = AdapterCapabilities(
        client_name="universal",
        display_name="Universal Agent Skills",
        supports_skill_md=True,
        supports_cli=True,
        supports_optional_hooks=False,
        supports_optional_mcp=False,
        tier_support=("tier_0", "tier_1", "tier_2"),
        fallback_mode="skill_md_only_tier_0",
        notes="Baseline portable adapter compatible with any Agent Skills host or CLI.",
    )
