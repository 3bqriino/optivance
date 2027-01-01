"""White-label branding shared by every client-facing report (stdlib only)."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any

_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def safe_color(value: Any, default: str) -> str:
    """Only real hex colors reach the CSS; anything else falls back to the default."""
    return str(value) if isinstance(value, str) and _HEX.match(value) else default


def readable_on(color: str) -> str:
    """Black or white text, whichever has the higher WCAG contrast on ``color``."""
    c = color.lstrip("#")
    c = "".join(x * 2 for x in c) if len(c) == 3 else c
    lin = [(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for v in (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#111111" if (lum + 0.05) / 0.0556 >= 1.05 / (lum + 0.05) else "#ffffff"


@dataclass(frozen=True)
class Brand:
    name: str = ""
    logo: str | None = None
    accent: str = "#111111"
    heading: str = "#111111"
    email: str = ""
    phone: str = ""
    website: str = ""
    address: str = ""
    show_powered_by: bool = False

    @classmethod
    def from_config(cls, agency: dict[str, Any] | None, *, show_powered_by: bool = False) -> Brand:
        a = agency or {}
        return cls(name=str(a.get("name") or ""), logo=a.get("logo"), accent=safe_color(a.get("accent_color"), "#111111"),
                   heading=safe_color(a.get("heading_color"), "#111111"), email=str(a.get("email") or ""),
                   phone=str(a.get("phone") or ""), website=str(a.get("website") or ""),
                   address=str(a.get("address") or ""), show_powered_by=show_powered_by)

    def css(self) -> str:
        return (f"h1,h2{{color:{self.heading}}}.brandfoot{{margin-top:36px;padding-top:12px;border-top:2px solid {self.accent};"
                "color:#555;font-size:13px;display:flex;flex-wrap:wrap;gap:6px 18px}.brandfoot bdi{direction:ltr}")

    def logo_html(self, css_class: str = "logo") -> str:
        from scripts.reporting.client_report import logo_data_uri

        uri = logo_data_uri(self.logo)
        return f'<img class="{css_class}" style="max-height:48px;max-width:200px" src="{html.escape(uri, quote=True)}" alt="">' if uri else ""

    def footer_html(self, language: str) -> str:
        parts = [f"<strong>{html.escape(self.name)}</strong>"] if self.name else []
        parts += [f"<bdi>{html.escape(v)}</bdi>" for v in (self.phone, self.email, self.website) if v]
        if self.address:
            parts.append(f"<span>{html.escape(self.address)}</span>")
        if self.show_powered_by:
            parts.append("تم الإنشاء بواسطة Optivance" if language == "ar" else "Generated with Optivance")
        return f'<div class="brandfoot">{"".join(f"<span>{p}</span>" for p in parts)}</div>' if parts else ""


def strip_tool_name(text: str) -> str:
    """Remove the tool's name from finding texts when a report hides its branding."""
    return re.sub(r"\bOptivance\b", "the audit tool", text)
