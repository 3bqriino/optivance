"""Clean-room RFC 9309 Robots Exclusion Protocol parser (ADR-003, stdlib only).

Does NOT use ``urllib.robotparser``. Implements RFC 9309:
- Case-insensitive product-token matching; most-specific matching group wins;
  adjacent ``User-agent`` lines share rules; ``*`` wildcard fallback (§2.2.1).
- Longest matching path rule wins; on equal length, ``Allow`` wins over
  ``Disallow`` (§2.2.2).
- ``*`` wildcard (0+ chars) and trailing ``$`` end-anchor (§2.2.3).
- Percent-encoding normalization for RFC 3986 unreserved characters while
  preserving reserved percent-encodings (e.g. ``%2F``) in uppercase.
- Global ``Sitemap`` directive collection across all groups.
- Non-standard ``Crawl-delay`` captured as advisory metadata only; unsupported
  directives ignored cleanly.
- 500 KiB parsing ceiling with explicit truncation metadata (§2.5).
- HTTP semantics: 2xx parse rules, 4xx allow all (§2.3.1.3), 5xx / timeout /
  network error / >5 redirects / redirect loop fail closed (§2.3.1.4).
- All network fetches route exclusively through Phase 3 ``SafeHTTPClient``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from scripts.core.errors import BudgetExceededError, HttpClientError, URLValidationError
from scripts.core.http_client import DEFAULT_USER_AGENT, SafeHTTPClient
from scripts.core.url_safety import validate_url_syntax

MAX_ROBOTS_BYTES = 500 * 1024  # 500 KiB (RFC 9309 §2.5)
MAX_ROBOTS_REDIRECTS = 5  # RFC 9309 §2.3.1.2
DEFAULT_ROBOTS_USER_AGENT = DEFAULT_USER_AGENT

# RFC 3986 unreserved characters: ALPHA / DIGIT / "-" / "." / "_" / "~"
_UNRESERVED_BYTES: frozenset[int] = frozenset(
    list(range(ord("A"), ord("Z") + 1))
    + list(range(ord("a"), ord("z") + 1))
    + list(range(ord("0"), ord("9") + 1))
    + [ord("-"), ord("."), ord("_"), ord("~")]
)
_PCT_RE = re.compile(r"%([0-9A-Fa-f]{2})")


def extract_product_token(user_agent: str) -> str:
    """Extract RFC 9309 product token (lowercase, before '/' or whitespace)."""
    token = user_agent.strip()
    if not token:
        return "*"
    # Strip version suffix and comments (e.g. "Optivance-Audit/0.1 (+...)" -> "optivance-audit")
    token = re.split(r"[\s/]", token, maxsplit=1)[0]
    return token.lower() or "*"


def _normalize_rfc9309_percent_encoding(value: str) -> str:
    """Normalize percent-encoding per RFC 9309 §2.2.2:
    - Decode percent-encoded RFC 3986 unreserved characters (e.g. %7e -> ~).
    - Uppercase hex digits for reserved/non-ASCII percent-encodings (e.g. %2f -> %2F).
    - Percent-encode any non-ASCII UTF-8 bytes as uppercase %XX.
    """
    # First percent-encode non-ASCII chars to UTF-8 %XX
    out_chars: list[str] = []
    for ch in value:
        if ord(ch) > 127:
            for b in ch.encode("utf-8"):
                out_chars.append(f"%{b:02X}")
        else:
            out_chars.append(ch)
    ascii_val = "".join(out_chars)

    def _replace_pct(match: re.Match[str]) -> str:
        hex_pair = match.group(1)
        byte_val = int(hex_pair, 16)
        if byte_val in _UNRESERVED_BYTES:
            return chr(byte_val)
        return f"%{hex_pair.upper()}"

    return _PCT_RE.sub(_replace_pct, ascii_val)


def _compile_rule_pattern(pattern: str) -> re.Pattern[str]:
    """Compile an RFC 9309 path pattern supporting ``*`` and trailing ``$``."""
    end_anchored = pattern.endswith("$")
    core = pattern[:-1] if end_anchored else pattern
    parts = [re.escape(segment) for segment in core.split("*")]
    regex = "^" + ".*".join(parts) + ("$" if end_anchored else "")
    return re.compile(regex)


@dataclass(frozen=True)
class RobotsRule:
    """Single Allow or Disallow rule within a User-agent group."""

    directive: str  # "allow" | "disallow"
    pattern: str  # Normalized pattern
    raw_pattern: str
    match_length: int  # RFC 9309 rule length (UTF-8 octet length of normalized pattern)
    compiled: re.Pattern[str]


@dataclass(frozen=True)
class RobotsGroup:
    """A User-agent group sharing a set of rules and optional advisory Crawl-delay."""

    user_agents: tuple[str, ...]  # Lowercase product tokens
    rules: tuple[RobotsRule, ...]
    crawl_delay: float | None = None


@dataclass(frozen=True)
class RobotsEvaluation:
    """Deterministic RFC 9309 allow/disallow evaluation result."""

    allowed: bool
    crawlability: str  # "crawlable" | "blocked_by_robots" | "unreachable" | "error"
    matched_group: str | None
    matched_rule: str | None
    matched_directive: str | None
    reason: str
    crawl_delay: float | None = None


class RobotsTxtParser:
    """Parsed RFC 9309 robots.txt policy with deterministic evaluation."""

    def __init__(
        self,
        *,
        groups: tuple[RobotsGroup, ...],
        sitemaps: tuple[str, ...],
        truncated: bool = False,
        raw_byte_length: int = 0,
        malformed_lines: int = 0,
        encoding_warnings: tuple[str, ...] = (),
        fetch_status: str = "parsed",  # "parsed" | "allow_all_4xx" | "fail_closed_5xx" | "fail_closed_network"
        http_status: int | None = None,
        fetch_error: str | None = None,
    ) -> None:
        self.groups = groups
        self.sitemaps = sitemaps
        self.truncated = truncated
        self.raw_byte_length = raw_byte_length
        self.malformed_lines = malformed_lines
        self.encoding_warnings = encoding_warnings
        self.fetch_status = fetch_status
        self.http_status = http_status
        self.fetch_error = fetch_error

    def _select_groups(self, user_agent: str) -> tuple[list[RobotsGroup], str | None]:
        """Select the most specific matching User-agent group(s) per RFC 9309 §2.2.1."""
        token = extract_product_token(user_agent)
        best_len = 0
        best_groups: list[RobotsGroup] = []
        best_label: str | None = None
        wildcard_groups: list[RobotsGroup] = []

        for group in self.groups:
            matched_wildcard = False
            best_in_group = 0
            best_ua_in_group: str | None = None
            for ua in group.user_agents:
                if ua == "*":
                    matched_wildcard = True
                    continue
                # RFC 9309 §2.2.1: case-insensitive prefix/product-token match
                if token == ua or token.startswith(ua):
                    if len(ua) > best_in_group:
                        best_in_group = len(ua)
                        best_ua_in_group = ua
            if best_in_group > 0:
                if best_in_group > best_len:
                    best_len = best_in_group
                    best_groups = [group]
                    best_label = best_ua_in_group
                elif best_in_group == best_len:
                    best_groups.append(group)
            elif matched_wildcard:
                wildcard_groups.append(group)

        if best_groups:
            return best_groups, best_label
        if wildcard_groups:
            return wildcard_groups, "*"
        return [], None

    def can_fetch(self, path_or_url: str, *, user_agent: str = DEFAULT_ROBOTS_USER_AGENT) -> RobotsEvaluation:
        """Evaluate whether ``user_agent`` is permitted to crawl ``path_or_url``."""
        # Handle HTTP-level RFC 9309 outcomes first
        if self.fetch_status == "fail_closed_5xx":
            return RobotsEvaluation(
                allowed=False,
                crawlability="unreachable",
                matched_group=None,
                matched_rule=None,
                matched_directive=None,
                reason=f"robots.txt returned HTTP {self.http_status} (fail-closed per RFC 9309 §2.3.1.4).",
            )
        if self.fetch_status == "fail_closed_network":
            return RobotsEvaluation(
                allowed=False,
                crawlability="unreachable",
                matched_group=None,
                matched_rule=None,
                matched_directive=None,
                reason=f"robots.txt retrieval failed ({self.fetch_error or 'unreachable'}; fail-closed per RFC 9309).",
            )
        if self.fetch_status == "allow_all_4xx":
            return RobotsEvaluation(
                allowed=True,
                crawlability="crawlable",
                matched_group=None,
                matched_rule=None,
                matched_directive=None,
                reason=f"robots.txt returned HTTP {self.http_status} (allow-all per RFC 9309 §2.3.1.3).",
            )

        # Normalize target path + query (strip scheme/host/fragment)
        if path_or_url.startswith(("http://", "https://")):
            parts = urlsplit(path_or_url)
            raw_target = parts.path or "/"
            if parts.query:
                raw_target = f"{raw_target}?{parts.query}"
        else:
            raw_target = path_or_url.split("#", 1)[0]
            if not raw_target.startswith("/"):
                raw_target = "/" + raw_target

        normalized_target = _normalize_rfc9309_percent_encoding(raw_target)
        selected_groups, group_label = self._select_groups(user_agent)

        if not selected_groups:
            return RobotsEvaluation(
                allowed=True,
                crawlability="crawlable",
                matched_group=None,
                matched_rule=None,
                matched_directive=None,
                reason="No matching User-agent group; allowed by default per RFC 9309.",
            )

        # Combine rules across all groups matching the winning specificity (RFC 9309 §2.2.1)
        all_rules: list[RobotsRule] = []
        crawl_delay: float | None = None
        for grp in selected_groups:
            all_rules.extend(grp.rules)
            if grp.crawl_delay is not None and crawl_delay is None:
                crawl_delay = grp.crawl_delay

        # RFC 9309 §2.2.2: longest matching pattern wins; on equal length, Allow wins over Disallow
        winning_rule: RobotsRule | None = None
        for rule in all_rules:
            if rule.compiled.match(normalized_target):
                if winning_rule is None:
                    winning_rule = rule
                elif rule.match_length > winning_rule.match_length:
                    winning_rule = rule
                elif rule.match_length == winning_rule.match_length:
                    if rule.directive == "allow" and winning_rule.directive == "disallow":
                        winning_rule = rule

        if winning_rule is None:
            return RobotsEvaluation(
                allowed=True,
                crawlability="crawlable",
                matched_group=group_label,
                matched_rule=None,
                matched_directive=None,
                reason="No matching Disallow rule; allowed by default.",
                crawl_delay=crawl_delay,
            )

        if winning_rule.directive == "allow":
            return RobotsEvaluation(
                allowed=True,
                crawlability="crawlable",
                matched_group=group_label,
                matched_rule=winning_rule.raw_pattern,
                matched_directive="allow",
                reason=f"Matched Allow rule {winning_rule.raw_pattern!r} (length {winning_rule.match_length}).",
                crawl_delay=crawl_delay,
            )

        return RobotsEvaluation(
            allowed=False,
            crawlability="blocked_by_robots",
            matched_group=group_label,
            matched_rule=winning_rule.raw_pattern,
            matched_directive="disallow",
            reason=f"Matched Disallow rule {winning_rule.raw_pattern!r} (length {winning_rule.match_length}).",
            crawl_delay=crawl_delay,
        )

    def to_metadata(self) -> dict[str, Any]:
        return {
            "fetch_status": self.fetch_status,
            "http_status": self.http_status,
            "fetch_error": self.fetch_error,
            "truncated": self.truncated,
            "raw_byte_length": self.raw_byte_length,
            "group_count": len(self.groups),
            "sitemaps": list(self.sitemaps),
            "malformed_lines": self.malformed_lines,
            "encoding_warnings": list(self.encoding_warnings),
        }


def parse_robots_txt(
    content: bytes | str,
    *,
    max_bytes: int = MAX_ROBOTS_BYTES,
    http_status: int | None = 200,
) -> RobotsTxtParser:
    """Parse raw robots.txt bytes or string according to RFC 9309."""
    encoding_warnings: list[str] = []
    if isinstance(content, str):
        raw_bytes = content.encode("utf-8")
    else:
        raw_bytes = bytes(content)

    raw_len = len(raw_bytes)
    truncated = raw_len > max_bytes
    if truncated:
        raw_bytes = raw_bytes[:max_bytes]
        # Per RFC 9309 §2.5, discard any partial final line at the truncation boundary
        last_nl = max(raw_bytes.rfind(b"\n"), raw_bytes.rfind(b"\r"))
        if last_nl != -1:
            raw_bytes = raw_bytes[:last_nl]

    # Strip UTF-8 BOM if present
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        raw_bytes = raw_bytes[3:]

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("utf-8", errors="replace")
        encoding_warnings.append("Non-UTF-8 bytes encountered in robots.txt and replaced.")

    groups: list[RobotsGroup] = []
    sitemaps: list[str] = []
    seen_sitemaps: set[str] = set()
    malformed_lines = 0

    current_uas: list[str] = []
    current_rules: list[RobotsRule] = []
    current_delay: float | None = None
    in_rules_section = False

    def _flush_group() -> None:
        nonlocal current_uas, current_rules, current_delay, in_rules_section
        if current_uas:
            groups.append(
                RobotsGroup(
                    user_agents=tuple(current_uas),
                    rules=tuple(current_rules),
                    crawl_delay=current_delay,
                )
            )
        current_uas = []
        current_rules = []
        current_delay = None
        in_rules_section = False

    # Normalize CR/CRLF line endings
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        # Strip comments (#...)
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

        if ":" not in line:
            malformed_lines += 1
            continue

        field_raw, val_raw = line.split(":", 1)
        field = field_raw.strip().lower()
        value = val_raw.strip()

        if field == "user-agent":
            if not value:
                malformed_lines += 1
                continue
            if in_rules_section:
                _flush_group()
            token = extract_product_token(value)
            if token not in current_uas:
                current_uas.append(token)
        elif field in ("allow", "disallow"):
            if not current_uas:
                # Rule outside any User-agent group is ignored per RFC 9309
                malformed_lines += 1
                continue
            in_rules_section = True
            # Empty Disallow means allow all (no rule added); empty Allow is ignored
            if not value:
                continue
            # RFC 9309 §2.2.2: path patterns must start with '/' (or '*' treated as '/*')
            pattern_val = value
            if not pattern_val.startswith("/"):
                if pattern_val.startswith("*"):
                    pattern_val = "/" + pattern_val
                else:
                    pattern_val = "/" + pattern_val
            norm_pattern = _normalize_rfc9309_percent_encoding(pattern_val)
            match_len = len(norm_pattern.encode("utf-8"))
            current_rules.append(
                RobotsRule(
                    directive=field,
                    pattern=norm_pattern,
                    raw_pattern=value,
                    match_length=match_len,
                    compiled=_compile_rule_pattern(norm_pattern),
                )
            )
        elif field == "sitemap":
            if value and value not in seen_sitemaps:
                seen_sitemaps.add(value)
                sitemaps.append(value)
        elif field == "crawl-delay":
            if current_uas:
                in_rules_section = True
                try:
                    delay = float(value)
                    if delay >= 0:
                        current_delay = delay
                except ValueError:
                    malformed_lines += 1
        else:
            # Unsupported directives (e.g. Noindex, Host) ignored cleanly
            continue

    _flush_group()

    return RobotsTxtParser(
        groups=tuple(groups),
        sitemaps=tuple(sitemaps),
        truncated=truncated,
        raw_byte_length=raw_len,
        malformed_lines=malformed_lines,
        encoding_warnings=tuple(encoding_warnings),
        fetch_status="parsed",
        http_status=http_status,
    )


@dataclass(frozen=True)
class RobotsFetchResult:
    """Complete robots.txt retrieval and parsing result."""

    robots_url: str
    parser: RobotsTxtParser
    redirect_count: int = 0
    final_url: str | None = None


def fetch_and_parse_robots(
    target_url: str,
    *,
    http_client: SafeHTTPClient,
    max_bytes: int = MAX_ROBOTS_BYTES,
) -> RobotsFetchResult:
    """Fetch ``/robots.txt`` for ``target_url`` exclusively via Phase 3 ``SafeHTTPClient``.

    Enforces RFC 9309 §2.3.1:
    - Up to 5 redirect hops (each SSRF-validated by ``SafeHTTPClient``).
    - 2xx -> parse rules (capped at 500 KiB).
    - 4xx -> allow all.
    - 5xx / timeout / network error / redirect loop / >5 hops -> fail closed.
    """
    parsed = validate_url_syntax(target_url)
    robots_url = f"{parsed.origin}/robots.txt"

    # Build a bounded robots-specific client view sharing the caller's budget, resolver, SSL, and socket_factory
    robots_client = SafeHTTPClient(
        user_agent=http_client.user_agent,
        connect_timeout=http_client.connect_timeout,
        read_timeout=http_client.read_timeout,
        total_timeout=http_client.total_timeout,
        max_response_bytes=max_bytes + 1,  # +1 byte lets us detect truncation cleanly
        max_redirects=min(http_client.max_redirects, MAX_ROBOTS_REDIRECTS),
        allow_https_downgrade=http_client.allow_https_downgrade,
        allow_local_targets=http_client.allow_local_targets,
        local_targets_env=http_client.local_targets_env,
        truncate_on_limit=True,
        budget=http_client.budget,
        ssl_context=http_client._ssl_context,
        resolver=http_client._resolver,
        socket_factory=http_client._socket_factory,
        clock=http_client._clock,
    )

    try:
        resp = robots_client.get(robots_url, follow_redirects=True)
    except (URLValidationError, HttpClientError, BudgetExceededError) as exc:
        reason = getattr(exc, "reason", None) or getattr(exc, "budget_type", None) or exc.error_code
        parser = RobotsTxtParser(
            groups=(),
            sitemaps=(),
            fetch_status="fail_closed_network",
            http_status=None,
            fetch_error=str(reason),
        )
        return RobotsFetchResult(robots_url=robots_url, parser=parser)

    status = resp.status_code
    if 200 <= status <= 299:
        parser = parse_robots_txt(resp.body, max_bytes=max_bytes, http_status=status)
        if resp.truncated and not parser.truncated:
            parser.truncated = True
        return RobotsFetchResult(
            robots_url=robots_url,
            parser=parser,
            redirect_count=len(resp.redirect_history),
            final_url=resp.final_url,
        )

    if 400 <= status <= 499:
        parser = RobotsTxtParser(
            groups=(),
            sitemaps=(),
            fetch_status="allow_all_4xx",
            http_status=status,
        )
        return RobotsFetchResult(
            robots_url=robots_url,
            parser=parser,
            redirect_count=len(resp.redirect_history),
            final_url=resp.final_url,
        )

    # 5xx or unexpected status -> fail closed per RFC 9309 §2.3.1.4
    parser = RobotsTxtParser(
        groups=(),
        sitemaps=(),
        fetch_status="fail_closed_5xx",
        http_status=status,
        fetch_error=f"http_{status}",
    )
    return RobotsFetchResult(
        robots_url=robots_url,
        parser=parser,
        redirect_count=len(resp.redirect_history),
        final_url=resp.final_url,
    )
