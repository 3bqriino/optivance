"""Competitor change monitor: public pages of competitors compared with your last visit (stdlib only).

Reads public pages only, one site at a time, and respects robots.txt. It reports what changed on the page;
it knows nothing about a competitor's rankings or traffic.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from scripts.agency.store import now_iso, read_json, write_json
from scripts.monitoring.site_watch import _is_truncated, build_watch_snapshot, latest_snapshot, save_snapshot
from scripts.search.competitor_deep import classify_page_type

_YEAR_OR_NUM = re.compile(r"\d+")


def compare_competitor(prev: dict[str, Any], cur: dict[str, Any]) -> list[dict[str, Any]]:
    """Strategic differences between two snapshots of one competitor."""
    pp = {u: p for u, p in prev["pages"].items() if p["status"] == 200}
    cp = {u: p for u, p in cur["pages"].items() if p["status"] == 200}
    out: list[dict[str, Any]] = []
    prev_full = not _is_truncated(prev["crawl_stopped_reason"])
    cur_full = not _is_truncated(cur["crawl_stopped_reason"])

    def add(kind: str, url: str, message: str, before: Any = None, after: Any = None) -> None:
        p = cp.get(url) or pp[url]
        out.append({"kind": kind, "url": url, "page_type": classify_page_type(url, p["title"] or "", ()), "message": message,
                    "before": before, "after": after})

    for u in sorted(set(cp) - set(pp)):
        if u in prev["pages"]:
            add("page_back", u, "Page works again.")
        elif prev_full:
            add("new_page", u, f"New page: {cp[u]['title'] or u}")
        else:
            add("newly_seen", u, "Seen for the first time (the earlier crawl was cut short, so it may not be new).")
    for u in sorted(set(pp) - set(cp)):
        if u in cur["pages"]:
            add("page_gone", u, f"Page now returns HTTP {cur['pages'][u]['status']}.")
        elif cur_full:
            add("page_unlinked", u, "Page is no longer linked from the site.")
    for u in sorted(set(pp) & set(cp)):
        b, a = pp[u], cp[u]
        if (b["title"] or "") != (a["title"] or ""):
            add("title_changed", u, "Title changed.", b["title"], a["title"])
        if (b["h1"] or "") != (a["h1"] or ""):
            add("h1_changed", u, "Main heading changed.", b["h1"], a["h1"])
        # Counters and dates inside headings ("12 comments") are not structure changes.
        bh, ah = [[_YEAR_OR_NUM.sub("#", h) for h in p.get("h2") or []] for p in (b, a)]
        if "h2" in b and "h2" in a and set(bh) != set(ah):
            new = [h for h, n in zip(a["h2"], ah) if n not in bh][:8]
            gone = [h for h, n in zip(b["h2"], bh) if n not in ah][:8]
            add("sections_changed", u, f"{len(new)} section(s) added, {len(gone)} removed.", gone, new)
        bw, aw = b["word_count"] or 0, a["word_count"] or 0
        if max(bw, aw) >= 200 and abs(aw - bw) >= max(150, bw * 0.3):
            add("content_grew" if aw > bw else "content_shrank", u, f"Text went from {bw} to {aw} words.", bw, aw)
    rank = {k: i for i, k in enumerate(("new_page", "title_changed", "sections_changed", "content_grew", "content_shrank",
                                        "h1_changed", "page_gone", "page_unlinked", "page_back", "newly_seen"))}
    strategic = {"pricing", "service", "product", "comparison", "home"}
    out.sort(key=lambda c: (c["page_type"] not in strategic, rank[c["kind"]], c["url"]))
    return out


def watch_competitors(urls: list[str], store: str | Path, *, audit: Callable[[str], Any]) -> dict[str, Any]:
    """Crawl each competitor with ``audit`` and compare with the last saved snapshot; one failure never stops the rest."""
    root = Path(store)
    results = []
    for url in urls:
        try:
            snap = build_watch_snapshot(audit(url))
            if not any(p["status"] == 200 for p in snap["pages"].values()):
                raise RuntimeError("no page could be fetched (blocked by robots.txt, or the site is down)")
            _, prev = latest_snapshot(root, snap["site"])
            save_snapshot(root, snap)
            changes = compare_competitor(prev, snap) if prev else []
            results.append({"url": url, "site": snap["site"], "status": "compared" if prev else "baseline_created",
                            "previous": prev["taken_at"] if prev else None, "pages": snap["pages_crawled"], "changes": changes})
            if changes:
                hist = read_json(root / snap["site"] / "history.json", {"runs": []})
                hist["runs"].append({"at": now_iso(), "changes": changes})
                write_json(root / snap["site"] / "history.json", hist)
        except Exception as exc:  # noqa: BLE001 - one competitor must never stop the others
            results.append({"url": url, "status": "failed", "error": f"{type(exc).__name__}: {exc}"[:300], "changes": []})
    return {"competitors": results, "total_changes": sum(len(r["changes"]) for r in results),
            "note": "Public page changes only. This says nothing about the competitor's rankings or traffic."}
