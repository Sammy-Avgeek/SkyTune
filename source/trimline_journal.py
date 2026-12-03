"""A local journal of prepared flights, saved measurements and completed changes."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import msfs_tweaker as sim
from trimline_workspace import read_json, write_json, config_id


class SessionJournal:
    def __init__(self):
        self.file = Path(sim.skytune_data_dir()) / "prepared-flights.json"

    def preparations(self):
        raw = read_json(self.file, [], 524288)
        result = []
        for row in raw if isinstance(raw, list) else []:
            if not isinstance(row, dict) or any(not isinstance(row.get(key), str) for key in
                    ("id", "created", "config", "title", "detail", "notes")):
                continue
            try:
                if datetime.fromisoformat(row["created"]).tzinfo is None:
                    continue
            except ValueError:
                continue
            checks = row.get("checks", [])
            if not isinstance(checks, list) or not all(isinstance(title, str) and len(title) <= 80 for title in checks):
                continue
            result.append({**{key: row[key][:500] for key in ("id", "created", "config", "title", "detail", "notes")},
                           "checks": checks[:15], "kind": "preparation"})
        return sorted(result, key=lambda row: row["created"], reverse=True)[:100]

    def save_preparation(self, path, plan, tasks):
        if not plan["aircraft"] or not plan["conditions"] or set(plan["checks"]) != set(tasks):
            raise ValueError("Add an aircraft and flight conditions, then complete every check before logging this flight.")
        row = {"id": uuid4().hex, "created": datetime.now(timezone.utc).isoformat(), "config": config_id(path),
               "title": plan["aircraft"], "detail": plan["conditions"], "notes": plan["note"], "checks": list(tasks.values())}
        write_json(self.file, [row, *self.preparations()][:100])
        return {"saved": True, "id": row["id"]}

    def rows(self, workspace, flights, path=None, kind="all", search="", days=0):
        if kind not in ("all", "preparation", "flight", "change") or type(days) is not int or days not in (0, 7, 30, 90):
            raise ValueError("Choose a journal filter from the list.")
        if not isinstance(search, str) or len(search) > 100:
            raise ValueError("Keep the journal search within 100 characters.")
        selected = config_id(path) if path else None
        rows = [{**row, "kind": "change", "notes": "", "checks": []} for row in workspace.history(path)]
        rows.extend(row for row in self.preparations() if not selected or row["config"] == selected)
        for run in flights.list():
            if selected and run["source"] != selected:
                continue
            metrics = run["metrics"]
            rate = metrics.get("present_fps", metrics.get("fps"))
            summary = f"{rate:g} FPS" if rate is not None else "DevMode timing sample"
            method = "PresentMon" if metrics.get("duration") else "DevMode"
            rows.append({"id": run["id"], "created": run["created"], "config": run["source"], "kind": "flight",
                         "title": run["name"], "detail": " · ".join(filter(None, (run["aircraft"], run["scenario"], summary, method))),
                         "notes": run["notes"], "checks": []})
        cutoff = datetime.now(timezone.utc) - timedelta(days=days) if days else None
        query = search.strip().casefold()
        rows = [row for row in rows if (kind == "all" or row["kind"] == kind) and
                (not cutoff or datetime.fromisoformat(row["created"]) >= cutoff) and
                (not query or query in " ".join((row["title"], row["detail"], row["notes"], *row["checks"])).casefold())]
        return sorted(rows, key=lambda row: (datetime.fromisoformat(row["created"]), row["id"]), reverse=True)[:360]

    @staticmethod
    def report(rows):
        labels = {"preparation": "Prepared flight", "flight": "Flight test", "change": "Completed change"}
        lines = [f"SkyTune {sim.VERSION} · Session journal", "", "Exported entries can include your flight notes. Review before sharing.", ""]
        if not rows:
            lines.append("No entries match these filters.")
        for row in rows:
            lines.extend([f"{row['created']} · {labels[row['kind']]}", row["title"], row["detail"]])
            if row["notes"]:
                lines.append("Notes: " + row["notes"])
            lines.extend("Completed: " + title for title in row["checks"])
            lines.append("")
        return "\n".join(lines)
