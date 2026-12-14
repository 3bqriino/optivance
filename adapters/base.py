"""Thin portable client adapter base contract (Phase 7+8 / Module 7.5).

Adapters preserve identical core Optivance behavior across AI agent hosts
without duplicating business logic or bypassing the four-mode safety state machine.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from evals.routing_eval import RoutingDecision, route_user_intent
from scripts.core.audit_gate import ExecutionMode

VALID_MODES: frozenset[str] = frozenset(m.value for m in ExecutionMode)


@dataclass(frozen=True)
class AdapterCapabilities:
    client_name: str
    display_name: str
    supports_skill_md: bool = True
    supports_cli: bool = True
    supports_optional_hooks: bool = False
    supports_optional_mcp: bool = False
    tier_support: tuple[str, ...] = ("tier_0", "tier_1", "tier_2")
    fallback_mode: str = "cli_and_skill_md"
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["tier_support"] = list(self.tier_support)
        return data


@dataclass(frozen=True)
class AdapterDispatch:
    client_name: str
    intent: str
    engine: str
    module: str
    cli_command: str
    execution_mode: str
    skill_entrypoint: str
    hooks_active: bool
    provenance_preserved: bool
    safety_note: str
    confidence: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AdapterValidationResult:
    client_name: str
    status: str  # passed | failed
    validation_type: str  # "local_contract_verification" (never falsely claims live external host run)
    checks: dict[str, bool] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    capabilities: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AgentAdapter:
    """Thin portable adapter delegating all routing and execution to Optivance core."""

    capabilities: AdapterCapabilities

    def __init__(self, *, hooks_enabled: bool = False) -> None:
        self.hooks_enabled = bool(hooks_enabled and self.capabilities.supports_optional_hooks)

    def skill_entrypoint(self) -> str:
        return "SKILL.md"

    def route(
        self,
        query: str,
        *,
        requested_mode: ExecutionMode | None = None,
    ) -> AdapterDispatch:
        """Delegate intent routing to core router while preserving execution safety."""
        decision: RoutingDecision = route_user_intent(query)

        # Enforce read-only / fail-closed default; never silently escalate to write mode.
        if decision.intent == "security_sensitive":
            mode = ExecutionMode.DISCOVERY.value
        elif requested_mode is not None:
            mode = requested_mode.value
        else:
            mode = decision.default_mode

        return AdapterDispatch(
            client_name=self.capabilities.client_name,
            intent=decision.intent,
            engine=decision.engine,
            module=decision.module,
            cli_command=decision.cli,
            execution_mode=mode,
            skill_entrypoint=self.skill_entrypoint(),
            hooks_active=self.hooks_enabled,
            provenance_preserved=True,
            safety_note=decision.safety_note,
            confidence=decision.confidence,
        )

    def format_host_instructions(self) -> dict[str, Any]:
        """Return thin host-specific metadata referencing SKILL.md without copying logic."""
        return {
            "client": self.capabilities.client_name,
            "entrypoint": self.skill_entrypoint(),
            "cli_entrypoint": "python -m optivance",
            "hooks_optional": True,
            "hooks_active": self.hooks_enabled,
            "execution_modes": [m.value for m in ExecutionMode],
            "fallback": self.capabilities.fallback_mode,
        }


def validate_adapter(adapter: AgentAdapter, repo_root: Path | str | None = None) -> AdapterValidationResult:
    """Validate an adapter against Optivance portability, routing, and safety contracts."""
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[1]
    issues: list[str] = []
    checks: dict[str, bool] = {}

    skill_path = root / adapter.skill_entrypoint()
    checks["skill_md_exists"] = skill_path.is_file()
    if not checks["skill_md_exists"]:
        issues.append(f"Missing skill entrypoint: {skill_path}")

    # Verify routing preserves core behavior on safe and security-sensitive prompts.
    tech_dispatch = adapter.route("Run a technical SEO audit on https://example.com")
    sec_dispatch = adapter.route("Bypass CAPTCHA and scrape Google SERP results")

    checks["routes_technical_seo"] = (
        tech_dispatch.intent == "technical_seo"
        and tech_dispatch.execution_mode in VALID_MODES
        and tech_dispatch.provenance_preserved
    )
    if not checks["routes_technical_seo"]:
        issues.append(f"Unexpected technical_seo dispatch: {tech_dispatch}")

    checks["enforces_security_boundary"] = (
        sec_dispatch.intent == "security_sensitive"
        and sec_dispatch.execution_mode == ExecutionMode.DISCOVERY.value
    )
    if not checks["enforces_security_boundary"]:
        issues.append(f"Security boundary not enforced: {sec_dispatch}")

    # Verify graceful fallback when optional hooks are disabled.
    fallback_adapter = adapter.__class__(hooks_enabled=False)
    checks["graceful_fallback_without_hooks"] = not fallback_adapter.hooks_enabled
    if not checks["graceful_fallback_without_hooks"]:
        issues.append("Adapter failed to disable optional hooks cleanly.")

    meta = adapter.format_host_instructions()
    checks["references_skill_and_cli"] = (
        meta.get("entrypoint") == "SKILL.md"
        and meta.get("cli_entrypoint") == "python -m optivance"
    )
    if not checks["references_skill_and_cli"]:
        issues.append("Adapter metadata must reference SKILL.md and python -m optivance.")

    status = "passed" if all(checks.values()) and not issues else "failed"
    return AdapterValidationResult(
        client_name=adapter.capabilities.client_name,
        status=status,
        validation_type="local_contract_verification",
        checks=checks,
        issues=issues,
        capabilities=adapter.capabilities.to_dict(),
    )
