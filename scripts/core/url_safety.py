"""Strict URL validation, IP classification, and DNS-pinned SSRF defense (ADR-002).

Standard-library-only (Python 3.11+) implementation enforcing:
- HTTP/HTTPS scheme restriction and credential-in-URL rejection.
- Control-character, whitespace, backslash, and malformed port rejection.
- Strict rejection of ambiguous numeric IP formats (octal, hex, single-int, shorthand).
- Safe IDNA hostname normalization and RFC 1035/1123 label validation.
- Explicit, auditable IPv4/IPv6 special-purpose and cloud-metadata range classification
  (not relying solely on ``ipaddress.is_global``).
- Full A and AAAA DNS resolution rejecting any destination where ANY answer is non-public.
- Immutable ``ValidatedURL`` carrying the exact pinned IP and original hostname for
  socket-level DNS pinning in ``scripts/core/http_client.py``.
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit

from scripts.core.errors import URLValidationError

MAX_URL_LENGTH = 8192
ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})

# Cloud metadata hostnames hard-blocked unconditionally (even if OPTIVANCE_LOCAL_TARGETS is set).
METADATA_BLOCKED_HOSTS: frozenset[str] = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
        "metadata",
        "instance-data",
        "metadata.azure.internal",
        "metadata.tencentyun.com",
    }
)

# Explicit IPv4 special-purpose & non-public networks (ordered so metadata matches first).
_IPV4_BLOCKED_NETWORKS: tuple[tuple[str, ipaddress.IPv4Network], ...] = (
    ("metadata", ipaddress.IPv4Network("169.254.169.254/32")),
    ("metadata", ipaddress.IPv4Network("169.254.170.2/32")),
    ("metadata", ipaddress.IPv4Network("100.100.100.200/32")),
    ("unspecified", ipaddress.IPv4Network("0.0.0.0/8")),
    ("loopback", ipaddress.IPv4Network("127.0.0.0/8")),
    ("private", ipaddress.IPv4Network("10.0.0.0/8")),
    ("private", ipaddress.IPv4Network("172.16.0.0/12")),
    ("private", ipaddress.IPv4Network("192.168.0.0/16")),
    ("cgnat", ipaddress.IPv4Network("100.64.0.0/10")),
    ("link_local", ipaddress.IPv4Network("169.254.0.0/16")),
    ("ietf_protocol", ipaddress.IPv4Network("192.0.0.0/24")),
    ("documentation", ipaddress.IPv4Network("192.0.2.0/24")),
    ("6to4_relay", ipaddress.IPv4Network("192.88.99.0/24")),
    ("benchmarking", ipaddress.IPv4Network("198.18.0.0/15")),
    ("documentation", ipaddress.IPv4Network("198.51.100.0/24")),
    ("documentation", ipaddress.IPv4Network("203.0.113.0/24")),
    ("multicast", ipaddress.IPv4Network("224.0.0.0/4")),
    ("reserved", ipaddress.IPv4Network("240.0.0.0/4")),
)

# Explicit IPv6 special-purpose, transition, and non-public networks.
_IPV6_BLOCKED_NETWORKS: tuple[tuple[str, ipaddress.IPv6Network], ...] = (
    ("metadata", ipaddress.IPv6Network("fd00:ec2::254/128")),
    ("unspecified", ipaddress.IPv6Network("::/128")),
    ("loopback", ipaddress.IPv6Network("::1/128")),
    ("ipv4_compatible_deprecated", ipaddress.IPv6Network("::/96")),
    ("nat64", ipaddress.IPv6Network("64:ff9b::/96")),
    ("nat64", ipaddress.IPv6Network("64:ff9b:1::/48")),
    ("discard", ipaddress.IPv6Network("100::/64")),
    ("teredo", ipaddress.IPv6Network("2001::/32")),
    ("benchmarking", ipaddress.IPv6Network("2001:2::/48")),
    ("orchid", ipaddress.IPv6Network("2001:10::/28")),
    ("orchid", ipaddress.IPv6Network("2001:20::/28")),
    ("documentation", ipaddress.IPv6Network("2001:db8::/32")),
    ("documentation", ipaddress.IPv6Network("3fff::/20")),
    ("6to4", ipaddress.IPv6Network("2002::/16")),
    ("private", ipaddress.IPv6Network("fc00::/7")),
    ("link_local", ipaddress.IPv6Network("fe80::/10")),
    ("site_local_deprecated", ipaddress.IPv6Network("fec0::/10")),
    ("multicast", ipaddress.IPv6Network("ff00::/8")),
)

_CONTROL_OR_SPACE_RE = re.compile(r"[\x00-\x20\x7f]")
_HOSTNAME_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_STRICT_IPV4_OCTET_RE = re.compile(r"^(?:0|[1-9][0-9]{0,2})$")
_NUMERIC_OR_HEX_LABEL_RE = re.compile(r"^(?:[0-9]+|0[xX][0-9a-fA-F]+)$")

ResolverFunc = Callable[[str, int, int, int], list[tuple[Any, ...]]]


@dataclass(frozen=True)
class IPClassification:
    """Explicit classification result for an IPv4 or IPv6 address."""

    address: str
    original_address: str
    ip_version: int
    is_public: bool
    category: str
    reason: str


@dataclass(frozen=True)
class ParsedURL:
    """Syntactically validated and normalized URL prior to DNS resolution."""

    original_url: str
    normalized_url: str
    scheme: str
    hostname: str
    port: int
    path: str
    query: str
    request_target: str
    host_header: str
    origin: str
    is_ip_literal: bool
    ip_version: int | None


@dataclass(frozen=True)
class ValidatedURL:
    """SSRF-validated URL carrying pinned IP metadata for socket-level DNS pinning."""

    original_url: str
    normalized_url: str
    scheme: str
    hostname: str
    port: int
    path: str
    query: str
    request_target: str
    host_header: str
    origin: str
    pinned_ip: str
    resolved_ips: tuple[str, ...]
    ip_family: int
    is_ip_literal: bool
    local_override: bool = False


def classify_ip_address(
    raw_ip: str | ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> IPClassification:
    """Classify an IP address using explicit, auditable network tables.

    IPv4-mapped IPv6 addresses (``::ffff:a.b.c.d``) are unwrapped to their IPv4
    form before classification so mapped addresses cannot bypass IPv4 rules.
    """
    if isinstance(raw_ip, str):
        if "%" in raw_ip:
            raise URLValidationError(
                "IPv6 zone identifiers are not permitted.",
                reason="invalid_ip_format",
            )
        try:
            ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address = ipaddress.ip_address(raw_ip)
        except ValueError as exc:
            raise URLValidationError(
                "Invalid IP address representation.",
                reason="invalid_ip_format",
            ) from exc
        original_str = raw_ip
    elif isinstance(raw_ip, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        ip_obj = raw_ip
        original_str = str(raw_ip)
    else:
        raise URLValidationError(
            "IP address must be a string or ipaddress object.",
            reason="invalid_ip_format",
        )

    # Unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1 -> 127.0.0.1)
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped

    canonical = str(ip_obj)

    if isinstance(ip_obj, ipaddress.IPv4Address):
        for category, network in _IPV4_BLOCKED_NETWORKS:
            if ip_obj in network:
                return IPClassification(
                    address=canonical,
                    original_address=original_str,
                    ip_version=4,
                    is_public=False,
                    category=category,
                    reason=f"blocked_ipv4_{category}",
                )
        # Defense-in-depth fallback against Python stdlib flags
        if (
            not ip_obj.is_global
            or ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            return IPClassification(
                address=canonical,
                original_address=original_str,
                ip_version=4,
                is_public=False,
                category="non_global",
                reason="blocked_ipv4_non_global",
            )
        return IPClassification(
            address=canonical,
            original_address=original_str,
            ip_version=4,
            is_public=True,
            category="public",
            reason="public_ipv4",
        )

    # IPv6 classification
    for category, network in _IPV6_BLOCKED_NETWORKS:
        if ip_obj in network:
            return IPClassification(
                address=canonical,
                original_address=original_str,
                ip_version=6,
                is_public=False,
                category=category,
                reason=f"blocked_ipv6_{category}",
            )

    if (
        not ip_obj.is_global
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or ip_obj.is_site_local
    ):
        return IPClassification(
            address=canonical,
            original_address=original_str,
            ip_version=6,
            is_public=False,
            category="non_global",
            reason="blocked_ipv6_non_global",
        )

    return IPClassification(
        address=canonical,
        original_address=original_str,
        ip_version=6,
        is_public=True,
        category="public",
        reason="public_ipv6",
    )


def _is_strict_canonical_ipv4(host: str) -> bool:
    parts = host.split(".")
    if len(parts) != 4:
        return False
    for part in parts:
        if not _STRICT_IPV4_OCTET_RE.match(part):
            return False
        if int(part) > 255:
            return False
    return True


def _parse_netloc_host_and_port(netloc: str, scheme: str) -> tuple[str, int, bool]:
    """Parse netloc into (raw_host, port, is_bracketed_ipv6) strictly."""
    if not netloc:
        raise URLValidationError("URL must include a hostname.", reason="empty_host")

    if "@" in netloc:
        raise URLValidationError(
            "Embedded credentials in URLs are not permitted.",
            reason="credentials_in_url",
        )

    default_port = 80 if scheme == "http" else 443

    if netloc.startswith("["):
        close_idx = netloc.find("]")
        if close_idx == -1:
            raise URLValidationError("Malformed IPv6 literal in URL.", reason="invalid_hostname")
        raw_host = netloc[1:close_idx]
        remainder = netloc[close_idx + 1 :]
        if remainder == "":
            return raw_host, default_port, True
        if not remainder.startswith(":"):
            raise URLValidationError("Malformed authority after IPv6 literal.", reason="invalid_hostname")
        port_str = remainder[1:]
        return raw_host, _parse_strict_port(port_str), True

    if "]" in netloc:
        raise URLValidationError("Unexpected ']' in hostname.", reason="invalid_hostname")

    if ":" in netloc:
        # Reject multiple colons outside brackets (unbracketed IPv6 or malformed port)
        if netloc.count(":") > 1:
            raise URLValidationError("Malformed host or unbracketed IPv6 literal.", reason="invalid_hostname")
        raw_host, port_str = netloc.split(":", 1)
        return raw_host, _parse_strict_port(port_str), False

    return netloc, default_port, False


def _parse_strict_port(port_str: str) -> int:
    if not port_str or not port_str.isascii() or not port_str.isdigit():
        raise URLValidationError("Malformed port number in URL.", reason="invalid_port")
    if len(port_str) > 1 and port_str.startswith("0"):
        raise URLValidationError("Port number must not have leading zeros.", reason="invalid_port")
    port = int(port_str)
    if not (1 <= port <= 65535):
        raise URLValidationError("Port number out of valid range (1-65535).", reason="invalid_port")
    return port


def _normalize_and_validate_host(
    raw_host: str,
    *,
    is_bracketed_ipv6: bool,
) -> tuple[str, bool, int | None]:
    """Validate and normalize a hostname or IP literal.

    Returns ``(normalized_host, is_ip_literal, ip_version)``.
    """
    if not raw_host:
        raise URLValidationError("URL must include a non-empty hostname.", reason="empty_host")

    if "%" in raw_host:
        raise URLValidationError(
            "Percent-encoding or zone identifiers are not permitted in hostnames.",
            reason="invalid_hostname",
        )

    if is_bracketed_ipv6:
        try:
            ip6 = ipaddress.IPv6Address(raw_host)
        except ValueError as exc:
            raise URLValidationError("Invalid IPv6 literal in URL.", reason="invalid_ip_format") from exc
        return str(ip6), True, 6

    # Reject leading dot or consecutive dots
    if raw_host.startswith(".") or ".." in raw_host:
        raise URLValidationError("Malformed hostname dot placement.", reason="invalid_hostname")

    # Strip single trailing FQDN dot for normalization
    trimmed = raw_host[:-1] if raw_host.endswith(".") else raw_host
    if not trimmed:
        raise URLValidationError("URL must include a non-empty hostname.", reason="empty_host")

    # Strict IPv4 detection & ambiguous numeric IP rejection:
    # In DNS, a TLD cannot be all-numeric or hex (0x...). Therefore, if the final label
    # looks numeric/hex, the host MUST be a strict 4-octet decimal IPv4 address.
    labels_raw = trimmed.split(".")
    if _NUMERIC_OR_HEX_LABEL_RE.match(labels_raw[-1]):
        if _is_strict_canonical_ipv4(trimmed):
            ip4 = ipaddress.IPv4Address(trimmed)
            return str(ip4), True, 4
        raise URLValidationError(
            "Ambiguous or non-canonical numeric IP representation is not permitted.",
            reason="invalid_ip_format",
        )

    # Reject all-numeric/hex prefix tricks if all labels are numeric/hex
    if all(_NUMERIC_OR_HEX_LABEL_RE.match(lbl) for lbl in labels_raw):
        raise URLValidationError(
            "Ambiguous or non-canonical numeric IP representation is not permitted.",
            reason="invalid_ip_format",
        )

    # IDNA normalization (handles internationalized domain names safely)
    try:
        ascii_host = trimmed.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise URLValidationError(
            "Hostname failed IDNA normalization.",
            reason="invalid_hostname",
        ) from exc

    if not ascii_host or len(ascii_host) > 253:
        raise URLValidationError("Hostname length is invalid.", reason="invalid_hostname")

    labels = ascii_host.split(".")
    for label in labels:
        if not _HOSTNAME_LABEL_RE.match(label):
            raise URLValidationError("Hostname contains invalid label characters.", reason="invalid_hostname")

    return ascii_host, False, None


def validate_url_syntax(raw_url: str) -> ParsedURL:
    """Validate and normalize URL syntax without performing DNS resolution."""
    if not isinstance(raw_url, str) or not raw_url:
        raise URLValidationError("URL must be a non-empty string.", reason="invalid_url")

    if len(raw_url) > MAX_URL_LENGTH:
        raise URLValidationError(
            f"URL exceeds maximum permitted length ({MAX_URL_LENGTH} characters).",
            reason="url_too_long",
        )

    if _CONTROL_OR_SPACE_RE.search(raw_url):
        raise URLValidationError(
            "URL contains forbidden whitespace or control characters.",
            reason="control_characters",
        )

    # Reject backslashes before path/query/fragment (prevents authority confusion)
    scheme_sep = raw_url.find("://")
    if scheme_sep != -1:
        authority_end = len(raw_url)
        for sep in ("/", "?", "#"):
            idx = raw_url.find(sep, scheme_sep + 3)
            if idx != -1 and idx < authority_end:
                authority_end = idx
        if "\\" in raw_url[:authority_end]:
            raise URLValidationError(
                "Backslashes are not permitted in URL scheme or authority.",
                reason="invalid_hostname",
            )

    try:
        parsed = urlsplit(raw_url)
    except ValueError as exc:
        raise URLValidationError(
            "URL could not be parsed (malformed authority or IPv6 literal).",
            reason="invalid_hostname",
        ) from exc
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise URLValidationError(
            f"Unsupported URL scheme {scheme!r}; only 'http' and 'https' are permitted.",
            reason="disallowed_scheme",
        )

    if parsed.username is not None or parsed.password is not None:
        raise URLValidationError(
            "Embedded credentials in URLs are not permitted.",
            reason="credentials_in_url",
        )

    raw_host, port, is_bracketed_ipv6 = _parse_netloc_host_and_port(parsed.netloc, scheme)
    hostname, is_ip_literal, ip_version = _normalize_and_validate_host(
        raw_host, is_bracketed_ipv6=is_bracketed_ipv6
    )

    if hostname in METADATA_BLOCKED_HOSTS:
        raise URLValidationError(
            "Cloud metadata hostnames are unconditionally blocked.",
            reason="metadata_blocked",
        )

    # Normalize path and strip fragment so fragments are never transmitted
    path = parsed.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    query = parsed.query
    request_target = f"{path}?{query}" if query else path

    default_port = 80 if scheme == "http" else 443
    host_display = f"[{hostname}]" if ip_version == 6 else hostname
    host_header = host_display if port == default_port else f"{host_display}:{port}"
    origin = f"{scheme}://{host_header}"
    normalized_url = f"{origin}{request_target}"

    return ParsedURL(
        original_url=raw_url,
        normalized_url=normalized_url,
        scheme=scheme,
        hostname=hostname,
        port=port,
        path=path,
        query=query,
        request_target=request_target,
        host_header=host_header,
        origin=origin,
        is_ip_literal=is_ip_literal,
        ip_version=ip_version,
    )


def _parse_local_targets(env_value: str | None = None) -> frozenset[tuple[str, int]]:
    """Parse OPTIVANCE_LOCAL_TARGETS ('host:port,host2:port2') into normalized pairs."""
    raw = env_value if env_value is not None else os.environ.get("OPTIVANCE_LOCAL_TARGETS", "")
    if not raw or not raw.strip():
        return frozenset()
    entries: set[tuple[str, int]] = set()
    for item in raw.split(","):
        token = item.strip()
        if not token:
            continue
        try:
            if token.startswith("["):
                close = token.find("]")
                if close == -1 or close + 1 >= len(token) or token[close + 1] != ":":
                    continue
                host = str(ipaddress.IPv6Address(token[1:close]))
                port = _parse_strict_port(token[close + 2 :])
            else:
                host_part, port_part = token.rsplit(":", 1)
                host = host_part.strip().lower()
                port = _parse_strict_port(port_part.strip())
            if host not in METADATA_BLOCKED_HOSTS:
                entries.add((host, port))
        except (ValueError, URLValidationError):
            continue
    return frozenset(entries)


def resolve_public_addresses(
    hostname: str,
    port: int,
    *,
    is_ip_literal: bool = False,
    allow_local_target: bool = False,
    resolver: ResolverFunc | None = None,
) -> tuple[tuple[str, ...], int]:
    """Resolve A and AAAA records and verify EVERY resolved address is safe.

    Returns ``(resolved_ips, primary_ip_family)``.
    Raises ``URLValidationError`` if DNS fails, returns no addresses, or if ANY
    returned address is non-public (or cloud metadata).
    """
    if hostname in METADATA_BLOCKED_HOSTS:
        raise URLValidationError(
            "Cloud metadata hostnames are unconditionally blocked.",
            reason="metadata_blocked",
        )

    candidates: list[tuple[str, int]] = []
    if is_ip_literal:
        ip_obj = ipaddress.ip_address(hostname)
        family = socket.AF_INET6 if ip_obj.version == 6 else socket.AF_INET
        candidates.append((str(ip_obj), family))
    else:
        lookup = resolver or socket.getaddrinfo
        try:
            infos = lookup(hostname, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
        except OSError as exc:
            raise URLValidationError(
                "DNS resolution failed for destination host.",
                reason="dns_resolution_failed",
            ) from exc

        seen: set[str] = set()
        for info in infos:
            family = info[0]
            sockaddr = info[4]
            if family not in (socket.AF_INET, socket.AF_INET6):
                continue
            raw_ip = sockaddr[0]
            # Strip IPv6 scope ID if OS resolver appended one, then fail closed via classification
            if "%" in raw_ip:
                raise URLValidationError(
                    "Resolved IPv6 address contains a link-local scope identifier.",
                    reason="non_public_ip",
                )
            if raw_ip not in seen:
                seen.add(raw_ip)
                candidates.append((raw_ip, family))

        if not candidates:
            raise URLValidationError(
                "DNS resolution returned no usable A or AAAA addresses.",
                reason="empty_dns_result",
            )

    validated_ips: list[str] = []
    primary_family: int | None = None

    for raw_ip, family in candidates:
        classification = classify_ip_address(raw_ip)
        if classification.category == "metadata":
            # Cloud metadata IPs are NEVER allowed, even with OPTIVANCE_LOCAL_TARGETS
            raise URLValidationError(
                "Cloud metadata IP destinations are unconditionally blocked.",
                reason="metadata_blocked",
            )
        if not classification.is_public:
            if allow_local_target and classification.category in {"loopback", "private"}:
                pass
            else:
                raise URLValidationError(
                    f"Destination resolved to a non-public IP range ({classification.category}).",
                    reason="non_public_ip",
                    details={"category": classification.category},
                )
        # Preserve the original socket family & IP string for socket.create_connection,
        # while ensuring IPv4-mapped IPv6 addresses connect via their unwrapped IPv4 form
        # when connecting over IPv4 or remain rejected if non-public.
        ip_parsed = ipaddress.ip_address(raw_ip)
        if isinstance(ip_parsed, ipaddress.IPv6Address) and ip_parsed.ipv4_mapped is not None:
            connect_ip = str(ip_parsed.ipv4_mapped)
            connect_family = socket.AF_INET
        else:
            connect_ip = str(ip_parsed)
            connect_family = family
        validated_ips.append(connect_ip)
        if primary_family is None:
            primary_family = connect_family

    assert primary_family is not None
    return tuple(validated_ips), primary_family


def validate_url(
    raw_url: str,
    *,
    resolver: ResolverFunc | None = None,
    is_redirect: bool = False,
    allow_local_targets: bool = False,
    local_targets_env: str | None = None,
) -> ValidatedURL:
    """Validate URL syntax, resolve A/AAAA records, classify all IPs, and pin the destination."""
    parsed = validate_url_syntax(raw_url)

    local_override = False
    if allow_local_targets and not is_redirect:
        allowed_pairs = _parse_local_targets(local_targets_env)
        if (parsed.hostname, parsed.port) in allowed_pairs:
            local_override = True

    resolved_ips, primary_family = resolve_public_addresses(
        parsed.hostname,
        parsed.port,
        is_ip_literal=parsed.is_ip_literal,
        allow_local_target=local_override,
        resolver=resolver,
    )

    return ValidatedURL(
        original_url=parsed.original_url,
        normalized_url=parsed.normalized_url,
        scheme=parsed.scheme,
        hostname=parsed.hostname,
        port=parsed.port,
        path=parsed.path,
        query=parsed.query,
        request_target=parsed.request_target,
        host_header=parsed.host_header,
        origin=parsed.origin,
        pinned_ip=resolved_ips[0],
        resolved_ips=resolved_ips,
        ip_family=primary_family,
        is_ip_literal=parsed.is_ip_literal,
        local_override=local_override,
    )


def validate_redirect_target(
    current: ValidatedURL,
    location: str,
    *,
    resolver: ResolverFunc | None = None,
    allow_https_downgrade: bool = False,
) -> ValidatedURL:
    """Resolve and strictly re-validate a redirect Location header.

    - Rejects empty or control-character-containing Location headers.
    - Resolves relative URLs against ``current.normalized_url``.
    - Blocks HTTPS -> HTTP downgrades unless ``allow_https_downgrade=True``.
    - Never applies ``OPTIVANCE_LOCAL_TARGETS`` to redirect hops.
    - Re-runs full URL syntax validation, DNS resolution, and IP classification.
    """
    if not isinstance(location, str) or not location.strip():
        raise URLValidationError(
            "Redirect response contained an empty Location header.",
            reason="malformed_redirect_location",
        )
    if _CONTROL_OR_SPACE_RE.search(location):
        raise URLValidationError(
            "Redirect Location header contains forbidden whitespace or control characters.",
            reason="malformed_redirect_location",
        )

    joined = urljoin(current.normalized_url, location)
    validated = validate_url(
        joined,
        resolver=resolver,
        is_redirect=True,
        allow_local_targets=False,
    )

    if current.scheme == "https" and validated.scheme == "http" and not allow_https_downgrade:
        raise URLValidationError(
            "Redirect from HTTPS to HTTP is blocked by downgrade protection policy.",
            reason="https_downgrade_blocked",
        )

    return validated


def is_same_origin(first: ValidatedURL, second: ValidatedURL) -> bool:
    """Return True iff two validated URLs share scheme, hostname, and port."""
    return (
        first.scheme == second.scheme
        and first.hostname == second.hostname
        and first.port == second.port
    )


def build_scoped_local_target(seed_url: str) -> str:
    """Return a narrowly scoped ``hostname:port`` allowlist string for an explicit local seed.

    Used when a user explicitly supplies ``--allow-local-targets`` on the CLI without
    setting ``OPTIVANCE_LOCAL_TARGETS``: authorizes ONLY the exact initial seed host
    and port, never private subnets, never cloud metadata, and never redirect hops.
    """
    parsed = validate_url_syntax(seed_url)
    host_token = f"[{parsed.hostname}]" if ":" in parsed.hostname else parsed.hostname
    return f"{host_token}:{parsed.port}"
