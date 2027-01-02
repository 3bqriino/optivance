"""Multi-site client portfolio: audit 10-20+ client sites in one run, compare each with its
previous report, and produce white-label HTML/PDF reports plus an agency overview (stdlib only).

Sites run one after another (never in parallel) with their own crawl budgets, and one failing
site never stops the others.

Output layout::

    <out>/<client-id>/<YYYY-MM>/audit.json        raw technical audit
    <out>/<client-id>/<YYYY-MM>/summary.json      numbers used for next month's comparison
    <out>/<client-id>/<YYYY-MM>/report.html|pdf   white-label client report
    <out>/<client-id>/watch/...                   change-monitoring snapshots
    <out>/portfolio-<YYYY-MM>.html|json           agency overview of every client
"""

from __future__ import annotations

import datetime as _dt
import html
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from scripts.agency.tasks import TaskStore
from scripts.reporting.branding import Brand, safe_color
from scripts.reporting.prioritize import comparable_health
from scripts.reporting.client_report import (
    build_report_model,
    html_to_pdf,
    logo_data_uri,
    render_client_report_html,
)

PORTFOLIO_VERSION = "1.0.0"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

EXAMPLE_CONFIG: dict[str, Any] = {
    "agency": {"name": "Your Agency", "logo": "assets/agency-logo.png", "accent_color": "#111111",
               "heading_color": "#111111", "email": "hello@example.com", "phone": "", "website": "https://example.com",
               "address": ""},
    "report": {"language": "ar", "formats": ["html", "pdf"], "show_powered_by": False, "include_tasks": False},
    "defaults": {"max_pages": 100, "max_depth": 3, "max_seconds": 300, "ai_readiness": True},
    "clients": [
        {"id": "client-one", "name": "Client One", "url": "https://example.com/", "logo": "",
         "important_urls": ["https://example.com/services/"], "max_pages": 150},
        {"id": "client-two", "name": "Client Two", "url": "https://example.org/"},
    ],
}


def load_config(path: str | Path) -> dict[str, Any]:
    cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(cfg, dict) or not isinstance(cfg.get("clients"), list) or not cfg["clients"]:
        raise ValueError("Config must be an object with a non-empty 'clients' list.")
    seen: set[str] = set()
    base = Path(path).resolve().parent
    for c in cfg["clients"]:
        cid = str(c.get("id") or "").strip().lower()
        if not _ID_RE.match(cid):
            raise ValueError(f"Client id {cid!r} must be lowercase letters, digits, '-' or '_' (max 64).")
        if cid in seen:
            raise ValueError(f"Duplicate client id {cid!r}.")
        if not str(c.get("url") or "").startswith(("http://", "https://")):
            raise ValueError(f"Client {cid!r} needs an http(s) 'url'.")
        seen.add(cid)
        c["id"] = cid
        for key in ("logo",):
            if c.get(key) and not str(c[key]).startswith("https://") and not Path(c[key]).is_absolute():
                c[key] = str(base / c[key])
    agency = cfg.setdefault("agency", {})
    if agency.get("logo") and not str(agency["logo"]).startswith("https://") and not Path(agency["logo"]).is_absolute():
        agency["logo"] = str(base / agency["logo"])
    return cfg


def _period(today: _dt.date | None = None) -> str:
    d = today or _dt.date.today()
    return f"{d.year:04d}-{d.month:02d}"


def previous_summary(client_dir: Path, period: str) -> dict[str, Any] | None:
    if not client_dir.exists():
        return None
    earlier = sorted(p for p in client_dir.iterdir() if p.is_dir() and re.match(r"^\d{4}-\d{2}$", p.name) and p.name < period)
    for d in reversed(earlier):
        f = d / "summary.json"
        if f.is_file():
            return json.loads(f.read_text(encoding="utf-8"))
    return None


AuditRunner = Callable[..., Any]


def run_portfolio(
    config: dict[str, Any],
    out_dir: str | Path,
    *,
    only: list[str] | None = None,
    period: str | None = None,
    audit_runner: AuditRunner | None = None,
    allow_local_targets: bool = False,
    progress: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    from scripts.ai_visibility.ai_discoverability import analyze_ai_discoverability
    from scripts.monitoring.site_watch import run_watch
    from scripts.reporting.technical_audit import run_technical_audit

    runner = audit_runner or run_technical_audit
    out = Path(out_dir)
    period = period or _period()
    agency = config.get("agency") or {}
    rcfg = config.get("report") or {}
    defaults = config.get("defaults") or {}
    formats = set(rcfg.get("formats") or ["html"])
    language = rcfg.get("language") or "ar"
    say = progress or (lambda _m: None)
    brand = Brand.from_config(agency, show_powered_by=bool(rcfg.get("show_powered_by", False)))

    results: list[dict[str, Any]] = []
    for c in config["clients"]:
        if only and c["id"] not in only:
            continue
        say(f"[{c['id']}] auditing {c['url']}")
        cdir = out / c["id"]
        pdir = cdir / period
        pdir.mkdir(parents=True, exist_ok=True)
        entry: dict[str, Any] = {"id": c["id"], "name": c.get("name") or c["id"], "url": c["url"]}
        try:
            audit = runner(
                c["url"],
                max_pages=int(c.get("max_pages") or defaults.get("max_pages") or 100),
                max_depth=int(c.get("max_depth") or defaults.get("max_depth") or 3),
                sitemap_urls=list(c.get("sitemaps") or []),
                max_requests=int(c.get("max_requests") or defaults.get("max_requests") or
                                 2 * int(c.get("max_pages") or defaults.get("max_pages") or 100) + 30),
                max_execution_seconds=float(c.get("max_seconds") or defaults.get("max_seconds") or 300),
                allow_local_targets=allow_local_targets,
                extra_seed_urls=list(c.get("important_urls") or []),
            )
            audit_dict = audit.to_dict()
            meta = audit_dict.get("crawl_metadata") or {}
            if meta.get("seed_policy_blocked"):
                raise RuntimeError(f"URL blocked by safety policy ({meta.get('seed_block_reason')}).")
            if not any(r.get("http_status") == 200 for r in audit_dict.get("url_inventory") or []):
                raise RuntimeError(f"No page could be fetched ({meta.get('unread_reason') or meta.get('stopped_reason')}).")
            (pdir / "audit.json").write_text(json.dumps(audit_dict, ensure_ascii=False, indent=1), encoding="utf-8")
            disc = None
            if c.get("ai_readiness", defaults.get("ai_readiness", True)) and getattr(audit, "crawl", None) is not None:
                disc = analyze_ai_discoverability(audit.crawl)
                (pdir / "ai-readiness.json").write_text(json.dumps(disc, ensure_ascii=False, indent=1), encoding="utf-8")
            watch = None
            if getattr(audit, "crawl", None) is not None:
                watch = run_watch(audit, cdir / "watch", important_urls=list(c.get("important_urls") or []))
            tracker = None
            if c.get("ai_tracker_store") and Path(c["ai_tracker_store"]).is_file():
                from scripts.ai_visibility.ai_tracker import build_tracker_report, load_store

                tracker = build_tracker_report(load_store(c["ai_tracker_store"]), site=c["url"],
                                               brand_names=list(c.get("brand_names") or []))
            prev = previous_summary(cdir, period)
            model = build_report_model(audit_dict, previous_summary=prev, discoverability=disc, tracker=tracker, watch=watch)
            model["summary"]["report_date"] = _dt.date.today().isoformat()
            store = TaskStore(cdir / "tasks.json")
            entry["tasks_synced"] = store.sync(audit_dict.get("findings") or [])
            store.save()
            (pdir / "summary.json").write_text(json.dumps(model["summary"], ensure_ascii=False, indent=1), encoding="utf-8")
            page = render_client_report_html(
                model,
                client_name=entry["name"],
                brand=brand,
                tasks=store.list() if rcfg.get("include_tasks") else None,
                client_logo=c.get("logo"),
                language=c.get("language") or language,
                report_date=_dt.date.today().isoformat(),
            )
            html_path = pdir / "report.html"
            html_path.write_text(page, encoding="utf-8")
            entry["report_html"] = str(html_path)
            if "pdf" in formats:
                pdf = html_to_pdf(html_path, pdir / "report.pdf")
                entry["report_pdf"] = pdf.get("pdf")
                entry["pdf_status"] = pdf["status"]
            s = model["summary"]
            ch = model.get("changes") or {}
            entry.update(
                {
                    "status": "ok",
                    "health_index": s["health_index"],
                    "previous_health_index": comparable_health(prev),
                    "severity_counts": s["severity_counts"],
                    "indexable_pages": s["indexable_pages"],
                    "pages_crawled": s["pages_crawled"],
                    "new_issues": len(ch.get("new") or []),
                    "resolved_issues": len(ch.get("resolved") or []),
                    "has_previous": prev is not None,
                    "watch_alerts": (watch or {}).get("summary"),
                    "ai_readiness_score": s.get("ai_readiness_score"),
                    "crawl_stopped_reason": (audit_dict.get("crawl_metadata") or {}).get("stopped_reason"),
                }
            )
        except Exception as exc:  # noqa: BLE001 - one client must never stop the portfolio
            entry.update({"status": "failed", "error": f"{type(exc).__name__}: {exc}"[:400]})
        say(f"[{c['id']}] {entry['status']}")
        results.append(entry)

    order = {"failed": -1}
    results.sort(key=lambda e: (order.get(e["status"], 0),
                                -((e.get("severity_counts") or {}).get("Critical", 0)),
                                -((e.get("severity_counts") or {}).get("High", 0)),
                                e.get("health_index") if e.get("health_index") is not None else 101))
    overview = {
        "portfolio_version": PORTFOLIO_VERSION,
        "period": period,
        "agency": agency.get("name", ""),
        "clients_total": len(results),
        "clients_ok": sum(1 for r in results if r["status"] == "ok"),
        "clients_with_critical": sum(1 for r in results if (r.get("severity_counts") or {}).get("Critical")),
        "clients": results,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / f"portfolio-{period}.json").write_text(json.dumps(overview, ensure_ascii=False, indent=1), encoding="utf-8")
    ov_html = out / f"portfolio-{period}.html"
    ov_html.write_text(render_portfolio_html(overview, agency_logo=agency.get("logo"), language=language,
                                             accent_color=agency.get("accent_color") or "#111111", out_dir=out),
                       encoding="utf-8")
    overview["overview_html"] = str(ov_html)
    if "pdf" in formats:
        overview["overview_pdf"] = html_to_pdf(ov_html, out / f"portfolio-{period}.pdf").get("pdf")
    return overview


def render_portfolio_html(overview: dict[str, Any], *, agency_logo: str | None, language: str,
                          accent_color: str, out_dir: Path) -> str:
    ar = language == "ar"
    e = lambda v: html.escape(str(v if v is not None else ""), quote=True)  # noqa: E731
    t = {
        "title": "نظرة عامة على العملاء" if ar else "Client portfolio overview",
        "client": "العميل" if ar else "Client", "health": "الصحة" if ar else "Health",
        "crit": "حرجة" if ar else "Critical", "high": "عالية" if ar else "High",
        "new": "جديدة" if ar else "New", "res": "اتحلت" if ar else "Resolved",
        "idx": "قابلة للفهرسة" if ar else "Indexable", "alerts": "تنبيهات" if ar else "Alerts",
        "report": "التقرير" if ar else "Report", "failed": "فشل الفحص" if ar else "Audit failed",
        "period": "الفترة" if ar else "Period",
    }
    rows = []
    for r in overview["clients"]:
        if r["status"] != "ok":
            rows.append(f"<tr class='fail'><td>{e(r['name'])}</td><td colspan='7'>{e(t['failed'])}: {e(r.get('error'))}</td></tr>")
            continue
        sc = r.get("severity_counts") or {}
        hi, ph = r.get("health_index"), r.get("previous_health_index")
        delta = ""
        if ph is not None:
            d = round(hi - ph, 1)
            delta = f" <small class='{'good' if d >= 0 else 'bad'}'>{'▲' if d > 0 else ('▼' if d < 0 else '±')}{abs(d):g}</small>"
        wa = r.get("watch_alerts") or {}
        try:
            rel = Path(r["report_html"]).resolve().relative_to(out_dir.resolve()).as_posix()
        except (KeyError, ValueError):
            rel = ""
        link = f"<a href='{e(rel)}'>{e(t['report'])}</a>" if rel else ""
        rows.append(
            f"<tr><td><strong>{e(r['name'])}</strong><br><code>{e(r['url'])}</code></td>"
            f"<td>{e(hi)}{delta}</td><td class='c'>{e(sc.get('Critical', 0))}</td><td class='h'>{e(sc.get('High', 0))}</td>"
            f"<td>{e(r.get('new_issues'))}</td><td>{e(r.get('resolved_issues'))}</td><td>{e(r.get('indexable_pages'))}</td>"
            f"<td>{e(wa.get('CRITICAL', 0))} / {e(wa.get('WARNING', 0))}</td>"
            f"<td>{link}</td></tr>"
        )
    logo = logo_data_uri(agency_logo)
    logo_html = f"<img src='{e(logo)}' style='max-height:44px' alt=''>" if logo else ""
    accent = safe_color(accent_color, "#111111")
    return f"""<!doctype html><html lang="{e(language)}" dir="{'rtl' if ar else 'ltr'}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: https:; style-src 'unsafe-inline';">
<title>{e(t['title'])} — {e(overview['period'])}</title>
<style>body{{font-family:'Segoe UI',Tahoma,Arial,sans-serif;margin:0;color:#111}}.w{{max-width:1100px;margin:auto;padding:28px}}
header{{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid {accent};padding-bottom:12px}}
table{{width:100%;border-collapse:collapse;margin-top:20px;font-size:14px}}th,td{{padding:8px;border-bottom:1px solid #eee;text-align:start;vertical-align:top}}
th{{background:#f5f5f5}}.c{{color:#b00020;font-weight:700}}.h{{color:#c25400;font-weight:700}}.good{{color:#0a7d32}}.bad{{color:#b00020}}
tr.fail td{{color:#b00020}}code{{font-size:12px}}@page{{size:A4 landscape;margin:12mm}}</style></head>
<body><div class="w"><header><div><h1 style="margin:0">{e(t['title'])}</h1><div>{e(overview['agency'])} · {e(t['period'])}: {e(overview['period'])}</div></div>{logo_html}</header>
<table><thead><tr><th>{e(t['client'])}</th><th>{e(t['health'])}</th><th>{e(t['crit'])}</th><th>{e(t['high'])}</th><th>{e(t['new'])}</th>
<th>{e(t['res'])}</th><th>{e(t['idx'])}</th><th>{e(t['alerts'])}</th><th></th></tr></thead><tbody>{''.join(rows)}</tbody></table>
</div></body></html>"""
