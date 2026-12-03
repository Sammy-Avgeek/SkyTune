"""Saved simulator locations and a per-simulator flight preparation sheet."""
from hashlib import sha256
import os
import re
from pathlib import Path
from uuid import uuid4

import msfs_tweaker as sim
from trimline_workspace import read_json, write_json

CHECKS = {"aircraft": "Aircraft and route selected", "conditions": "Weather and traffic set",
          "controls": "Controller inputs checked"}


def setting_readout(path, value):
    if path.endswith("LoDFactor"):
        return sim._display(path, value)
    if path == "Video/FrameLimiter":
        try:
            return "Unlimited" if float(value) == 0 else f"{float(value):g} FPS"
        except ValueError:
            pass
    return sim.in_file_label(path, value)


def location_id(path):
    return sha256(os.fsencode(os.path.normcase(os.path.abspath(path)))).hexdigest()[:24]


class SimulatorLibrary:
    def __init__(self):
        self.file = Path(sim.skytune_data_dir()) / "simulators.json"

    def saved(self):
        raw = read_json(self.file, [], 262144)
        result = {}
        for row in raw if isinstance(raw, list) else []:
            if not isinstance(row, dict):
                continue
            path = row.get("path")
            if not isinstance(path, str) or len(path) > 4096 or not os.path.isabs(path) or not path.lower().endswith(".opt"):
                continue
            name = row.get("name", "")
            result[location_id(path)] = {"path": path, "name": name[:48] if isinstance(name, str) else "",
                                         "favourite": row.get("favourite") is True}
            if len(result) >= 32:
                break
        return result

    def add(self, path):
        if not isinstance(path, str) or len(path) > 4096 or not os.path.isabs(path) or not path.lower().endswith(".opt"):
            raise ValueError("Choose an absolute MSFS settings path of up to 4096 characters.")
        saved = self.saved()
        key = location_id(path)
        if key not in saved and len(saved) >= 32:
            raise ValueError("The library has 32 saved locations. Remove an old entry before adding another.")
        saved.setdefault(key, {"path": path, "name": "", "favourite": False})
        write_json(self.file, list(saved.values()))

    def items(self, detected, load_config, remembered=""):
        saved = self.saved()
        defaults = {location_id(path): {"path": path, "label": label, "detected": True} for label, path in detected}
        if remembered and location_id(remembered) not in defaults:
            defaults[location_id(remembered)] = {"path": remembered, "label": "Saved simulator", "detected": False}
        for key, row in saved.items():
            defaults.setdefault(key, {"path": row["path"], "label": "Saved simulator", "detected": False})
        items = []
        for key, row in defaults.items():
            metadata = saved.get(key, {})
            edition, summary, available = "unknown", [], False
            try:
                config = load_config(row["path"])
                edition = sim.detect_simulator_version(row["path"], config)
                for path in ("Graphics/Terrain/LoDFactor", "Graphics/VolumetricClouds/Quality", "Video/FrameLimiter"):
                    value = config.get(path)
                    if value is not None:
                        summary.append({"label": sim.setting_label(path), "value": setting_readout(path, value)})
                available = True
            except (OSError, ValueError):
                pass
            label = row["label"]
            if label == "Saved simulator" and edition != "unknown":
                label = "MSFS " + edition
            items.append({**row, "id": key, "label": metadata.get("name") or label,
                          "name": metadata.get("name", ""), "favourite": metadata.get("favourite", False),
                          "available": available, "edition": edition, "summary": summary, "saved": key in saved})
        return sorted(items, key=lambda row: (not row["favourite"], not row["detected"], row["label"].casefold()))

    def update(self, item, name, favourite):
        if not isinstance(name, str) or len(name) > 48 or any(ord(char) < 32 for char in name) or type(favourite) is not bool:
            raise ValueError("Use a simulator name of up to 48 characters and choose whether to pin it.")
        saved = self.saved()
        if item["id"] not in saved and len(saved) >= 32:
            raise ValueError("The library has 32 saved locations. Remove an old entry before saving another.")
        saved[item["id"]] = {"path": item["path"], "name": name.strip(), "favourite": favourite}
        write_json(self.file, list(saved.values()))

    def remove(self, item):
        saved = self.saved()
        saved.pop(item["id"], None)
        write_json(self.file, list(saved.values()))


class FlightPreparation:
    def __init__(self, path):
        self.file = Path(sim.skytune_data_dir()) / "preflight" / (location_id(path) + ".json")

    def tasks(self):
        raw = read_json(self.file.with_name(self.file.stem + "-tasks.json"), {}, 8192)
        custom = {}
        for key, title in raw.items() if isinstance(raw, dict) else []:
            if (isinstance(key, str) and re.fullmatch(r"custom_[a-f0-9]{16}", key) and
                    isinstance(title, str) and 0 < len(title.strip()) <= 80 and
                    not any(ord(char) < 32 for char in title)):
                custom[key] = title.strip()
            if len(custom) == 12:
                break
        return {**CHECKS, **custom}

    def add_task(self, title):
        if not isinstance(title, str) or not title.strip() or len(title) > 80 or any(ord(char) < 32 for char in title):
            raise ValueError("Give the check a name of up to 80 characters.")
        tasks = self.tasks()
        if len(tasks) >= len(CHECKS) + 12:
            raise ValueError("You can add up to 12 personal checks per simulator.")
        if title.strip().casefold() in (name.casefold() for name in tasks.values()):
            raise ValueError("That check is already on your list.")
        tasks["custom_" + uuid4().hex[:16]] = title.strip()
        write_json(self.file.with_name(self.file.stem + "-tasks.json"), {key: name for key, name in tasks.items() if key not in CHECKS})

    def remove_task(self, task_id):
        tasks = self.tasks()
        if not isinstance(task_id, str) or task_id not in tasks or task_id in CHECKS:
            raise ValueError("Choose one of your personal checks to remove.")
        plan = self.load()
        plan["checks"] = [key for key in plan["checks"] if key != task_id]
        self.save(plan)
        tasks.pop(task_id)
        write_json(self.file.with_name(self.file.stem + "-tasks.json"), {key: name for key, name in tasks.items() if key not in CHECKS})

    def load(self):
        raw = read_json(self.file, {}, 8192)
        raw = raw if isinstance(raw, dict) else {}
        text = lambda key, limit: raw.get(key, "")[:limit] if isinstance(raw.get(key, ""), str) else ""
        checks = raw.get("checks", [])
        return {"aircraft": text("aircraft", 48), "conditions": text("conditions", 80), "note": text("note", 300),
                "checks": [key for key in self.tasks() if isinstance(checks, list) and key in checks]}

    def save(self, values):
        if not isinstance(values, dict) or set(values) != {"aircraft", "conditions", "note", "checks"}:
            raise ValueError("Complete the flight preparation fields shown.")
        for key, limit in (("aircraft", 48), ("conditions", 80), ("note", 300)):
            if not isinstance(values[key], str) or len(values[key]) > limit:
                raise ValueError("Keep the flight preparation details within the field limits.")
        tasks = self.tasks()
        if not isinstance(values["checks"], list) or any(not isinstance(key, str) or key not in tasks for key in values["checks"]):
            raise ValueError("Choose checks from the preparation sheet.")
        clean = {**{key: values[key].strip() for key in ("aircraft", "conditions", "note")},
                 "checks": [key for key in tasks if key in values["checks"]]}
        write_json(self.file, clean)
        return clean
