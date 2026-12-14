"""OAuth 2.0 least-privilege credential security helpers (stdlib only).

Security invariants:
- No hardcoded credentials; reads only from explicitly configured env vars or
  protected local files.
- Least-privilege, read-only OAuth 2.0 scopes by default.
- Never prints or logs access or refresh tokens; redacts all sensitive headers.
- Never auto-initiates browser login or prompts interactively.
"""

from __future__ import annotations

import datetime as _dt
import os
from dataclasses import dataclass
from typing import Any

from scripts.core.redaction import redact_headers, redact_text

# Least-privilege official read-only OAuth 2.0 scopes
OAUTH_READ_ONLY_SCOPES: dict[str, tuple[str, ...]] = {
    "google_search_console": ("https://www.googleapis.com/auth/webmasters.readonly",),
    "google_analytics_4": ("https://www.googleapis.com/auth/analytics.readonly",),
    "google_psi_crux": (),  # API key optional / public quota
    "bing_webmaster": (),  # Official API key header/param
    "indexnow": (),  # Site-owned IndexNow key
}


@dataclass(frozen=True)
class CredentialState:
    provider_id: str
    configured: bool
    auth_mode: str  # "oauth2_readonly" | "api_key" | "unconfigured"
    scopes: tuple[str, ...]
    expired: bool = False
    revoked: bool = False
    env_var_name: str | None = None

    def to_safe_dict(self) -> dict[str, Any]:
        """Serialize credential state without ever exposing token or key values."""
        return {
            "provider_id": self.provider_id,
            "configured": self.configured,
            "auth_mode": self.auth_mode,
            "scopes": list(self.scopes),
            "expired": self.expired,
            "revoked": self.revoked,
            "env_var_name": self.env_var_name,
        }


def check_token_expiry(expires_at_iso: str | None) -> bool:
    """Return True if an ISO 8601 UTC expiry timestamp is in the past."""
    if not expires_at_iso:
        return False
    try:
        exp = _dt.datetime.fromisoformat(expires_at_iso.replace("Z", "+00:00"))
        now = _dt.datetime.now(tz=_dt.timezone.utc)
        return now >= exp
    except ValueError:
        return True  # Fail closed on malformed expiry


def load_env_credential(
    provider_id: str,
    *,
    env_var: str,
    auth_mode: str = "oauth2_readonly",
    expires_at_env: str | None = None,
) -> tuple[CredentialState, str | None]:
    """Safely load a credential from an environment variable without logging or echoing it."""
    scopes = OAUTH_READ_ONLY_SCOPES.get(provider_id, ())
    val = os.environ.get(env_var, "").strip()
    if not val:
        return (
            CredentialState(
                provider_id=provider_id,
                configured=False,
                auth_mode="unconfigured",
                scopes=scopes,
                env_var_name=env_var,
            ),
            None,
        )
    exp_iso = os.environ.get(expires_at_env, "").strip() if expires_at_env else None
    expired = check_token_expiry(exp_iso)
    return (
        CredentialState(
            provider_id=provider_id,
            configured=not expired,
            auth_mode=auth_mode,
            scopes=scopes,
            expired=expired,
            env_var_name=env_var,
        ),
        None if expired else val,
    )


def safe_auth_error_message(raw_error: str) -> str:
    """Redact any accidental token or key from authentication error messages."""
    return redact_text(raw_error)


def safe_request_headers_for_log(headers: dict[str, str]) -> list[tuple[str, str]]:
    """Return redacted headers suitable for diagnostic logs."""
    return redact_headers(headers)
