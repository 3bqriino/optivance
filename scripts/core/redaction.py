"""Reusable credential and secret redaction utilities for Optivance (stdlib only).

Redacts common secret patterns before values reach logs, Markdown reports,
JSON artifacts, error messages, or agent-visible diagnostic output.

KNOWN LIMITATION:
    Regex- and key-name-based redaction is a defense-in-depth control and CANNOT
    guarantee detection of every possible secret (for example, arbitrary
    unlabeled high-entropy strings or custom proprietary token formats).
    Primary protection remains architectural: never log full raw headers,
    store credentials outside the repository, and avoid passing secrets into
    untrusted contexts.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

REDACTED_PLACEHOLDER = "[REDACTED]"

SENSITIVE_HEADER_NAMES: frozenset[str] = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-auth-token",
        "x-csrf-token",
        "x-session-token",
        "api-key",
    }
)

SENSITIVE_QUERY_PARAMS: frozenset[str] = frozenset(
    {
        "key",
        "api_key",
        "apikey",
        "api-key",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "oauth_token",
        "auth",
        "auth_token",
        "secret",
        "client_secret",
        "password",
        "passwd",
        "pwd",
        "session",
        "session_id",
        "sessionid",
        "sid",
        "sig",
        "signature",
        "private_key",
    }
)

SENSITIVE_DICT_KEYS: frozenset[str] = SENSITIVE_HEADER_NAMES | SENSITIVE_QUERY_PARAMS | frozenset(
    {
        "aws_secret_access_key",
        "aws_session_token",
        "bearer_token",
        "credentials",
        "passphrase",
    }
)

# Ordered redaction rules: (category, compiled_pattern, replacement)
_REDACTION_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "private_key_block",
        re.compile(
            r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----"
            r"[\s\S]*?"
            r"-----END (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----"
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        "private_key_header",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----"),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        "authorization_header",
        re.compile(
            r"(?im)^(\s*(?:Proxy-)?Authorization\s*:\s*(?:Bearer|Basic|Token|Digest|AWS4-HMAC-SHA256)\s+)([^\r\n]+)"
        ),
        r"\1[REDACTED]",
    ),
    (
        "bearer_token",
        re.compile(r"(?i)\b(Bearer\s+)([A-Za-z0-9._~+/=-]{8,})"),
        r"\1[REDACTED]",
    ),
    (
        "cookie_header",
        re.compile(r"(?im)^(\s*(?:Set-)?Cookie\s*:\s*)([^\r\n]+)"),
        r"\1[REDACTED]",
    ),
    (
        "url_credentials",
        re.compile(r"(https?://)([^/\s:@]+(?::[^/\s@]*)?)@"),
        r"\1[REDACTED_CREDENTIALS]@",
    ),
    (
        "aws_access_key_id",
        re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        "[REDACTED_AWS_KEY]",
    ),
    (
        "github_token",
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
        "[REDACTED_GITHUB_TOKEN]",
    ),
    (
        "google_api_key",
        re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
        "[REDACTED_GOOGLE_API_KEY]",
    ),
    (
        "sensitive_query_param",
        re.compile(
            r"(?i)([?&](?:"
            + "|".join(re.escape(p) for p in sorted(SENSITIVE_QUERY_PARAMS))
            + r")=)([^&#\s]+)"
        ),
        r"\1[REDACTED]",
    ),
    (
        "key_value_secret",
        re.compile(
            r"(?i)\b((?:api[_-]?key|access[_-]?token|refresh[_-]?token|auth[_-]?token|"
            r"client[_-]?secret|aws[_-]?secret[_-]?access[_-]?key|session[_-]?id|"
            r"password|passwd|secret[_-]?key)\s*[:=]\s*['\"]?)([A-Za-z0-9._~+/=-]{6,})(['\"]?)"
        ),
        r"\1[REDACTED]\3",
    ),
)


@dataclass(frozen=True)
class RedactionResult:
    """Result of applying secret redaction to text."""

    text: str
    redaction_count: int
    matched_categories: tuple[str, ...]


def redact_with_report(text: str) -> RedactionResult:
    """Redact detected secrets from ``text`` and return a structured summary."""
    if not isinstance(text, str) or not text:
        return RedactionResult(text=text if isinstance(text, str) else "", redaction_count=0, matched_categories=())

    current = text
    total_count = 0
    categories: list[str] = []

    for category, pattern, replacement in _REDACTION_RULES:
        current, count = pattern.subn(replacement, current)
        if count > 0:
            total_count += count
            categories.append(category)

    return RedactionResult(
        text=current,
        redaction_count=total_count,
        matched_categories=tuple(categories),
    )


def redact_text(text: str) -> str:
    """Redact detected secrets from ``text`` and return the sanitized string."""
    return redact_with_report(text).text


def redact_url(url: str) -> str:
    """Redact embedded credentials and sensitive query parameters from a URL."""
    if not isinstance(url, str) or not url:
        return ""
    try:
        parts = urlsplit(url)
    except ValueError:
        return redact_text(url)

    netloc = parts.netloc
    if "@" in netloc:
        _, host_part = netloc.rsplit("@", 1)
        netloc = f"[REDACTED_CREDENTIALS]@{host_part}"

    query = parts.query
    if query:
        pairs = parse_qsl(query, keep_blank_values=True)
        redacted_pairs: list[tuple[str, str]] = []
        for k, v in pairs:
            if k.lower() in SENSITIVE_QUERY_PARAMS:
                redacted_pairs.append((k, REDACTED_PLACEHOLDER))
            else:
                redacted_pairs.append((k, redact_text(v)))
        query = urlencode(redacted_pairs, safe="[]")

    rebuilt = urlunsplit((parts.scheme, netloc, parts.path, query, parts.fragment))
    return redact_text(rebuilt)


def redact_headers(
    headers: Mapping[str, str] | Sequence[tuple[str, str]],
) -> list[tuple[str, str]]:
    """Redact sensitive header values while preserving header names for diagnostics."""
    items = list(headers.items()) if isinstance(headers, Mapping) else list(headers)
    sanitized: list[tuple[str, str]] = []
    for k, v in items:
        if k.lower() in SENSITIVE_HEADER_NAMES:
            sanitized.append((k, REDACTED_PLACEHOLDER))
        else:
            sanitized.append((k, redact_text(v)))
    return sanitized


def redact_data(obj: Any) -> Any:
    """Recursively redact secrets in nested dicts, lists, tuples, and strings."""
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, dict):
        result: dict[Any, Any] = {}
        for k, v in obj.items():
            if isinstance(k, str) and k.lower() in SENSITIVE_DICT_KEYS:
                result[k] = REDACTED_PLACEHOLDER
            else:
                result[k] = redact_data(v)
        return result
    if isinstance(obj, list):
        return [redact_data(item) for item in obj]
    if isinstance(obj, tuple):
        return tuple(redact_data(item) for item in obj)
    return obj


class RedactingLogFilter(logging.Filter):
    """Logging filter that redacts secrets from log messages and args."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(redact_data(a) for a in record.args)
            elif isinstance(record.args, dict):
                record.args = redact_data(record.args)
        return True
