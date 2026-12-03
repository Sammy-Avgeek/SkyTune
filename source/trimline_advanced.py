"""Individual graphics edits for the Electron app, using the known MSFS schema."""
import math
import msfs_tweaker as sim


def definitions(extended=False, scope="pc"):
    if type(extended) is not bool:
        raise ValueError("Choose whether to allow beyond-menu values.")
    if scope not in ("pc", "vr"):
        raise ValueError("Choose PC or VR graphics settings.")
    result = {}
    for path, label, group, kind, spec, help in sim.SETTINGS:
        if not path.startswith("Graphics/") or group not in (("ingame", "manual", "advanced") if extended else ("ingame", "manual")):
            continue
        if scope == "vr":
            path = path.replace("Graphics/", "GraphicsVR/", 1)
        result[path] = (label, kind, spec, help)
    return result


def category(path):
    if any(part in path for part in ("PostProcess/", "DOF/", "MotionBlur/", "Bloom/", "Particles/")):
        return "Image effects"
    if any(part in path for part in ("Traffic/", "Characters/", "Fauna/", "GlassCockpits")):
        return "Traffic & cockpit"
    if any(part in path for part in ("Shadow", "SSR/", "SSAO/", "Reflection", "Lights/")):
        return "Lighting & shadows"
    if any(part in path for part in ("Texture/", "Clouds/", "WindShield/", "Water/", "PreCaching/")):
        return "Textures & weather"
    return "Detail & distance"


def describe(config, extended=False, scope="pc"):
    controls = []
    for path, (label, kind, spec, help) in definitions(extended, scope).items():
        if path not in config.index:
            continue
        row = {"path": path, "label": label, "group": category(path), "help": help,
               "current": sim.in_file_label(path, config.get(path)), "kind": "choice" if kind == "choice" else "number"}
        enabled_path = path.rsplit("/", 1)[0] + "/Enabled"
        if path.endswith("/Quality") and config.get(enabled_path) == "0":
            row["help"] += " This effect is currently switched off; changing quality alone keeps it off."
        if kind == "choice":
            row["choices"] = [{"id": "keep", "label": "Keep current"}, *[{"id": str(value), "label": name} for name, value in spec.items()]]
        else:
            factor = 100 if path.endswith("/LoDFactor") else 1
            minimum, maximum, step = spec
            try:
                value = float(config.get(path)) * factor
                if not math.isfinite(value):
                    raise ValueError()
                if factor == 100:
                    row["current"] = f"{value:g} in the graphics menu"
            except ValueError:
                value = minimum * factor
            row.update(value=round(value, 4), min=round(minimum*factor, 4), max=round(maximum*factor, 4),
                       step=round(step*factor, 4), unit="menu value" if factor == 100 else "")
            if factor == 100:
                row["help"] = f"Uses the simulator's menu scale ({minimum*factor:g}–{maximum*factor:g}). Higher distances can increase main-thread load at busy airports and cities."
        controls.append(row)
    return {"controls": controls, "extended": extended, "scope": scope}


def plan(config, values, extended=False, scope="pc"):
    if not isinstance(values, dict):
        raise ValueError("Choose graphics settings from the controls shown.")
    known = definitions(extended, scope)
    proposed = {}
    for path, value in values.items():
        if path not in known or path not in config.index:
            raise ValueError("Choose existing graphics settings from the controls shown.")
        if value == "keep":
            continue
        label, kind, spec, _help = known[path]
        if kind == "choice":
            choices = {str(raw): raw for raw in spec.values()}
            if not isinstance(value, str) or value not in choices:
                raise ValueError(f"Choose a supported value for {label}.")
            proposed[path] = choices[value]
        else:
            factor = 100 if path.endswith("/LoDFactor") else 1
            minimum, maximum, step = spec
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"Enter a number for {label}.")
            raw = value/factor
            if not minimum <= raw <= maximum or abs((raw-minimum)/step-round((raw-minimum)/step)) > .00001:
                raise ValueError(f"Use {minimum*factor:g}–{maximum*factor:g} in steps of {step*factor:g} for {label}.")
            proposed[path] = int(raw) if kind == "int" else raw
    return proposed
