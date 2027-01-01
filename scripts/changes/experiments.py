"""SEO experiment tracker: hypothesis, pages, change, duration and an honest before/after (stdlib only).

Results come only from the owner's Search Console rows. An outcome needs full before and after windows, at
least 50 clicks, and a move clearly larger than the rest of the site. Even then it is an observation, not proof.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.agency.store import now_iso, parse_day, read_json, write_json
from scripts.changes.impact import ACCOUNT_MESSAGE_AR, ACCOUNT_MESSAGE_EN, CAUSATION_NOTE, _key, window_change
from scripts.growth.experiments import LearningRepository

PRACTICAL_DELTA = 10.0


class ExperimentTracker:
    def __init__(self, client_dir: str | Path) -> None:
        self.dir = Path(client_dir)
        self.path = self.dir / "experiments.json"
        self.items: list[dict[str, Any]] = read_json(self.path, {"version": 1, "experiments": []})["experiments"]

    def _save(self) -> None:
        write_json(self.path, {"version": 1, "experiments": self.items})

    def get(self, exp_id: str) -> dict[str, Any]:
        for x in self.items:
            if x["id"] == exp_id.upper():
                return x
        raise ValueError(f"Experiment {exp_id!r} not found.")

    def add(self, hypothesis: str, *, pages: list[str], change: str, start: str, days: int = 28) -> dict[str, Any]:
        if not hypothesis.strip() or not change.strip() or not pages:
            raise ValueError("An experiment needs a hypothesis, a change and at least one page.")
        if not 7 <= days <= 180:
            raise ValueError("Duration must be between 7 and 180 days.")
        if any(not p.startswith(("http://", "https://")) for p in pages):
            raise ValueError("Pages must be full http(s) URLs.")
        day = parse_day(start)
        overlap = [x["id"] for x in self.items if not x["result"] and {_key(p) for p in x["pages"]} & {_key(p) for p in pages}]
        x = {"id": f"EXP-{len(self.items) + 1:04d}", "hypothesis": hypothesis.strip(), "pages": pages, "change": change.strip(),
             "start": day.isoformat(), "days": days, "created_at": now_iso(), "finished_at": None, "result": None,
             "warning": f"Shares pages with running experiment(s) {', '.join(overlap)}; their effects cannot be separated."
             if overlap else None}
        self.items.append(x)
        self._save()
        return x

    def finish(self, exp_id: str, gsc_rows: list[dict[str, Any]] | None, *, lesson: str = "") -> dict[str, Any]:
        """Compare before and after. Without enough data the experiment stays open and nothing is recorded."""
        x = self.get(exp_id)
        if x["result"]:
            raise ValueError(f"{x['id']} is already finished.")
        if gsc_rows is None:
            return {"id": x["id"], "status": "unavailable", "account_message": {"en": ACCOUNT_MESSAGE_EN, "ar": ACCOUNT_MESSAGE_AR}}
        w = window_change(gsc_rows, day=parse_day(x["start"]), urls={_key(p) for p in x["pages"]}, days=x["days"])
        if w["status"] != "ok":
            return {"id": x["id"], "status": "unavailable", "reason": w["reason"]}
        mine, rest = w["pages_change_pct"], w["rest_of_site_change_pct"]
        if not w["enough_data"] or mine is None:
            outcome = "insufficient_data"
        elif rest is None:
            outcome = "inconclusive_experiment"
        else:
            diff = mine - rest
            outcome = ("observed_improvement" if diff >= PRACTICAL_DELTA and mine > 0 else
                       "observed_decline" if diff <= -PRACTICAL_DELTA and mine < 0 else
                       "no_measurable_change" if abs(diff) < PRACTICAL_DELTA else "inconclusive_experiment")
        x["result"] = {"outcome": outcome, **w}
        x["finished_at"] = now_iso()
        self._save()
        LearningRepository(self.dir / "learnings.json").record(
            experiment_id=x["id"], outcome=outcome, decision=x["change"],
            lessons_learned=lesson or "No lesson written.", evidence_provenance="user_export: Search Console rows")
        return {"id": x["id"], "status": "finished", "result": x["result"], "note": CAUSATION_NOTE}
