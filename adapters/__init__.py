"""Thin portable AI agent adapters for Optivance (universal, claude, codex, antigravity)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from adapters.antigravity.adapter import AntigravityAdapter
from adapters.base import (
    AdapterCapabilities,
    AdapterDispatch,
    AdapterValidationResult,
    AgentAdapter,
    validate_adapter,
)
from adapters.claude.adapter import ClaudeAdapter
from adapters.codex.adapter import CodexAdapter
from adapters.universal.adapter import UniversalAdapter

_ADAPTER_CLASSES: dict[str, type[AgentAdapter]] = {
    "universal": UniversalAdapter,
    "claude": ClaudeAdapter,
    "codex": CodexAdapter,
    "antigravity": AntigravityAdapter,
}


def list_adapters() -> list[str]:
    return sorted(_ADAPTER_CLASSES.keys())


def get_adapter(name: str, *, hooks_enabled: bool = False) -> AgentAdapter:
    key = (name or "").strip().lower()
    cls = _ADAPTER_CLASSES.get(key)
    if cls is None:
        raise KeyError(f"Unknown adapter '{name}'. Available: {list_adapters()}")
    return cls(hooks_enabled=hooks_enabled)


def validate_all_adapters(repo_root: Path | str | None = None) -> dict[str, Any]:
    results = [
        validate_adapter(get_adapter(name), repo_root=repo_root).to_dict()
        for name in list_adapters()
    ]
    all_passed = all(r["status"] == "passed" for r in results)
    return {
        "status": "passed" if all_passed else "failed",
        "validation_type": "local_contract_verification",
        "live_external_hosts_tested": False,
        "adapters": results,
    }


__all__ = [
    "AdapterCapabilities",
    "AdapterDispatch",
    "AdapterValidationResult",
    "AgentAdapter",
    "AntigravityAdapter",
    "ClaudeAdapter",
    "CodexAdapter",
    "UniversalAdapter",
    "get_adapter",
    "list_adapters",
    "validate_adapter",
    "validate_all_adapters",
]
