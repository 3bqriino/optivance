"""Module 7.4 — Safe Multi-Format Report Renderer (Markdown, Standalone HTML, JSON — stdlib only).

Security invariants:
- Standalone HTML uses 100% inline CSS and ZERO remote scripts, fonts, or external assets.
- Every untrusted string is strictly escaped via ``html.escape(..., quote=True)`` to prevent
  HTML/JavaScript injection (XSS).
- All payloads pass through Phase 3 ``redact_data()`` before rendering.
"""

from __future__ import annotations

import html
from typing import Any

from scripts.core.redaction import redact_data
from scripts.core.serialization import dumps_deterministic


def render_json_report(payload: dict[str, Any]) -> str:
    """Render deterministic, redacted machine-readable JSON report."""
    return dumps_deterministic(redact_data(payload), indent=2) + "\n"


def render_markdown_unified_report(payload: dict[str, Any]) -> str:
    """Render a comprehensive Markdown report separating observed facts from recommendations."""
    safe = redact_data(payload)
    site = safe.get("site_id") or (safe.get("website_profile") or {}).get("website_url", "unknown")
    findings = safe.get("findings") or []
    drift = safe.get("drift_comparison") or {}
    providers = safe.get("provider_coverage") or []
    limitations = safe.get("known_limitations") or [
        "Tier 1 local observations do not replace first-party provider telemetry when providers are unconfigured."
    ]

    lines = [
        "# Optivance Intelligence Report",
        "",
        f"- **Target Site:** `{site}`",
        f"- **Findings Reported:** `{len(findings)}`",
        f"- **Drift Alerts:** `{len(drift.get('alerts') or [])}`",
        "",
        "## Technical & Content Findings",
        "",
    ]
    if not findings:
        lines.append("No findings recorded.")
    else:
        lines.append("| ID | Severity | Confidence | Category | Affected URL | Title |")
        lines.append("|---|---|---|---|---|---|")
        for f in findings:
            lines.append(
                f"| `{f.get('finding_id', '')}` | {f.get('severity', '')} | {f.get('confidence', '')} | "
                f"`{f.get('category', '')}` | `{f.get('affected_url', '')}` | {f.get('finding_title', '')} |"
            )

    if drift.get("alerts"):
        lines.extend(["", "## Monitoring & Drift Alerts", ""])
        for a in drift["alerts"]:
            lines.append(f"- **[{a.get('level')}]** `{a.get('category')}` ({a.get('target')}): {a.get('summary')}")

    cs = safe.get("content_signals_summary")
    if isinstance(cs, dict):
        dc = cs.get("date_context") or {}
        sd = cs.get("structured_data") or {}
        lines.extend(
            [
                "",
                "## Date Context & Structured Data Signals",
                "",
                f"- **Explicit Date Context:** `{dc.get('pages_with_explicit_date_context', 0)}` / `{dc.get('pages_evaluated', 0)}` pages ({dc.get('note', '')})",
                f"- **Structured Data Presence:** `{sd.get('pages_with_structured_data', 0)}` / `{sd.get('pages_evaluated', 0)}` pages (Valid JSON-LD: `{sd.get('valid_jsonld_entities', 0)}`, Invalid: `{sd.get('invalid_jsonld_entities', 0)}`)",
            ]
        )

    if providers:
        lines.extend(["", "## Provider Coverage", ""])
        if isinstance(providers, dict):
            for pid, status in sorted(providers.items()):
                lines.append(f"- `{pid}`: status=`{status}`")
        elif isinstance(providers, list):
            for p in providers:
                if isinstance(p, dict):
                    lines.append(
                        f"- `{p.get('provider_id')}`: enabled=`{p.get('enabled')}`, status=`{(p.get('health') or {}).get('status')}`"
                    )
                else:
                    lines.append(f"- `{p}`")

    lines.extend(["", "## Known Limitations", ""])
    for lim in limitations:
        lines.append(f"- {lim}")
    return "\n".join(lines) + "\n"


def render_standalone_html_report(payload: dict[str, Any]) -> str:
    """Render a self-contained, XSS-safe, zero-external-asset standalone HTML report."""
    safe = redact_data(payload)
    esc = lambda v: html.escape(str(v if v is not None else ""), quote=True)  # noqa: E731

    site = esc(safe.get("site_id") or (safe.get("website_profile") or {}).get("website_url", "unknown"))
    findings = safe.get("findings") or []
    drift_alerts = (safe.get("drift_comparison") or {}).get("alerts") or []
    limitations = safe.get("known_limitations") or [
        "Observed facts are strictly separated from heuristic recommendations; missing providers are never fabricated."
    ]

    finding_rows = []
    for f in findings:
        finding_rows.append(
            "<tr>"
            f"<td><code>{esc(f.get('finding_id'))}</code></td>"
            f"<td>{esc(f.get('severity'))}</td>"
            f"<td>{esc(f.get('confidence'))}</td>"
            f"<td><code>{esc(f.get('category'))}</code></td>"
            f"<td><code>{esc(f.get('affected_url'))}</code></td>"
            f"<td>{esc(f.get('finding_title'))}</td>"
            "</tr>"
        )
    findings_html = (
        "<table><thead><tr><th>ID</th><th>Severity</th><th>Confidence</th><th>Category</th><th>URL</th><th>Title</th></tr></thead>"
        f"<tbody>{''.join(finding_rows)}</tbody></table>"
        if finding_rows
        else "<p>No findings recorded.</p>"
    )

    alert_items = "".join(
        f"<li><strong>[{esc(a.get('level'))}]</strong> <code>{esc(a.get('category'))}</code> "
        f"({esc(a.get('target'))}): {esc(a.get('summary'))}</li>"
        for a in drift_alerts
    )
    alerts_html = f"<ul>{alert_items}</ul>" if alert_items else "<p>No drift alerts.</p>"
    lim_html = "".join(f"<li>{esc(item)}</li>" for item in limitations)
    cs_html = ""
    cs = safe.get("content_signals_summary")
    if isinstance(cs, dict):
        dc = cs.get("date_context") or {}
        sd = cs.get("structured_data") or {}
        cs_html = (
            "  <h2>Date Context &amp; Structured Data Signals</h2>\n  <ul>"
            f"<li><strong>Explicit Date Context:</strong> {esc(dc.get('pages_with_explicit_date_context', 0))}/"
            f"{esc(dc.get('pages_evaluated', 0))} pages &mdash; {esc(dc.get('note', ''))}</li>"
            f"<li><strong>Structured Data Presence:</strong> {esc(sd.get('pages_with_structured_data', 0))}/"
            f"{esc(sd.get('pages_evaluated', 0))} pages (Valid JSON-LD: {esc(sd.get('valid_jsonld_entities', 0))}, "
            f"Invalid: {esc(sd.get('invalid_jsonld_entities', 0))}) &mdash; {esc(sd.get('note', ''))}</li>"
            "</ul>\n"
        )

    return (
        "<!doctype html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "  <meta charset=\"utf-8\">\n"
        "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "  <meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline';\">\n"
        f"  <title>Optivance Report — {site}</title>\n"
        "  <style>"
        "body{font-family:system-ui,-apple-system,sans-serif;max-width:1080px;margin:2rem auto;padding:0 1rem;color:#111;background:#fafafa;}"
        "h1,h2{border-bottom:1px solid #ddd;padding-bottom:.3rem;}"
        "table{border-collapse:collapse;width:100%;background:#fff;margin:1rem 0;}"
        "th,td{border:1px solid #ddd;padding:.5rem;text-align:left;font-size:.9rem;}"
        "th{background:#f2f4f8;}code{background:#eef;padding:.1rem .3rem;border-radius:3px;}"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        f"  <h1>Optivance Intelligence Report</h1>\n"
        f"  <p><strong>Target:</strong> <code>{site}</code> | <strong>Findings:</strong> {len(findings)} | <strong>Drift Alerts:</strong> {len(drift_alerts)}</p>\n"
        f"  <h2>Findings</h2>\n  {findings_html}\n"
        f"  <h2>Monitoring &amp; Drift Alerts</h2>\n  {alerts_html}\n"
        f"{cs_html}"
        f"  <h2>Known Limitations</h2>\n  <ul>{lim_html}</ul>\n"
        "</body>\n"
        "</html>\n"
    )
