"""Change impact: a timeline of every observed change on your site and which ones deserve a look (stdlib only).

Changes come from the snapshots ``monitor watch`` / ``clients run`` already saved, plus changes you log
yourself. Linking a change to performance needs the owner's Search Console rows with dates. Even then the
output is a before/after comparison next to the rest of the site, never proof of cause.
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from scripts.agency.store import now_iso, parse_day, read_json, write_json
from scripts.monitoring.site_watch import compare_watch_snapshots

ACCOUNT_MESSAGE_EN = (
    "To see what happened to clicks after a change, sign in to your Google Search Console account and export "
    "rows with date and page. The account is free and Optivance only reads the file you give it. Until then "
    "the performance part stays Unavailable; it is never estimated."
)
ACCOUNT_MESSAGE_AR = (
    "عشان تعرف الزيارات حصل فيها إيه بعد التغيير، لازم تدخل حسابك في Google Search Console وتصدّر ملف فيه "
    "التاريخ والصفحة. الحساب مجاني، والأداة بتقرا الملف اللي تديهولها بس. لحد ما تعمل كده الجزء ده هيفضل "
    "«غير متاح»، ومش هنحط مكانه رقم تقديري."
)
CAUSATION_NOTE = ("Before/after comparison, not proof of cause: season, news, other edits and Google updates can move "
                  "the same numbers.")
# Changes that can directly affect how a page ranks or whether it is indexed.
_WEIGHT = {"became_non_indexable": 100, "important_page_missing": 95, "page_status_changed": 90, "canonical_changed": 80,
           "important_page_redirects": 75, "indexable_pages_dropped": 70, "new_serious_finding": 65, "content_shrank": 60,
           "title_changed": 50, "h1_changed": 35, "new_broken_links": 30, "page_missing": 30, "logged": 40,
           "meta_description_changed": 15}


def _key(url: str) -> str:
    p = urlsplit(url)
    return f"{p.netloc.lower().removeprefix('www.')}{p.path.rstrip('/') or '/'}" + (f"?{p.query}" if p.query else "")


def log_change(store: str | Path, text: str, *, url: str | None = None, date: str | None = None) -> dict[str, Any]:
    """Record a change you made yourself (new template, rewritten page, campaign)."""
    if not text.strip():
        raise ValueError("Describe the change.")
    path = Path(store) / "changes.json"
    data = read_json(path, {"version": 1, "changes": []})
    entry = {"date": parse_day(date).isoformat() if date else now_iso()[:10], "url": url, "text": text.strip()}
    data["changes"].append(entry)
    write_json(path, data)
    return entry


def window_change(rows: list[dict[str, Any]], *, day: _dt.date, urls: set[str] | None, days: int, settle: int = 0,
                  metric: str = "clicks") -> dict[str, Any]:
    """Total of ``metric`` in ``days`` full days before and after ``day`` for ``urls`` (keys) vs every other page.

    The change day itself is excluded, and ``settle`` days after it are skipped. Returns ``status``
    "unavailable" unless the data covers both full windows.
    """
    dated = [(parse_day(r["date"]), _key(str(r["landing_page"])), float(r.get(metric) or 0)) for r in rows if r.get("date")]
    b0, b1 = day - _dt.timedelta(days=days), day - _dt.timedelta(days=1)
    a0 = day + _dt.timedelta(days=1 + settle)
    a1 = a0 + _dt.timedelta(days=days - 1)
    info: dict[str, Any] = {"metric": metric, "before": [b0.isoformat(), b1.isoformat()], "after": [a0.isoformat(), a1.isoformat()]}
    if not dated:
        return {**info, "status": "unavailable", "reason": "No rows with a date."}
    lo, hi = min(d for d, _, _ in dated), max(d for d, _, _ in dated)
    if lo > b0 or hi < a1:
        return {**info, "status": "unavailable", "reason": f"Data covers {lo} to {hi}; both full windows are needed."}

    def total(a: _dt.date, b: _dt.date, inside: bool) -> float:
        return sum(v for d, u, v in dated if a <= d <= b and ((urls is None or u in urls) == inside))

    def pct(x: float, y: float) -> float | None:
        return round(100 * (y - x) / x, 1) if x else None

    pb, pa = total(b0, b1, True), total(a0, a1, True)
    rb, ra = total(b0, b1, False), total(a0, a1, False)
    return {**info, "status": "ok", "pages_before": pb, "pages_after": pa, "pages_change_pct": pct(pb, pa),
            "rest_of_site_change_pct": pct(rb, ra) if urls is not None else None,
            "enough_data": pb + pa >= 50, "note": CAUSATION_NOTE}


def build_timeline(store: str | Path, site: str | None = None, *, gsc_rows: list[dict[str, Any]] | None = None,
                   days: int = 14) -> dict[str, Any]:
    """Compare every saved snapshot with the one before it and merge in logged changes, newest first."""
    root = Path(store)
    sites = sorted(p.parent.name for p in root.glob("*/snapshots") if p.is_dir())
    if site is None:
        if len(sites) > 1:
            raise ValueError(f"The store holds several sites {sites}; choose one with --site.")
        site = sites[0] if sites else None
    elif site not in sites:
        raise ValueError(f"No snapshots for {site!r} in {root}; found {sites}.")
    files = sorted((root / site / "snapshots").glob("*.json")) if site else []
    events: list[dict[str, Any]] = []
    prev = None
    for f in files:
        cur = read_json(f, None)
        if prev is not None:
            for a in compare_watch_snapshots(prev, cur)["alerts"]:
                if a["category"] in ("new_pages", "broken_links_fixed"):
                    continue
                events.append({"date": cur["taken_at"][:10], "seen_between": [prev["taken_at"][:10], cur["taken_at"][:10]],
                               "kind": a["category"], "url": a["url"], "message": a["message"], "before": a["before"],
                               "after": a["after"], "level": a["level"]})
        prev = cur
    for c in read_json(root / "changes.json", {"changes": []})["changes"]:
        events.append({"date": c["date"], "seen_between": None, "kind": "logged", "url": c["url"], "message": c["text"],
                       "before": None, "after": None, "level": "INFO"})
    inbound = {_key(u): p.get("inbound_internal_links") or 0 for u, p in (prev or {"pages": {}})["pages"].items()}
    for e in events:
        reach = min(20, inbound.get(_key(e["url"]), 0)) if e["url"] else 10
        e["attention"] = min(100, _WEIGHT.get(e["kind"], 20) + reach)
        if gsc_rows is not None and e["url"]:
            # A change is only known to lie between two snapshots: use a day when that gap is small.
            gap = (parse_day(e["seen_between"][1]) - parse_day(e["seen_between"][0])).days if e["seen_between"] else 0
            e["performance"] = ({"status": "unavailable", "reason": f"The change happened some time in a {gap}-day gap between "
                                 "snapshots; log its exact date to compare."} if gap > 7 else
                                window_change(gsc_rows, day=parse_day(e["date"]), urls={_key(e["url"])}, days=days, settle=gap))
    events.sort(key=lambda e: (e["date"], e["attention"]), reverse=True)
    return {"site": site, "snapshots": len(files), "events": events,
            "worth_a_look": sorted((e for e in events if e["attention"] >= 50), key=lambda e: -e["attention"])[:10],
            "search_console": "provided" if gsc_rows is not None else "not_provided",
            "account_message": None if gsc_rows is not None else {"en": ACCOUNT_MESSAGE_EN, "ar": ACCOUNT_MESSAGE_AR},
            "attention_rule": "weight of the change type + up to 20 for internal links to the page", "note": CAUSATION_NOTE}
