"""Project comparison: every client side by side, and each client's progress over the months (stdlib only)."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from scripts.agency.store import read_json
from scripts.agency.tasks import TaskStore
from scripts.reporting.branding import Brand

_PERIOD = re.compile(r"^\d{4}-\d{2}$")


def compare_projects(out_dir: str | Path, *, names: dict[str, str] | None = None) -> dict[str, Any]:
    """Read ``<out>/<client>/<YYYY-MM>/summary.json`` for every client; nothing is re-crawled."""
    projects = []
    root = Path(out_dir)
    if not root.is_dir():
        raise ValueError(f"Folder not found: {root}")
    for cdir in sorted(p for p in root.iterdir() if p.is_dir()):
        history = []
        for d in sorted(p for p in cdir.iterdir() if p.is_dir() and _PERIOD.match(p.name)):
            s = read_json(d / "summary.json", None)
            if s:
                sc = s.get("severity_counts") or {}
                history.append({"period": d.name, "health_index": s.get("health_index"),
                                "health_method": int(s.get("health_method") or 1), "critical": sc.get("Critical", 0),
                                "high": sc.get("High", 0), "indexable_pages": s.get("indexable_pages"),
                                "pages_crawled": s.get("pages_crawled"), "ai_readiness_score": s.get("ai_readiness_score")})
        if not history:
            continue
        last = history[-1]
        # The scoring method changed after v1.5.1-beta.1: only months scored the same way are compared.
        same = [h for h in history if h["health_method"] == last["health_method"] and h["health_index"] is not None]
        tasks = TaskStore(cdir / "tasks.json").summary() if (cdir / "tasks.json").is_file() else None
        projects.append({
            "id": cdir.name, "name": (names or {}).get(cdir.name, cdir.name), "latest": last, "history": history,
            "health_change_since_first": round(same[-1]["health_index"] - same[0]["health_index"], 1) if len(same) > 1 else None,
            "health_change_last_month": (round(last["health_index"] - history[-2]["health_index"], 1)
                                         if len(same) > 1 and history[-2] in same and last in same else None),
            "tasks": tasks,
        })
    projects.sort(key=lambda p: (101 if p["latest"]["health_index"] is None else p["latest"]["health_index"], p["id"]))
    newest = max((p["latest"]["period"] for p in projects), default=None)
    for p in projects:
        p["outdated"] = p["latest"]["period"] != newest
    return {"projects": projects, "newest_period": newest,
            "note": "Sites differ in size and crawl limits: compare each client mainly with its own past."}


def sparkline(values: list[float], *, color: str) -> str:
    """Health history on a fixed 0-100 scale, so two clients' lines can be compared."""
    if len(values) < 2:
        return ""
    step = 110 / (len(values) - 1)
    pts = [(5 + i * step, 33 - max(0.0, min(100.0, v)) * 0.28) for i, v in enumerate(values)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return (f'<svg width="120" height="38" viewBox="0 0 120 38" role="img" aria-label="{html.escape(" → ".join(f"{v:g}" for v in values))}">'
            f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2"/>'
            f'<circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="3" fill="{color}"/></svg>')


def render_comparison_html(cmp: dict[str, Any], *, brand: Brand, language: str = "ar") -> str:
    ar = language == "ar"
    e = lambda v: html.escape(str("—" if v is None else v), quote=True)  # noqa: E731
    title = "مقارنة المشاريع" if ar else "Project comparison"
    heads = (["العميل", "الصحة", "آخر شهر", "من البداية", "التطور", "حرجة", "عالية", "مهام مفتوحة", "متأخرة", "خلصت"] if ar else
             ["Client", "Health", "Last month", "Since first", "Trend", "Critical", "High", "Open tasks", "Overdue", "Done"])

    def delta(v: float | None) -> str:
        if v is None:
            return "—"
        cls = "same" if v == 0 else ("good" if v > 0 else "bad")
        return f'<span class="{cls}">{"▲" if v > 0 else "▼" if v < 0 else "±"} {abs(v):g}</span>'

    rows = []
    for p in cmp["projects"]:
        l, t = p["latest"], p["tasks"]
        old = f'<br><small class="bad">{e(l["period"])}</small>' if p["outdated"] else ""
        rows.append("<tr>" + "".join(f"<td>{c}</td>" for c in [
            f"<strong>{e(p['name'])}</strong>{old}", f"<strong>{e(l['health_index'])}</strong>",
            delta(p["health_change_last_month"]), delta(p["health_change_since_first"]),
            sparkline([h["health_index"] for h in p["history"]
                       if h["health_method"] == l["health_method"] and h["health_index"] is not None], color=brand.accent), e(l["critical"]), e(l["high"]),
            e(t["open"] + t["in_progress"]) if t else "—", e(t["overdue"]) if t else "—", e(t["done"]) if t else "—"]) + "</tr>")
    note = ("المواقع بتختلف في الحجم وحدود الفحص، فقارن كل عميل بنفسه الأول." if ar else cmp["note"])
    return f"""<!doctype html><html lang="{'ar' if ar else 'en'}" dir="{'rtl' if ar else 'ltr'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: https:; style-src 'unsafe-inline';">
<title>{e(title)}</title><style>
body{{font-family:'Segoe UI',Tahoma,Arial,sans-serif;margin:0;color:#111}}.w{{max-width:1100px;margin:auto;padding:28px}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid {brand.accent};padding-bottom:12px}}
.t{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;margin-top:20px;font-size:14px}}
th,td{{padding:9px;border-bottom:1px solid #eee;text-align:start;vertical-align:middle}}th{{background:#f5f5f5}}
.good{{color:#0a7d32}}.bad{{color:#b00020}}.same{{color:#777}}{brand.css()}@page{{size:A4 landscape;margin:12mm}}</style></head>
<body><div class="w"><div class="top"><h1>{e(title)}</h1>{brand.logo_html()}</div>
<div class="t"><table><thead><tr>{''.join(f'<th>{e(h)}</th>' for h in heads)}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>{e(note)}</p>{brand.footer_html(language)}</div></body></html>"""
