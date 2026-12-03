"""Explicit, hardware-checked native MSFS display choices. No DLL replacement."""
import math

import msfs_tweaker as sim

AA = "Video/AntiAliasing"
FG = "Video/FrameGeneration"
LEGACY_FG = "Video/DLSSG"
MULTIPLIER = "Video/NBFramesToGenerate"
MANUAL_PATHS = {AA, FG, LEGACY_FG, MULTIPLIER, "Video/DLSSMode", "Video/FSRMode",
                "Video/PrimaryScaling", "Video/SharpenAmount", "Video/FrameLimiter"}
VR_ALIASES = {path + "VR": path for path in (AA, "Video/DLSSMode", "Video/FSRMode", "Video/PrimaryScaling", "Video/SharpenAmount")}
MANUAL_PATHS.update(VR_ALIASES)


class VrConfig:
    def __init__(self, config):
        self.config = config
        self.index = {base: config.index[path] for path, base in VR_ALIASES.items() if path in config.index}

    def get(self, path):
        return self.config.get(path + "VR")


def hags_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers") as key:
            value = winreg.QueryValueEx(key, "HwSchMode")[0]
        return True if value == 2 else False if value == 1 else None
    except (ImportError, OSError):
        return None


def describe(config, hardware, hags=None, scope="pc"):
    if scope not in ("pc", "vr"):
        raise ValueError("Choose PC or VR display settings.")
    if scope == "vr":
        result = describe(VrConfig(config), hardware, hags)
        for row in result["controls"]:
            row["path"] += "VR"
        result["scope"] = "vr"
        result["notes"] = ["Only existing VR upscaling, render resolution and sharpening fields are changed. PC display choices are kept.",
                           "Close MSFS before saving. Restart and check the simulator's VR graphics menu to verify the result."]
        return result
    gpu = hardware.get("gpu") or "Unknown"
    dlss, framegen, _note = sim.dlss_support(gpu)
    controls = []
    def choices(path, label, values, help):
        if path in config.index:
            controls.append({"path": path, "label": label, "kind": "choice", "current": sim.in_file_label(path, config.get(path)),
                             "choices": [{"id": "keep", "label": "Keep current"},
                                         *[{"id": str(value), "label": name} for value, name in values]], "help": help})
    def number(path, label, minimum, maximum, step, percent, help):
        if path in config.index:
            try:
                raw = float(config.get(path))
                if not math.isfinite(raw):
                    raise ValueError()
                current = f"{raw * (100 if percent else 1):g}" + ("%" if percent else " FPS")
                value = round(raw * (100 if percent else 1), 4)
            except ValueError:
                current, value = "Unrecognised value", minimum
            controls.append({"path": path, "label": label, "kind": "number", "current": current,
                             "value": value, "min": minimum, "max": maximum,
                             "step": step, "percent": percent, "help": help})
    upscalers = [("TAA", "TAA"), ("FSR", "AMD FSR")]
    if dlss is True:
        upscalers.insert(1, ("DLSS", "NVIDIA DLSS"))
    choices(AA, "Anti-aliasing / upscaler", upscalers, "DLSS requires a detected NVIDIA RTX GPU. The simulator's installed implementation is used.")
    quality = [(key, label) for key, label in (("AUTO", "Auto"), ("QUALITY", "Quality"), ("BALANCED", "Balanced"), ("PERFORMANCE", "Performance"))]
    choices("Video/DLSSMode", "DLSS quality", quality, "Used with NVIDIA DLSS. Quality favours clarity; Balanced and Performance render fewer pixels.")
    choices("Video/FSRMode", "FSR quality", quality[1:], "Used with AMD FSR upscaling. This does not change frame generation.")
    number("Video/PrimaryScaling", "TAA render resolution", 50, 200, 5, True, "Used with TAA. 100% is native resolution. Lower values reduce GPU work; higher values render more detail.")
    number("Video/SharpenAmount", "Sharpening", 0, 200, 10, True, "Adjusts the simulator's sharpening value. Too much can introduce halos; compare cockpit text and scenery.")
    modes = [("NONE", "Off"), ("FSRFG", "AMD FSR frame generation")]
    if framegen is True and hags is not False:
        modes.append(("DLSSG", "NVIDIA DLSS frame generation"))
    choices(FG, "Frame generation", modes, "Generated frames improve displayed motion but do not remove a CPU limit. NVIDIA FG requires supported hardware and Windows GPU scheduling.")
    if FG not in config.index:
        choices(LEGACY_FG, "NVIDIA frame generation", [("0", "Off"), *(([("1", "On")]) if framegen is True and hags is not False else [])], "MSFS 2020's NVIDIA frame-generation switch. No AMD mode is written to this legacy switch.")
    limit = sim.frame_generation_multiplier_limit("DLSSG", gpu)
    choices(MULTIPLIER, "Frame-generation multiplier", [(str(value), f"{value+1}x") for value in range(1, limit+1)], "AMD FSR and RTX 40 use 2x. Higher listed native multipliers require RTX 50 and DLSS FG.")
    number("Video/FrameLimiter", "Simulator FPS cap", 0, 240, 1, False, "0 means unlimited. A cap is a pacing choice; it does not guarantee that frame rate.")
    return {"scope": "pc", "gpu": gpu, "hags": "Enabled" if hags is True else "Disabled" if hags is False else "Not verified",
            "dlss": dlss is True, "nvidia_fg": framegen is True and hags is not False,
            "controls": controls, "notes": ["Only settings present in this simulator file can be changed.",
            "Close MSFS before saving, then restart and check the graphics menu. Display resolution, other graphics and VR settings are kept.",
            "Windows GPU scheduling must be enabled for NVIDIA frame generation. A saved setting does not prove the feature is active."]}


def plan(config, hardware, values, hags=None, scope="pc"):
    if scope not in ("pc", "vr"):
        raise ValueError("Choose PC or VR display settings.")
    if scope == "vr":
        if not isinstance(values, dict) or set(values) - VR_ALIASES.keys():
            raise ValueError("Choose VR settings from the controls shown.")
        proposed, _notes = plan(VrConfig(config), hardware, {VR_ALIASES[key]: value for key, value in values.items()}, hags)
        return {key + "VR": value for key, value in proposed.items()}, describe(config, hardware, hags, scope)["notes"]
    if not isinstance(values, dict) or set(values) - MANUAL_PATHS:
        raise ValueError("Choose display settings from the controls shown.")
    description = describe(config, hardware, hags)
    available = {row["path"]: row for row in description["controls"]}
    proposed = {}
    for path, value in values.items():
        if value == "keep":
            continue
        if path not in available:
            raise ValueError("This display setting is not present in the selected simulator file.")
        control = available[path]
        if control["kind"] == "choice":
            if not isinstance(value, str) or value not in [row["id"] for row in control["choices"] if row["id"] != "keep"]:
                raise ValueError(f"Choose a supported option for {control['label']}.")
            proposed[path] = int(value) if path in (LEGACY_FG, MULTIPLIER) else value
        else:
            if type(value) not in (int, float) or not math.isfinite(value) or not control["min"] <= value <= control["max"]:
                raise ValueError(f"Use a value from {control['min']} to {control['max']} for {control['label']}.")
            if abs((value-control["min"]) / control["step"] - round((value-control["min"]) / control["step"])) > .00001:
                raise ValueError(f"Use increments of {control['step']} for {control['label']}.")
            proposed[path] = value/100 if control["percent"] else int(value)
    aa = proposed.get(AA, config.get(AA))
    if "Video/PrimaryScaling" in proposed and aa != "TAA":
        raise ValueError("Choose TAA to change its render resolution. For DLSS or FSR, choose a quality mode instead.")
    for path, mode in (("Video/DLSSMode", "DLSS"), ("Video/FSRMode", "FSR")):
        if path in proposed and aa != mode:
            raise ValueError(f"Choose {mode} upscaling before changing its quality mode.")
        if path == "Video/DLSSMode" and path in proposed and not description["dlss"]:
            raise ValueError("Check your GPU first. DLSS quality controls require a detected NVIDIA RTX GPU.")
    fg = proposed.get(FG, config.get(FG))
    notes = description["notes"][:]
    changing_fg = FG in proposed and proposed[FG] != "NONE" and proposed[FG] != config.get(FG)
    if MULTIPLIER in proposed or changing_fg:
        if fg not in ("FSRFG", "DLSSG"):
            raise ValueError("Choose a frame-generation mode before changing its multiplier.")
        maximum = sim.frame_generation_multiplier_limit(fg, hardware.get("gpu"))
        if MULTIPLIER in proposed and proposed[MULTIPLIER] > maximum:
            raise ValueError("This frame-generation mode supports 2x on the detected GPU.")
        if changing_fg and MULTIPLIER in config.index:
            current = int(float(config.get(MULTIPLIER)))
            if MULTIPLIER not in proposed and current > maximum:
                proposed[MULTIPLIER] = maximum
                notes.append(f"The frame-generation multiplier is reduced to {maximum+1}x for the selected mode as part of this change.")
    if FG in proposed and fg == "DLSSG" and not description["nvidia_fg"]:
        raise ValueError("NVIDIA frame generation needs supported hardware and Windows GPU scheduling.")
    return proposed, notes
