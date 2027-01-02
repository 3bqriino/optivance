"""Consistent error types and deterministic stderr reporting for Optivance."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO


class OptivanceError(Exception):
    """Base exception for all Optivance foundation errors."""

    error_code: str = "OPTIVANCE_ERROR"
    exit_code: int = 1

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict[str, Any] | None = None,
        exit_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.error_code = code
        if exit_code is not None:
            self.exit_code = exit_code
        self.details: dict[str, Any] = details or {}

    def to_dict(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable error payload."""
        payload: dict[str, Any] = {
            "error": {
                "code": self.error_code,
                "message": self.message,
            }
        }
        if self.details:
            payload["error"]["details"] = self.details
        return payload


class SerializationError(OptivanceError):
    """Raised when JSON parsing or deterministic serialization fails."""

    error_code = "SERIALIZATION_ERROR"
    exit_code = 2


class SchemaVersionError(OptivanceError):
    """Raised when a contract payload has a missing or incompatible schema_version."""

    error_code = "SCHEMA_VERSION_ERROR"
    exit_code = 3


class ContractValidationError(OptivanceError):
    """Raised when a payload violates runtime structural or semantic invariants."""

    error_code = "CONTRACT_VALIDATION_ERROR"
    exit_code = 4

    def __init__(
        self,
        message: str,
        *,
        contract_name: str,
        violations: list[str],
    ) -> None:
        self.contract_name = contract_name
        self.violations = list(violations)
        super().__init__(
            message,
            details={
                "contract": contract_name,
                "violations": self.violations,
            },
        )


class SchemaUnavailableError(OptivanceError):
    """Raised when optional Draft 2020-12 validation is required but jsonschema is missing."""

    error_code = "SCHEMA_VALIDATOR_UNAVAILABLE"
    exit_code = 5


class SecurityError(OptivanceError):
    """Base exception for Optivance security policy violations."""

    error_code = "SECURITY_ERROR"
    exit_code = 10


class URLValidationError(SecurityError):
    """Raised when a URL or resolved network destination fails SSRF/safety validation."""

    error_code = "URL_VALIDATION_ERROR"
    exit_code = 11

    def __init__(
        self,
        message: str,
        *,
        reason: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.reason = reason
        merged = dict(details or {})
        merged["reason"] = reason
        super().__init__(message, details=merged)


class HttpClientError(OptivanceError):
    """Base exception for bounded Tier 1 HTTP client failures."""

    error_code = "HTTP_CLIENT_ERROR"
    exit_code = 12

    def __init__(
        self,
        message: str,
        *,
        reason: str = "http_error",
        details: dict[str, Any] | None = None,
    ) -> None:
        self.reason = reason
        merged = dict(details or {})
        merged["reason"] = reason
        super().__init__(message, details=merged)


class SiteNotReadError(OptivanceError):
    """Raised when a crawl could not read a single page, so nothing can be scored or reported."""

    def __init__(self, site: str, reason: str) -> None:
        self.reason = reason
        super().__init__(
            f"Could not read any page of {site} ({reason}). No score was calculated. "
            "Check the address and that the site is online and lets crawlers in, then run it again.",
            code="SITE_NOT_READ",
            details={"reason": reason},
        )


class BudgetExceededError(OptivanceError):
    """Raised when a request, host, byte, redirect, or time budget is exceeded."""

    error_code = "BUDGET_EXCEEDED"
    exit_code = 13

    def __init__(
        self,
        message: str,
        *,
        budget_type: str,
        limit: int | float,
        current: int | float,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.budget_type = budget_type
        self.limit = limit
        self.current = current
        merged = dict(details or {})
        merged.update(
            {
                "budget_type": budget_type,
                "limit": limit,
                "current": current,
            }
        )
        super().__init__(message, details=merged)


class AuditGateError(SecurityError):
    """Raised when a finding or action plan fails the independent audit gate."""

    error_code = "AUDIT_GATE_REJECTED"
    exit_code = 14

    def __init__(
        self,
        message: str,
        *,
        violations: list[str],
        details: dict[str, Any] | None = None,
    ) -> None:
        self.violations = list(violations)
        merged = dict(details or {})
        merged["violations"] = self.violations
        super().__init__(message, details=merged)


def emit_error(error: OptivanceError, *, stream: TextIO = sys.stderr) -> None:
    """Write a deterministic JSON error envelope to stderr (stdout remains clean)."""
    rendered = json.dumps(
        error.to_dict(),
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )
    stream.write(rendered + "\n")
    stream.flush()
