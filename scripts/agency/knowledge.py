"""Project knowledge base: one searchable history per client, stored locally (stdlib only).

Combines what you write down (decisions, recommendations, notes) with what the tool already saved:
monthly reports, completed tasks and finished experiments.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from scripts.agency.store import now_iso, parse_day, read_json, write_json
from scripts.search.arabic_seo import fold_arabic

KINDS = ("decision", "recommendation", "note")
_PERIOD = re.compile(r"^\d{4}-\d{2}$")


class KnowledgeBase:
    def __init__(self, client_dir: str | Path) -> None:
        self.dir = Path(client_dir)
        self.path = self.dir / "knowledge.json"
        self.entries: list[dict[str, Any]] = read_json(self.path, {"version": 1, "entries": []})["entries"]

    def add(self, kind: str, text: str, *, tags: list[str] | None = None, date: str | None = None) -> dict[str, Any]:
        if kind not in KINDS:
            raise ValueError(f"Kind must be one of {KINDS}.")
        if not text.strip():
            raise ValueError("Text cannot be empty.")
        entry = {"id": f"K-{len(self.entries) + 1:04d}", "kind": kind, "text": text.strip(),
                 "tags": sorted({t.strip() for t in tags or [] if t.strip()}),
                 "date": parse_day(date).isoformat() if date else now_iso()[:10]}
        self.entries.append(entry)
        write_json(self.path, {"version": 1, "entries": self.entries})
        return entry

    def timeline(self) -> list[dict[str, Any]]:
        """Everything known about the client, newest first."""
        items = [dict(e) for e in self.entries]
        if self.dir.is_dir():
            for d in sorted(p for p in self.dir.iterdir() if p.is_dir() and _PERIOD.match(p.name)):
                s = read_json(d / "summary.json", None)
                if s:
                    c = s.get("severity_counts") or {}
                    items.append({"id": f"report-{d.name}", "kind": "report", "date": s.get("report_date") or d.name + "-01",
                                  "tags": [], "text": f"Report {d.name}: health {s.get('health_index')}, "
                                  f"critical {c.get('Critical', 0)}, high {c.get('High', 0)}",
                                  "path": str(d / "report.html")})
        for t in read_json(self.dir / "tasks.json", {"tasks": []})["tasks"]:
            if t["status"] == "done" and t.get("completed_at"):
                last = f" — {t['notes'][-1]['text']}" if t["notes"] else ""
                items.append({"id": t["id"], "kind": "task_done", "date": t["completed_at"][:10], "tags": [],
                              "text": t["title"] + last})
        for x in read_json(self.dir / "experiments.json", {"experiments": []})["experiments"]:
            if x.get("result"):
                items.append({"id": x["id"], "kind": "experiment", "date": x["finished_at"][:10], "tags": [],
                              "text": f"{x['hypothesis']} → {x['result']['outcome']}"})
        items.sort(key=lambda i: (i["date"], i["id"]), reverse=True)
        return items

    def search(self, query: str) -> list[dict[str, Any]]:
        """Every word must appear; Arabic spelling variants (hamza, taa marbuta) are treated as equal."""
        words = fold_arabic(query.casefold()).split()
        return [i for i in self.timeline()
                if all(w in fold_arabic(f"{i['text']} {' '.join(i['tags'])} {i['kind']}".casefold()) for w in words)]
