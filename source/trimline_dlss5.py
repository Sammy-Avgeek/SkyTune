"""Reviewed controls for an existing OptiScaler DLSS Neural Rendering installation.

Configuration reference pinned to the upstream v0.10.0 release:
https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass/blob/v0.10.0/OptiScaler.ini
This module does not bundle or load a renderer, NVIDIA runtime or neural models.
"""
from hashlib import sha256
from datetime import datetime, timezone
import os
from pathlib import Path
import re
from uuid import uuid4

import msfs_tweaker as sim
from trimline_workspace import config_id, read_json, write_json
from trimline_components import status as component_status

SOURCE = "https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass/releases/tag/v0.10.0"
FIELDS = {
    "Enabled": ("Neural rendering", {"false": "Off", "true": "On"}),
    "Preset": ("NR model", {"0": "NVIDIA runtime default", "1": "NVIDIA Original", "2": "NVIDIA Optimized",
               "25": "INT8 Original · RTX 30/40/50", "26": "INT8 2-pass model · RTX 30/40/50",
               "27": "INT8 Original · alternate weights", "28": "INT8 2-pass · alternate weights",
               "4": "NVFP4 Original · RTX 50", "21": "NVFP4 2-pass model · RTX 50", "22": "NVFP4 3-pass model · RTX 50",
               "23": "FP8 2-pass model · NVIDIA runtime", "24": "FP8 3-pass model · NVIDIA runtime"}),
    "RunBeforeSR": ("Rendering stage", {"true": "Before upscaling", "false": "After upscaling"}),
    "WorkingScale": ("Model resolution", {str(value / 100): f"{value}%" for value in (50, 65, 75, 85, 100)}),
    "Passes": ("Model passes", {str(value): str(value) for value in (1, 2, 3)}),
    "TransferStrength": ("Effect strength", {str(value / 100): f"{value}%" for value in (0, 25, 50, 75, 100)}),
    "ColourStrength": ("Colour strength", {str(value / 100): f"{value}%" for value in (0, 25, 50, 75, 100)}),
    "Intensity": ("Look intensity", {str(value / 100): f"{value}%" for value in (0, 25, 50, 75, 100)}),
    "LocalStructure": ("Local structure", {str(value / 100): f"{value}%" for value in (0, 25, 50, 75, 100)}),
    "LocalTone": ("Local tone", {str(value / 100): f"{value}%" for value in (0, 25, 50, 75, 100)}),
    "AutoMask": ("Automatic skin mask", {"false": "Off", "true": "On"}),
    "MaxRatio": ("Highlight guard", {"1.0": "1×", "1.5": "1.5×", "2.0": "2×", "3.0": "3×", "4.0": "4×"}),
}
FIELD_NAMES = {key.casefold(): key for key in FIELDS}


def decode_ini(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")


def encode_ini(text, original):
    if original.startswith(b"\xff\xfe"):
        return b"\xff\xfe" + text.encode("utf-16-le")
    if original.startswith(b"\xfe\xff"):
        return b"\xfe\xff" + text.encode("utf-16-be")
    return (b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8")


def digest(data):
    return sha256(data).hexdigest()


def read_ini(raw_path, edition):
    if not isinstance(raw_path, str) or not os.path.isabs(raw_path):
        raise ValueError("Choose the installed renderer's OptiScaler.ini file.")
    file = Path(raw_path)
    if file.name.lower() != "optiscaler.ini" or sim._redirected_cache_root(file) or not file.is_file() or file.stat().st_size > 524288:
        raise ValueError("Choose a regular OptiScaler.ini file smaller than 512 KB, directly in the simulator folder.")
    exe = "FlightSimulator2024.exe" if edition == "2024" else "FlightSimulator.exe" if edition == "2020" else ""
    if not exe or not (file.parent / exe).is_file() or sim._redirected_cache_root(file.parent / exe):
        raise ValueError("Choose OptiScaler.ini beside the selected MSFS executable, matching its simulator edition.")
    data = file.read_bytes()
    try:
        text = decode_ini(data)
    except UnicodeError as error:
        raise ValueError("Choose a renderer configuration saved as UTF-8 or UTF-16 with a byte-order mark.") from error
    lines, entries, section, sections = text.splitlines(keepends=True), {}, "", 0
    for index, line in enumerate(lines):
        match = re.match(r"^\s*\[([^]]+)\]\s*(?:;.*)?$", line.strip())
        if match:
            section = match[1].casefold()
            if section == "dlssnr":
                sections += 1
            continue
        if section != "dlssnr":
            continue
        match = re.match(r"^(\s*([^;#=\s]+)\s*=\s*)([^;\r\n]*?)(\s*(?:;[^\r\n]*)?)(\r?\n)?$", line)
        if match and match[2].casefold() in FIELD_NAMES:
            key = FIELD_NAMES[match[2].casefold()]
            if key in entries:
                raise ValueError("This renderer configuration has duplicate neural-rendering controls. Resolve them before editing.")
            entries[key] = {"line": index, "prefix": match[1], "value": match[3].strip(), "tail": match[4] + (match[5] or "")}
    if sections != 1 or "Enabled" not in entries:
        raise ValueError("This is not a supported OptiScaler NR configuration. Install the NR renderer first.")
    return file, data, lines, entries


def display(key, value):
    if value.lower() == "auto":
        return "Renderer default"
    if value in FIELDS[key][1]:
        return FIELDS[key][1][value]
    try:
        if key in ("WorkingScale", "TransferStrength", "ColourStrength"):
            return f"{float(value) * 100:g}%"
    except ValueError:
        pass
    return value


class Dlss5Controls:
    def __init__(self):
        self.directory = Path(sim.skytune_data_dir()) / "dlss5"
        self.review = None

    @staticmethod
    def components_ready():
        return component_status()["ready"]

    def link(self, path):
        return self.directory / (config_id(path) + "-link.json")

    def looks_file(self, path):
        return self.directory / (config_id(path) + "-looks.json")

    def looks(self, path):
        file = self.looks_file(path)
        raw = read_json(file, None, 65536)
        if raw is None and not file.exists():
            return []
        if not isinstance(raw, list) or len(raw) > 12:
            raise ValueError("The saved NR looks file is invalid. Keep a copy and inspect it in SkyTune AppData.")
        for row in raw:
            if (not isinstance(row, dict) or not isinstance(row.get("id"), str) or not re.fullmatch(r"[a-f0-9]{32}", row["id"]) or
                    not isinstance(row.get("name"), str) or not 1 <= len(row["name"]) <= 48 or not isinstance(row.get("values"), dict) or
                    not row["values"] or set(row["values"]) - FIELDS.keys()):
                raise ValueError("The saved NR looks file is invalid. Keep a copy and inspect it in SkyTune AppData.")
            for key, value in row["values"].items():
                if not isinstance(value, str) or value not in ("auto", *FIELDS[key][1]):
                    raise ValueError("A saved NR look contains an unsupported value.")
        return raw

    def save_look(self, path, edition, name, values):
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 48 or any(ord(ch) < 32 for ch in name):
            raise ValueError("Name this NR look using 1–48 characters.")
        _file, _data, _lines, entries = self.resolve(path, edition)
        if not isinstance(values, dict) or not values or set(values) - entries.keys():
            raise ValueError("Choose at least one NR setting shown on this page before saving a look.")
        chosen = {}
        for key, value in values.items():
            if not isinstance(value, str) or value not in ("auto", *FIELDS[key][1]):
                raise ValueError("Choose NR settings from the options shown.")
            chosen[key] = value
        rows = self.looks(path)
        if len(rows) >= 12:
            raise ValueError("You have 12 NR looks for this simulator. Remove one before saving another.")
        row = {"id": uuid4().hex, "name": name.strip(), "values": chosen, "created": datetime.now(timezone.utc).isoformat()}
        write_json(self.looks_file(path), [*rows, row])
        return row

    def remove_look(self, path, look_id):
        rows = self.looks(path)
        if not any(row["id"] == look_id for row in rows):
            raise ValueError("Refresh the saved NR looks before removing one.")
        write_json(self.looks_file(path), [row for row in rows if row["id"] != look_id])
        return {"removed": True}

    def review_look(self, path, edition, look_id):
        row = next((row for row in self.looks(path) if row["id"] == look_id), None)
        if row is None:
            raise ValueError("Refresh the saved NR looks before reviewing one.")
        return self.preview(path, edition, row["values"])

    def resolve(self, path, edition):
        raw = read_json(self.link(path), {}, 8192)
        return read_ini(raw.get("ini", "") if isinstance(raw, dict) else "", edition)

    def attach(self, path, edition, ini):
        file, *_ = read_ini(ini, edition)
        write_json(self.link(path), {"ini": str(file)})
        self.review = None
        return self.scan(path, edition)

    def undo_record(self, path, data, file):
        raw = read_json(self.directory / (config_id(path) + "-undo.json"), {}, 4096)
        if (not isinstance(raw, dict) or raw.get("ini") != str(file) or raw.get("after") != digest(data) or
                not isinstance(raw.get("backup"), str) or not re.fullmatch(r"[a-f0-9]{32}\.ini", raw["backup"])):
            return None
        backup = self.directory / raw["backup"]
        if sim._redirected_cache_root(backup) or not backup.is_file() or backup.stat().st_size > 524288:
            return None
        before = backup.read_bytes()
        return before if digest(before) == raw.get("before") else None

    def scan(self, path, edition):
        try:
            file, data, _lines, entries = self.resolve(path, edition)
        except (ValueError, OSError) as error:
            return {"linked": False, "message": str(error), "controls": [], "components_ready": self.components_ready()}
        proxies = [name for name in ("dxgi.dll", "winmm.dll", "version.dll", "dbghelp.dll", "d3d12.dll", "OptiScaler.dll")
                   if (file.parent / name).is_file()]
        model = entries.get("Preset", {}).get("value", "auto")
        independent = model in ("25", "26", "27", "28", "4", "21", "22")
        model_root = file.parent / "OptiScaler" / "nvfp4"
        if model in ("25", "26", "27", "28"):
            weights = model_root / "int8" / f"int8_set{int(model)-24}.bin"
        else:
            weights = model_root / "modelA" / {"4": "ffn_v2_trained.bin", "21": "ffn_v2_set10.bin", "22": "ffn_v2_set11.bin"}.get(model, "") if independent else None
        model_files = bool(weights and weights.is_file() and weights.stat().st_size > 0 and not sim._redirected_cache_root(weights))
        runtime_found = (file.parent / "nvngx_dlssnr.dll").is_file()
        checks = [
            {"title": "Renderer loader", "state": "ready" if proxies else "attention", "detail": ", ".join(proxies) if proxies else "No loader found beside the executable. Follow the setup guide."},
            {"title": "Selected NR model", "state": "neutral", "detail": display("Preset", model) + (" · independent model; NVIDIA NR DLL is not required." if independent else " · needs a compatible nvngx_dlssnr.dll.")},
            {"title": "Model dependency", "state": "ready" if model_files or (not independent and runtime_found) else "attention",
             "detail": ("Selected independent model files found. Keep the full model/kernel folder together." if model_files else "Selected model files are missing beside this renderer. Copy the complete package, including its OptiScaler folder.") if independent else
                       ("NVIDIA NR runtime file found; driver and GPU support remain unverified." if runtime_found else "NVIDIA NR runtime is missing. Supply a compatible runtime, or select an independent INT8 model on supported RTX hardware.")},
            {"title": "Master switch", "state": "neutral", "detail": "Enabled in the saved file; verify in a flight." if entries["Enabled"]["value"].casefold() == "true" else "NR is off or follows its default. Auto defaults to off in the pinned renderer."},
        ]
        return {"linked": True, "file": str(file), "message": "Renderer configuration linked · live output is unverified",
                "components_ready": self.components_ready(), "loader_found": bool(proxies), "runtime_found": (file.parent / "nvngx_dlssnr.dll").is_file(),
                "independent_model": independent, "model_files_found": model_files, "checks": checks,
                "controls": [{"key": key, "label": FIELDS[key][0], "current": display(key, row["value"]),
                              "choices": [{"id": "keep", "label": "Keep current"}, {"id": "auto", "label": "Renderer default"},
                                          *[{"id": value, "label": title} for value, title in FIELDS[key][1].items()]]}
                             for key, row in entries.items()],
                "can_restore": self.undo_record(path, data, file) is not None}

    def preview(self, path, edition, values=None, restore=False):
        self.review = None
        file, data, lines, entries = self.resolve(path, edition)
        if restore:
            after = self.undo_record(path, data, file)
            if after is None:
                raise ValueError("The renderer file no longer matches the last SkyTune change. Refresh before restoring.")
            changes = [{"label": "Renderer configuration", "before": "Current file", "after": "Previous SkyTune backup"}]
        else:
            if not isinstance(values, dict) or set(values) - entries.keys():
                raise ValueError("Choose DLSS 5 controls from the options shown.")
            changes = []
            for key, value in values.items():
                if value == "keep":
                    continue
                if not isinstance(value, str) or value not in ("auto", *FIELDS[key][1]):
                    raise ValueError("Choose DLSS 5 controls from the options shown.")
                row = entries[key]
                if row["value"] != value:
                    lines[row["line"]] = row["prefix"] + value + row["tail"]
                    changes.append({"label": FIELDS[key][0], "before": display(key, row["value"]), "after": display(key, value)})
            after = encode_ini("".join(lines), data)
        token = uuid4().hex
        self.review = {"token": token, "path": path, "edition": edition, "file": file, "before": data,
                       "after": after, "changes": changes, "restore": restore}
        return {"token": token, "changes": changes, "file": str(file), "restore": restore}

    def apply(self, token):
        review = self.review
        if not review or review["token"] != token or not review["changes"]:
            raise ValueError("Review the DLSS 5 changes before saving.")
        file, data, *_ = self.resolve(review["path"], review["edition"])
        if file != review["file"] or data != review["before"]:
            self.review = None
            raise ValueError("The renderer configuration changed on disk. Refresh and review it again.")
        backup = uuid4().hex + ".ini"
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / backup).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        undo_file = self.directory / (config_id(review["path"]) + "-undo.json")
        previous_undo = read_json(undo_file, None, 4096)
        write_json(undo_file,
                   {"ini": str(file), "before": digest(data), "after": digest(review["after"]), "backup": backup})
        staged = file.with_name(".skytune-nr-" + uuid4().hex + ".tmp")
        try:
            with staged.open("xb") as stream:
                stream.write(review["after"])
                stream.flush()
                os.fsync(stream.fileno())
            if file.read_bytes() != data:
                raise ValueError("The renderer configuration changed on disk. Refresh and review it again.")
            os.replace(staged, file)
        except OSError:
            # A denied write must not remove the recovery for an earlier successful apply.
            try:
                unchanged = file.read_bytes() == data
            except OSError:
                unchanged = False
            if unchanged:
                if isinstance(previous_undo, dict):
                    write_json(undo_file, previous_undo)
                else:
                    undo_file.unlink(missing_ok=True)
            raise
        finally:
            staged.unlink(missing_ok=True)
        self.review = None
        return {"changed": len(review["changes"]), "restored": review["restore"]}
