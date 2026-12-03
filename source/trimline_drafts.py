"""Recoverable graphics choices. Drafts never write a simulator configuration."""
from datetime import datetime, timezone
import math
from pathlib import Path
import re

import msfs_tweaker as sim
from trimline_workspace import config_id, read_json, write_json


def draft_key(kind, scope):
    if kind not in ("advanced", "display") or scope not in ("pc", "vr"):
        raise ValueError("Choose a PC or VR graphics draft.")
    return f"{kind}-{scope}"


def clean_values(values):
    if not isinstance(values, dict) or len(values) > 120:
        raise ValueError("Choose settings from the current controls.")
    result = {}
    for key, value in values.items():
        if not isinstance(key, str) or len(key) > 160 or not re.fullmatch(r"[A-Za-z0-9_/]+", key):
            raise ValueError("Invalid draft setting.")
        if value == "keep":
            continue
        if type(value) in (int, float) and math.isfinite(value) and abs(value) <= 1e9:
            result[key] = value
        elif isinstance(value, str) and len(value) <= 40:
            result[key] = value
        else:
            raise ValueError("Invalid draft value.")
    return result


class SettingsDrafts:
    def __init__(self, path):
        self.directory = Path(sim.skytune_data_dir()) / "settings-drafts" / config_id(path)

    def file(self, kind, scope):
        file = self.directory / (draft_key(kind, scope) + ".json")
        if sim._redirected_cache_root(file):
            raise ValueError("The graphics draft folder is redirected.")
        return file

    def read(self, kind, scope):
        data = read_json(self.file(kind, scope), {}, 32768)
        try:
            if (data["kind"] != kind or data["scope"] != scope or
                    not re.fullmatch(r"[a-f0-9]{64}", data["revision"]) or
                    type(data["extended"]) is not bool or
                    datetime.fromisoformat(data["updated"]).tzinfo is None):
                return None
            values = clean_values(data["values"])
            if values:
                return {**{key: data[key] for key in ("kind", "scope", "revision", "extended", "updated")}, "values": values}
        except (KeyError, TypeError, ValueError, OverflowError):
            return None

    def save(self, kind, scope, values, revision, extended=False):
        file = self.file(kind, scope)
        values = clean_values(values)
        if not isinstance(revision, str) or not re.fullmatch(r"[a-f0-9]{64}", revision) or type(extended) is not bool:
            raise ValueError("Read the current settings before saving a draft.")
        if not values:
            file.unlink(missing_ok=True)
            return None
        data = {"kind": kind, "scope": scope, "values": values, "revision": revision,
                "extended": extended, "updated": datetime.now(timezone.utc).isoformat()}
        write_json(file, data)
        return data

    def clear(self, kind, scope):
        self.file(kind, scope).unlink(missing_ok=True)

    def applied(self, kind, scope, paths, revision):
        data = self.read(kind, scope)
        if data:
            remaining = {key: value for key, value in data["values"].items() if key not in paths}
            self.save(kind, scope, remaining, revision, data["extended"])
