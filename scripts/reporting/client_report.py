"""White-label client SEO reports: standalone HTML (Arabic RTL or English) and PDF (stdlib only).

PDF export prints the same HTML through a locally installed Chromium-family browser
(Microsoft Edge, Google Chrome, Chromium) in headless mode, so Arabic text shapes correctly.
When no such browser exists, the HTML report is still produced and can be printed from any
browser ("Save as PDF").
"""

from __future__ import annotations

import base64
import html
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from scripts.core.redaction import redact_data
from scripts.reporting.branding import Brand, readable_on, strip_tool_name
from scripts.reporting.prioritize import comparable_health, finding_key, health_index, normalize_key, prioritize_findings

MAX_LOGO_BYTES = 600_000
_LOGO_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml",
              ".webp": "image/webp", ".gif": "image/gif"}

LABELS = {
    "en": {
        "dir": "ltr", "report": "SEO Report", "prepared_for": "Prepared for", "prepared_by": "Prepared by",
        "date": "Date", "site": "Website", "health": "Health index", "pages": "Pages crawled",
        "indexable": "Indexable pages", "critical": "Critical", "high": "High", "medium": "Medium", "low": "Low",
        "info": "Info", "vs_last": "vs previous report", "priorities": "Top priorities", "why": "Why it matters",
        "fix": "How to fix", "verify": "How to verify", "affected": "Affected", "all_issues": "All issues",
        "changes": "Changes since the previous report", "new_issues": "New issues", "resolved": "Resolved issues",
        "no_prev": "This is the first report; changes will appear from the next one.",
        "ai": "AI answer engines (ChatGPT, Gemini…)", "ai_ready": "Readiness (can they read and quote the site?)",
        "ai_observed": "Observed citations (recorded tests)", "not_tracked": "Not tracked yet",
        "limits": "Notes & limitations", "priority": "Priority", "issue": "Issue", "urls": "URLs",
        "monitor": "Monitoring alerts", "none": "None", "tasks": "Work plan", "status": "Status", "owner": "Owner",
        "due": "Due", "st_open": "Open", "st_in_progress": "In progress", "st_done": "Done", "st_wont_fix": "Won't fix",
        "lim1": "Findings come from a bounded crawl of public pages; they are observations, not ranking or traffic data.",
        "lim2": "The health index and priorities are internal heuristics to order the work.",
    },
    "ar": {
        "dir": "rtl", "report": "تقرير SEO", "prepared_for": "مُعد لـ", "prepared_by": "إعداد",
        "date": "التاريخ", "site": "الموقع", "health": "مؤشر صحة الموقع", "pages": "الصفحات المفحوصة",
        "indexable": "صفحات قابلة للفهرسة", "critical": "حرجة", "high": "عالية", "medium": "متوسطة", "low": "منخفضة",
        "info": "معلومة", "vs_last": "مقارنة بالتقرير السابق", "priorities": "أهم الأولويات", "why": "ليه مهمة",
        "fix": "طريقة الإصلاح", "verify": "إزاي تتأكد", "affected": "الصفحات المتأثرة", "all_issues": "كل المشاكل",
        "changes": "التغييرات من التقرير اللي فات", "new_issues": "مشاكل جديدة", "resolved": "مشاكل اتحلت",
        "no_prev": "ده أول تقرير؛ المقارنة هتظهر من التقرير الجاي.",
        "ai": "محركات الإجابة بالذكاء الاصطناعي (ChatGPT وGemini…)",
        "ai_ready": "الجاهزية (هل يقدروا يقروا الموقع ويستشهدوا بيه؟)",
        "ai_observed": "الظهور الفعلي (اختبارات مسجلة)", "not_tracked": "لسه ما اتتبعش",
        "limits": "ملاحظات وحدود", "priority": "الأولوية", "issue": "المشكلة", "urls": "روابط",
        "monitor": "تنبيهات المتابعة", "none": "لا يوجد", "tasks": "خطة العمل", "status": "الحالة", "owner": "المسؤول",
        "due": "الميعاد", "st_open": "مفتوحة", "st_in_progress": "شغالين عليها", "st_done": "خلصت", "st_wont_fix": "مش هتتعمل",
        "lim1": "النتائج من فحص محدود للصفحات العامة؛ هي ملاحظات وليست بيانات ترتيب أو زيارات.",
        "lim2": "مؤشر الصحة والأولويات مؤشرات داخلية لترتيب الشغل.",
    },
}


def logo_data_uri(path_or_url: str | None) -> str | None:
    """Embed a local logo as a data URI; https URLs are referenced as-is; anything else is dropped."""
    if not path_or_url:
        return None
    v = path_or_url.strip()
    if v.startswith("https://"):
        return v
    p = Path(v)
    mime = _LOGO_MIME.get(p.suffix.lower())
    if not mime or not p.is_file() or p.stat().st_size > MAX_LOGO_BYTES:
        return None
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode('ascii')}"


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _delta(cur: float | int | None, prev: float | int | None, *, higher_is_better: bool) -> str:
    if cur is None or prev is None:
        return ""
    d = round(cur - prev, 1)
    if d == 0:
        return '<span class="d same">±0</span>'
    good = (d > 0) == higher_is_better
    arrow = "▲" if d > 0 else "▼"
    return f'<span class="d {"good" if good else "bad"}">{arrow} {abs(d):g}</span>'


def build_report_model(
    audit: dict[str, Any],
    *,
    previous_summary: dict[str, Any] | None = None,
    discoverability: dict[str, Any] | None = None,
    tracker: dict[str, Any] | None = None,
    watch: dict[str, Any] | None = None,
) -> dict[str, Any]:
    findings = prioritize_findings(list(audit.get("findings") or []))
    hi = health_index(findings)
    inv = audit.get("url_inventory") or []
    meta = audit.get("crawl_metadata") or {}
    # No page read means no evidence: the score is unknown, never a perfect 100.
    unread = bool(inv) and not any(r.get("http_status") == 200 for r in inv)
    summary = {
        "site": (audit.get("website_profile") or {}).get("website_url") or meta.get("seed_url"),
        "health_index": None if unread else hi["health_index"],
        "health_method": hi["method_version"],
        "severity_counts": hi["severity_counts"],
        "pages_crawled": meta.get("pages_processed") or len(inv),
        "indexable_pages": sum(1 for r in inv if r.get("indexability") == "indexable" and r.get("http_status") == 200),
        "finding_keys": sorted({finding_key(f) for f in findings}),
        "finding_titles": {finding_key(f): f.get("finding_title") for f in findings},
        "ai_readiness_score": (discoverability or {}).get("readiness_score"),
        "ai_citation_rate": ((tracker or {}).get("overall") or {}).get("citation_rate"),
    }
    changes = None
    if previous_summary:
        # Older summaries stored raw titles; normalizing both sides keeps them comparable.
        prev_raw = previous_summary.get("finding_keys") or []
        prev_titles = previous_summary.get("finding_titles") or {normalize_key(k): k.split("|", 1)[-1] for k in prev_raw}
        prev_keys = {normalize_key(k) for k in prev_raw}
        cur_keys = set(summary["finding_keys"])
        changes = {
            "new": sorted(str(summary["finding_titles"][k]) for k in cur_keys - prev_keys),
            "resolved": sorted(str(prev_titles.get(k) or k.split("|", 1)[-1]) for k in prev_keys - cur_keys),
            "previous": previous_summary,
        }
    return {"summary": summary, "findings": findings, "changes": changes,
            "discoverability": discoverability, "tracker": tracker, "watch": watch}


def render_client_report_html(
    model: dict[str, Any],
    *,
    client_name: str,
    agency_name: str = "",
    agency_logo: str | None = None,
    client_logo: str | None = None,
    language: str = "ar",
    report_date: str = "",
    accent_color: str = "#111111",
    show_powered_by: bool = True,
    max_priorities: int = 10,
    brand: Brand | None = None,
    tasks: list[dict[str, Any]] | None = None,
) -> str:
    L = LABELS["ar" if language == "ar" else "en"]
    s = model["summary"]
    prev = (model.get("changes") or {}).get("previous") or {}
    findings = redact_data(model["findings"])
    brand = brand or Brand.from_config({"name": agency_name, "logo": agency_logo, "accent_color": accent_color},
                                       show_powered_by=show_powered_by)
    accent, agency_name = brand.accent, brand.name
    if not brand.show_powered_by:
        findings = [{**f, **{k: strip_tool_name(str(f.get(k) or "")) for k in
                             ("finding_title", "description", "recommendation", "verification_method")}} for f in findings]
    a_logo = logo_data_uri(brand.logo)
    c_logo = logo_data_uri(client_logo)
    sc = s["severity_counts"]
    psc = prev.get("severity_counts") or {}

    def card(label: str, value: Any, delta: str = "", cls: str = "") -> str:
        return f'<div class="card {cls}"><div class="v">{_esc(value)}</div><div class="l">{_esc(label)}</div>{delta}</div>'

    cards = "".join([
        card(L["health"], "—" if s["health_index"] is None else s["health_index"], _delta(s["health_index"], comparable_health(prev), higher_is_better=True), "big"),
        card(L["pages"], s["pages_crawled"]),
        card(L["indexable"], s["indexable_pages"], _delta(s["indexable_pages"], prev.get("indexable_pages"), higher_is_better=True)),
        card(L["critical"], sc.get("Critical", 0), _delta(sc.get("Critical", 0), psc.get("Critical") if prev else None, higher_is_better=False), "crit"),
        card(L["high"], sc.get("High", 0), _delta(sc.get("High", 0), psc.get("High") if prev else None, higher_is_better=False), "high"),
        card(L["medium"], sc.get("Medium", 0)),
        card(L["low"], sc.get("Low", 0) + sc.get("Informational", 0)),
    ])

    def samples(f: dict[str, Any]) -> list[str]:
        mv = ((f.get("evidence") or {}).get("measured_values") or {})
        urls = mv.get("sample_urls") or ([f.get("affected_url")] if f.get("affected_url") not in (None, "sitewide") else [])
        return [str(u) for u in urls][:5]

    prio_html = []
    for f in [x for x in findings if x["priority"] in {"P1", "P2"}][:max_priorities] or findings[:min(5, len(findings))]:
        urls = "".join(f"<li><code>{_esc(u)}</code></li>" for u in samples(f))
        prio_html.append(
            f'<article class="issue sev-{_esc(str(f.get("severity")).lower())}">'
            f'<header><span class="pill">{_esc(f["priority"])}</span> <span class="sev">{_esc(f.get("severity"))}</span>'
            f'<h3 dir="auto">{_esc(f.get("finding_title"))}</h3></header>'
            f'<p><strong>{_esc(L["why"])}:</strong> <span dir="auto">{_esc(f.get("description"))}</span></p>'
            f'<p><strong>{_esc(L["fix"])}:</strong> <span dir="auto">{_esc(f.get("recommendation"))}</span></p>'
            f'<p><strong>{_esc(L["verify"])}:</strong> <span dir="auto">{_esc(f.get("verification_method"))}</span></p>'
            + (f'<p><strong>{_esc(L["affected"])} ({_esc(f.get("affected_url_count") or 1)}):</strong></p><ul class="urls">{urls}</ul>' if urls else "")
            + "</article>"
        )

    rows = "".join(
        f"<tr><td><span class='pill'>{_esc(f['priority'])}</span></td><td>{_esc(f.get('severity'))}</td>"
        f"<td dir='auto'>{_esc(f.get('finding_title'))}</td><td>{_esc(f.get('affected_url_count') or 1)}</td></tr>"
        for f in findings
    )
    all_html = (f"<table><thead><tr><th>{_esc(L['priority'])}</th><th>Severity</th><th>{_esc(L['issue'])}</th>"
                f"<th>{_esc(L['urls'])}</th></tr></thead><tbody>{rows}</tbody></table>") if rows else f"<p>{_esc(L['none'])}</p>"

    ch = model.get("changes")
    if ch:
        def lst(keys: list[str]) -> str:
            return "".join(f"<li>{_esc(k)}</li>" for k in keys[:30]) or f"<li>{_esc(L['none'])}</li>"
        changes_html = (f"<div class='cols'><div><h3>{_esc(L['new_issues'])} ({len(ch['new'])})</h3><ul>{lst(ch['new'])}</ul></div>"
                        f"<div><h3>{_esc(L['resolved'])} ({len(ch['resolved'])})</h3><ul>{lst(ch['resolved'])}</ul></div></div>")
    else:
        changes_html = f"<p>{_esc(L['no_prev'])}</p>"

    watch = model.get("watch") or {}
    watch_items = "".join(
        f"<li><strong>{_esc(a['level'])}</strong> {_esc(a['message'])} {('<code>' + _esc(a['url']) + '</code>') if a.get('url') else ''}</li>"
        for a in watch.get("alerts", []) if a["level"] in {"CRITICAL", "WARNING"}
    )
    watch_html = f"<h2>{_esc(L['monitor'])}</h2><ul>{watch_items}</ul>" if watch_items else ""

    disc, trk = model.get("discoverability"), model.get("tracker")
    ai_html = ""
    if disc or trk:
        ready = f"{disc['readiness_score']}/100" if disc else L["not_tracked"]
        if trk and trk.get("overall", {}).get("tests"):
            o = trk["overall"]
            observed = f"{o['tests_citing_site']} / {o['tests']}"
        else:
            observed = L["not_tracked"]
        prios = "".join(f"<li>{_esc(p['fix'])}</li>" for p in (disc or {}).get("priorities", [])[:6])
        ai_html = (f"<h2>{_esc(L['ai'])}</h2><div class='cards'>"
                   f"{card(L['ai_ready'], ready)}{card(L['ai_observed'], observed)}</div>"
                   + (f"<ul>{prios}</ul>" if prios else ""))

    head_logo = f'<img class="logo" src="{_esc(a_logo)}" alt="">' if a_logo else ""
    cli_logo = f'<img class="clogo" src="{_esc(c_logo)}" alt="">' if c_logo else ""
    powered = brand.footer_html(language)
    tasks_html = ""
    if tasks:
        t_rows = "".join(f"<tr><td><span class='pill'>{_esc(t['priority'])}</span></td><td dir='auto'>{_esc(t['title'])}</td>"
                         f"<td>{_esc(L['st_' + t['status']])}</td><td>{_esc(t.get('owner') or '—')}</td>"
                         f"<td>{_esc(t.get('due') or '—')}</td></tr>" for t in tasks[:40])
        tasks_html = (f"<h2>{_esc(L['tasks'])}</h2><table><thead><tr><th>{_esc(L['priority'])}</th><th>{_esc(L['issue'])}</th>"
                      f"<th>{_esc(L['status'])}</th><th>{_esc(L['owner'])}</th><th>{_esc(L['due'])}</th></tr></thead><tbody>{t_rows}</tbody></table>")
    font = ("'Segoe UI', Tahoma, 'Noto Sans Arabic', Arial, sans-serif" if language == "ar"
            else "system-ui, -apple-system, 'Segoe UI', Arial, sans-serif")
    return f"""<!doctype html>
<html lang="{_esc(language)}" dir="{L['dir']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: https:; style-src 'unsafe-inline';">
<title>{_esc(L['report'])} — {_esc(client_name)}</title>
<style>
:root{{--accent:{accent};}}
*{{box-sizing:border-box}}
body{{font-family:{font};color:#111;background:#fff;margin:0;line-height:1.55}}
.wrap{{max-width:1000px;margin:0 auto;padding:32px 28px}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid var(--accent);padding-bottom:16px;gap:16px}}
.logo{{max-height:48px;max-width:200px}} .clogo{{max-height:56px;max-width:180px}}
h1{{font-size:28px;margin:18px 0 4px}} h2{{font-size:20px;margin:32px 0 12px;border-bottom:1px solid #ddd;padding-bottom:6px}}
h3{{font-size:16px;margin:6px 0}}
.meta{{color:#555;font-size:14px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:18px 0}}
.card{{border:1px solid #e3e3e3;border-radius:10px;padding:12px}}
.card .v{{font-size:24px;font-weight:700}} .card.big .v{{font-size:32px;color:var(--accent)}}
.card .l{{font-size:12px;color:#666}} .card.crit .v{{color:#b00020}} .card.high .v{{color:#c25400}}
.d{{font-size:12px;font-weight:600}} .d.good{{color:#0a7d32}} .d.bad{{color:#b00020}} .d.same{{color:#777}}
.issue{{border:1px solid #e3e3e3;border-inline-start:5px solid #999;border-radius:8px;padding:12px 16px;margin:12px 0;break-inside:avoid}}
.issue.sev-critical{{border-inline-start-color:#b00020}} .issue.sev-high{{border-inline-start-color:#c25400}}
.issue.sev-medium{{border-inline-start-color:#b38f00}}
.pill{{display:inline-block;background:var(--accent);color:{readable_on(accent)};border-radius:20px;padding:0 10px;font-size:12px;font-weight:700}}
.sev{{font-size:12px;color:#555;margin-inline-start:6px}}
code{{direction:ltr;unicode-bidi:isolate}}
.urls code,td code{{font-size:12px;word-break:break-all}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border-bottom:1px solid #eee;padding:7px;text-align:start;vertical-align:top}}
th{{background:#f6f6f6}}
.cols{{display:grid;grid-template-columns:1fr 1fr;gap:20px}}
{brand.css()}
@page{{size:A4;margin:14mm}}
@media print{{.wrap{{padding:0}} h2{{break-after:avoid}} .card{{break-inside:avoid}}}}
</style>
</head>
<body><div class="wrap">
<div class="top"><div>{head_logo}<div class="meta">{_esc(L['prepared_by'])}: {_esc(agency_name)}</div></div>{cli_logo}</div>
<h1>{_esc(L['report'])} — {_esc(client_name)}</h1>
<div class="meta">{_esc(L['site'])}: <code>{_esc(s['site'])}</code> · {_esc(L['date'])}: {_esc(report_date)}</div>
<div class="cards">{cards}</div>
{('<div class="meta">' + _esc(L['vs_last']) + '</div>') if prev else ''}
<h2>{_esc(L['priorities'])}</h2>
{''.join(prio_html) or '<p>' + _esc(L['none']) + '</p>'}
<h2>{_esc(L['changes'])}</h2>
{changes_html}
{tasks_html}
{watch_html}
{ai_html}
<h2>{_esc(L['all_issues'])}</h2>
{all_html}
<h2>{_esc(L['limits'])}</h2>
<ul><li>{_esc(L['lim1'])}</li><li>{_esc(L['lim2'])}</li></ul>
{powered}
</div></body></html>
"""


def find_pdf_browser() -> str | None:
    """Locate a Chromium-family browser able to print HTML to PDF headlessly."""
    env = os.environ.get("OPTIVANCE_PDF_BROWSER")
    if env and Path(env).is_file():
        return env
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for c in candidates:
        if Path(c).is_file():
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    return None


def html_to_pdf(html_path: str | Path, pdf_path: str | Path, *, timeout: float = 120.0) -> dict[str, Any]:
    browser = find_pdf_browser()
    src, dst = Path(html_path).resolve(), Path(pdf_path).resolve()
    if browser is None:
        return {"status": "unavailable", "reason": "No Edge/Chrome/Chromium found; open the HTML and use Print → Save as PDF.",
                "html": str(src)}
    args = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--no-pdf-header-footer", f"--print-to-pdf={dst}", src.as_uri()]
    try:
        proc = subprocess.run(args, capture_output=True, timeout=timeout, check=False)  # noqa: S603 - fixed local binary
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "failed", "reason": type(exc).__name__, "html": str(src)}
    if dst.is_file() and dst.stat().st_size > 0:
        return {"status": "created", "pdf": str(dst), "browser": Path(browser).name}
    return {"status": "failed", "reason": (proc.stderr or b"").decode("utf-8", "replace")[-300:], "html": str(src)}
