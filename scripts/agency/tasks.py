"""Tasks manager: every audit issue becomes a task with priority, owner, due date, status and notes.

Stored in one local JSON file per client, exported to CSV. Syncing a new audit never closes a task by
itself: crawls are bounded, so a missing issue is only marked ``not_seen_in_latest_audit``. A task you
closed is reopened (with a note) when its issue shows up again.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

from scripts.agency.store import csv_safe, now_iso, parse_day, read_json, write_json
from scripts.reporting.prioritize import finding_key, prioritize_findings

STATUSES = ("open", "in_progress", "done", "wont_fix")
PRIORITIES = ("P1", "P2", "P3", "P4")
CSV_FIELDS = ("id", "status", "priority", "title", "url", "affected", "owner", "due", "overdue",
              "recommendation", "notes", "created_at", "completed_at", "in_latest_audit")


class TaskStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        raw = read_json(self.path, {"version": 1, "next_id": 1, "tasks": []})
        self.tasks: list[dict[str, Any]] = raw["tasks"]
        self._next = int(raw["next_id"])

    def save(self) -> None:
        write_json(self.path, {"version": 1, "next_id": self._next, "tasks": self.tasks})

    def get(self, task_id: str) -> dict[str, Any]:
        for t in self.tasks:
            if t["id"] == task_id.upper():
                return t
        raise ValueError(f"Task {task_id!r} not found.")

    def _new(self, **fields: Any) -> dict[str, Any]:
        now = now_iso()
        task = {"id": f"T-{self._next:04d}", "key": None, "status": "open", "priority": "P3", "title": "", "url": None,
                "affected": 1, "recommendation": "", "verification": "", "owner": None, "due": None, "notes": [],
                "source": "manual", "created_at": now, "updated_at": now, "completed_at": None,
                "in_latest_audit": None, **fields}
        self._next += 1
        self.tasks.append(task)
        return task

    def add(self, title: str, *, priority: str = "P3", owner: str | None = None, due: str | None = None,
            url: str | None = None) -> dict[str, Any]:
        if not title.strip():
            raise ValueError("Task title cannot be empty.")
        if priority not in PRIORITIES:
            raise ValueError(f"Priority must be one of {PRIORITIES}.")
        return self._new(title=title.strip(), priority=priority, owner=owner, url=url,
                         due=parse_day(due).isoformat() if due else None)

    def sync(self, findings: list[dict[str, Any]], *, include_informational: bool = False) -> dict[str, int]:
        """Create or refresh tasks from audit findings."""
        by_key = {t["key"]: t for t in self.tasks if t["key"]}
        counts = {"created": 0, "updated": 0, "reopened": 0, "not_seen": 0}
        seen: set[str] = set()
        for f in prioritize_findings(findings):
            if f.get("severity") == "Informational" and not include_informational:
                continue
            key = finding_key(f, with_url=True)
            if key in seen:
                continue
            seen.add(key)
            fresh = {"priority": f["priority"], "title": f.get("finding_title") or "", "url": f.get("affected_url"),
                     "affected": f.get("affected_url_count") or 1, "recommendation": f.get("recommendation") or "",
                     "verification": f.get("verification_method") or "", "in_latest_audit": True}
            t = by_key.get(key)
            if t is None:
                self._new(key=key, source="audit", **fresh)
                counts["created"] += 1
                continue
            if t.get("priority_locked"):
                fresh.pop("priority")
            t.update(fresh, updated_at=now_iso())
            if t["status"] == "done":
                t.update(status="open", completed_at=None)
                t["notes"].append({"at": now_iso(), "text": "Reopened: the issue was found again in a new audit."})
                counts["reopened"] += 1
            else:
                counts["updated"] += 1
        for t in self.tasks:
            if t["key"] and t["key"] not in seen:
                t["in_latest_audit"] = False
                counts["not_seen"] += 1
        return counts

    def update(self, task_id: str, *, status: str | None = None, owner: str | None = None, due: str | None = None,
               priority: str | None = None, note: str | None = None) -> dict[str, Any]:
        """Change a task. Pass an empty string to clear ``owner`` or ``due``."""
        t = self.get(task_id)
        # Validate everything first so a bad value never leaves a half-applied change.
        if status is not None and status not in STATUSES:
            raise ValueError(f"Status must be one of {STATUSES}.")
        if priority is not None and priority not in PRIORITIES:
            raise ValueError(f"Priority must be one of {PRIORITIES}.")
        due_iso = parse_day(due).isoformat() if due else None
        if status is not None and status != t["status"]:
            t["status"] = status
            t["completed_at"] = now_iso() if status == "done" else None
        if owner is not None:
            t["owner"] = owner.strip() or None
        if due is not None:
            t["due"] = due_iso
        if priority is not None:
            t["priority"], t["priority_locked"] = priority, True
        if note and note.strip():
            t["notes"].append({"at": now_iso(), "text": note.strip()[:2000]})
        t["updated_at"] = now_iso()
        return t

    def list(self, *, status: str | None = None, owner: str | None = None, overdue_only: bool = False,
             today: str | None = None) -> list[dict[str, Any]]:
        day = (today or now_iso())[:10]
        out = []
        for t in self.tasks:
            overdue = bool(t["due"] and t["due"] < day and t["status"] in ("open", "in_progress"))
            if (status and t["status"] != status) or (owner and (t["owner"] or "").casefold() != owner.casefold()) \
                    or (overdue_only and not overdue):
                continue
            out.append({**t, "overdue": overdue})
        active = {"in_progress": 0, "open": 0, "wont_fix": 1, "done": 1}
        out.sort(key=lambda t: (active[t["status"]], not t["overdue"], t["priority"], t["due"] or "9999", t["id"]))
        return out

    def summary(self, *, today: str | None = None) -> dict[str, int]:
        rows = self.list(today=today)
        return {**{s: sum(1 for t in rows if t["status"] == s) for s in STATUSES},
                "overdue": sum(1 for t in rows if t["overdue"]), "total": len(rows)}

    def to_csv(self, rows: list[dict[str, Any]] | None = None) -> str:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        w.writerow(CSV_FIELDS)
        for t in rows if rows is not None else self.list():
            flat = {**t, "notes": " | ".join(f"{n['at'][:10]}: {n['text']}" for n in t["notes"])}
            w.writerow([csv_safe(flat.get(k)) for k in CSV_FIELDS])
        return "\ufeff" + buf.getvalue()  # BOM so Excel opens Arabic correctly
