"""A restart-safe link between a saved baseline and its after-change sample."""
from datetime import datetime, timezone
from pathlib import Path
import re
from uuid import uuid4

import msfs_tweaker as sim
from trimline_flights import FlightTests, summary, readout_values
from trimline_tuning import sample_readout
from trimline_workspace import config_id, read_json, write_json


def settings_snapshot(config):
    return sim.clean_profile_values(sim.current_values(config))[0]


def valid_record(record):
    return (isinstance(record, dict) and record.get("format") == 1 and record.get("status") in ("active", "completed")
            and all(isinstance(record.get(key), str) and re.fullmatch(r"[a-f0-9]{32}", record[key]) for key in ("id", "baseline", "after"))
            and isinstance(record.get("source"), str) and re.fullmatch(r"[a-f0-9]{24}", record["source"]))


class GuidedTests:
    def __init__(self):
        self.directory = Path(sim.skytune_data_dir()) / "guided-tests"

    def path(self, config_path):
        return self.directory / (config_id(config_path) + ".json")

    def record(self, config_path):
        record = read_json(self.path(config_path), {}, 4096)
        return record if valid_record(record) and record["source"] == config_id(config_path) else None

    def status(self, config_path, config):
        record = self.record(config_path)
        if not record:
            return {"active": False}
        try:
            baseline = FlightTests().load(record["baseline"])
        except (OSError, ValueError, TypeError):
            return {"active": record["status"] == "active", "can_finish": False, "changed": 0,
                    "message": "The guided test’s baseline is no longer available. End this guided test, then record a new baseline."}
        if record["status"] == "completed":
            try:
                FlightTests().load(record["after"])
            except (OSError, ValueError, TypeError):
                return {"active": False, "message": "The last guided result is no longer available. Your remaining saved samples are kept below."}
        current = settings_snapshot(config)
        changed = sum(1 for key, value in baseline["settings"].items() if key in current and current[key] != value)
        return {"active": record["status"] == "active", "completed": record["status"] == "completed",
                "baseline": summary(baseline), "after": record["after"] if record["status"] == "completed" else "",
                "changed": changed, "can_finish": record["status"] == "active" and changed > 0}

    def start(self, config_path, config, edition, baseline_id):
        current = self.record(config_path)
        if current and current["status"] == "active":
            raise ValueError("Finish or end the current guided test before starting another.")
        baseline = FlightTests().load(baseline_id)
        if baseline["edition"] != edition or (baseline["source"] and baseline["source"] != config_id(config_path)):
            raise ValueError("Choose a baseline recorded for this simulator.")
        if not baseline["aircraft"] or not baseline["scenario"]:
            raise ValueError("Record an aircraft and flight conditions with your baseline so you can repeat the test.")
        if not baseline["settings"]:
            raise ValueError("Record a baseline with recognised simulator graphics settings before starting.")
        if baseline["settings"] != settings_snapshot(config):
            raise ValueError("Your current graphics differ from this baseline. Review its settings or record a new baseline before starting.")
        record = {"format": 1, "id": uuid4().hex, "status": "active", "baseline": baseline_id,
                  "after": uuid4().hex, "source": config_id(config_path), "started": datetime.now(timezone.utc).isoformat()}
        write_json(self.path(config_path), record)
        return self.status(config_path, config)

    def finish(self, config_path, config, edition, readout, notes, confirmed, captured=None):
        record = self.record(config_path)
        if not record or record["status"] != "active":
            raise ValueError("Start a guided test with a saved baseline first.")
        if confirmed is not True:
            raise ValueError("Confirm that you repeated the aircraft, view, location, weather and traffic before saving the after sample.")
        status = self.status(config_path, config)
        if not status.get("can_finish"):
            raise ValueError("No graphics changes from the baseline were found. Review and apply a change before recording the after sample.")
        log = FlightTests()
        baseline = log.load(record["baseline"])
        if baseline["edition"] != edition:
            raise ValueError("This guided test belongs to a different simulator edition.")
        values = settings_snapshot(config)
        metrics = readout_values(captured) if captured is not None else readout_values(sample_readout(readout, require_metric=True))
        baseline_duration = baseline["metrics"].get("duration")
        if bool(baseline_duration) != bool(captured):
            raise ValueError("Use the same recording method as the baseline.")
        if captured and metrics.get("duration") != baseline_duration:
            raise ValueError("Choose the same recording length as the baseline.")
        if log.path(record["after"]).exists():
            saved = log.load(record["after"])
            if saved["settings"] != values or saved["metrics"] != metrics or saved["source"] != record["source"]:
                raise ValueError("An after sample already exists for this test. Review it in Saved flight tests before continuing.")
            after = summary(saved)
        else:
            after = log.save(edition, values, ("After · " + baseline["name"])[:56], baseline["aircraft"], baseline["scenario"],
                             notes, readout, record["source"], run_id=record["after"], captured=captured)
        write_json(self.path(config_path), {**record, "status": "completed", "conditions_confirmed": True})
        return {"baseline": record["baseline"], "after": after["id"]}

    def end(self, config_path):
        self.path(config_path).unlink(missing_ok=True)
        return {"ended": True}

    def protects(self, test_id):
        for path in self.directory.glob("*.json"):
            record = read_json(path, {}, 4096)
            if valid_record(record) and record["status"] == "active" and test_id in (record["baseline"], record["after"]):
                return True
        return False
