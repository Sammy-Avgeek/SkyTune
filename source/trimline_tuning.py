"""Conservative, inspectable tuning based on hardware and one DevMode sample."""
import math
import re

import msfs_tweaker as sim

CAPS = ("keep", "0", "30", "40", "45", "60", "90", "120")
CPU_PATHS = {"Graphics/Terrain/LoDFactor", "Graphics/ObjectsLoD/LoDFactor", "Graphics/Buildings/Quality",
             "Graphics/Procedural/TreesQuality", "Graphics/Procedural/PlantsQuality", "Graphics/Procedural/RocksQuality",
             "Graphics/Procedural/GrassQuality", *[path for path, _label, _tip in sim.TRAFFIC_CATS]}
GPU_PATHS = {"Graphics/VolumetricClouds/Quality", "Graphics/Shadows/Size", "Graphics/HeightFieldShadows/Size",
             "Graphics/ContactShadows/Quality", "Graphics/SSAO/Quality", "Graphics/SSR/Quality",
             "Graphics/VolumetricLights/Quality", "Graphics/Water/FFTSize", "Graphics/RaytracedShadows/Enabled",
             "Graphics/DisplacementMapping/Enabled"}


def sample_readout(text, require_metric=False):
    if not isinstance(text, str) or len(text) > 500:
        raise ValueError("Paste one DevMode sample of up to 500 characters.")
    text = text.strip()
    if not text:
        if require_metric:
            raise ValueError("Include FPS, main-thread time or GPU time in the sample.")
        return {}
    number = r"\d{1,3}(?:[.,]\d{1,2})?"
    patterns = (rf"\b{number}\s*fps\b|\bfps\s*[:=~]?\s*{number}\b",
                rf"\b(?:main[ -]*thread|cpu|mt)\s*(?:frame\s+time|time)?\s*[:=~(]?\s*{number}\s*ms\b",
                rf"\b(?:gpu|graphics(?:\s+queue)?)\s*(?:frame\s+time|time)?\s*[:=~(]?\s*{number}\s*ms\b")
    if any(len(re.findall(pattern, text, re.I)) > 1 for pattern in patterns):
        raise ValueError("Paste one DevMode sample at a time. This text contains multiple FPS or timing values.")
    parsed = sim.parse_overlay(text)
    if parsed.get("limited") == "Mixed":
        raise ValueError("Paste one DevMode sample. This text contains both limit labels.")
    if not parsed or (require_metric and not any(key in parsed for key in ("fps", "main_ms", "gpu_ms"))):
        raise ValueError("Include FPS, main-thread time, GPU time or a clear Limited by line in the sample.")
    return parsed


def performance_focus(sample):
    main, gpu = sample.get("main_ms", 0), sample.get("gpu_ms", 0)
    timed = ("CPU" if main > gpu * 1.15 else "GPU" if gpu > main * 1.15 else "") if main and gpu else ""
    reported = sample.get("limited", "")
    if reported and timed and reported != timed:
        return "", "The limit label and timings point in different directions. No targeted CPU/GPU adjustment is made from this sample."
    if reported:
        return reported, "Your DevMode readout reports a " + ("main-thread (CPU)" if reported == "CPU" else "graphics queue (GPU)") + " limit."
    if timed:
        return timed, "The timings suggest a " + ("main-thread (CPU)" if timed == "CPU" else "graphics queue (GPU)") + " limit; this is an inference from one sample."
    return "", "This sample does not show a clear CPU/GPU limit. The hardware and flight scenario guide the starting point."


def tuning_plan(config, hardware, goal, scenario="", frame_cap="keep", readout="", traffic="SkyTune decides"):
    if goal not in sim.GOALS or traffic not in sim.TRAFFIC_LEVELS:
        raise ValueError("Choose a tuning goal and traffic preference from the list.")
    if scenario not in ("", *sim.SCENARIOS):
        raise ValueError("Choose a flight scenario from the list.")
    if frame_cap not in CAPS:
        raise ValueError("Choose a frame limit from the list.")
    sample = sample_readout(readout)
    preset, proposed, _score, _old_reasons, _technical = sim.plan(hardware, goal)
    proposed = dict(proposed)
    locked = ("aa", "fg") + (("traffic",) if traffic != "SkyTune decides" else ())
    notes = [f"Hardware starting point: {'Balanced' if preset == 'Balanced-30' else preset}. Test it on the aircraft and routes you actually use."]
    if scenario:
        proposed, scene_notes = sim.scenario_adjust(proposed, scenario, hardware, locked)
        notes.extend(scene_notes)
    current = sim.current_values(config)
    focus, evidence = performance_focus(sample) if sample else ("", "")
    if evidence:
        notes.append(evidence)
    applied_focus = focus if goal != "Best visuals" else ""
    if applied_focus:
        # Start from current values so a measured bottleneck does not silently
        # raise the work elsewhere in pursuit of a broad hardware preset.
        desired = proposed
        proposed = {key: current[key] for key in desired if key in current}
        paths = CPU_PATHS if focus == "CPU" else GPU_PATHS
        for key in paths:
            old, new = current.get(key), desired.get(key)
            if isinstance(old, (float, int)) and isinstance(new, (float, int)):
                proposed[key] = min(old, new)
        if focus == "CPU":
            for key, factor in (("Graphics/Terrain/LoDFactor", .85), ("Graphics/ObjectsLoD/LoDFactor", .9)):
                old = current.get(key)
                if isinstance(old, (float, int)):
                    proposed[key] = min(proposed.get(key, old), max(.1, round(math.floor(old * factor * 20 + 1e-8) / 20, 2)))
            if "traffic" not in locked:
                for key, _label, _tip in sim.TRAFFIC_CATS:
                    old = current.get(key)
                    if isinstance(old, (float, int)) and old >= 1:
                        proposed[key] = min(proposed.get(key, old), old - 1)
            notes.append("This pass reduces main-thread work through detail distance and eligible traffic settings. Cloud, texture and shadow quality stay as they are.")
        else:
            key = "Graphics/VolumetricClouds/Quality"
            if isinstance(current.get(key), (float, int)):
                proposed[key] = min(proposed.get(key, current[key]), max(0, current[key] - 1))
            for key in ("Graphics/RaytracedShadows/Enabled", "Graphics/DisplacementMapping/Enabled"):
                if key in current:
                    proposed[key] = 0
            key = "Graphics/Shadows/Size"
            if isinstance(current.get(key), (float, int)):
                lower = [size for size in (768, 1024, 1536, 2048) if size < current[key]]
                if lower:
                    proposed[key] = min(proposed.get(key, current[key]), max(lower))
            notes.append("This pass reduces graphics work through clouds, shadows and surface effects. Terrain/object distance and texture resolution stay as they are; traffic follows your explicit preference.")
        notes.append("The measured limit takes priority over adding detail for the flight scenario. One sample cannot predict your next flight’s frame rate.")
        preset = ("CPU" if focus == "CPU" else "GPU") + " focused"
    elif focus and goal == "Best visuals":
        notes.append("Best visuals keeps image quality as the priority. Choose Balanced or Smooth & steady to focus a performance pass on the measured limit.")
    if traffic != "SkyTune decides":
        proposed.update(sim.traffic_for_level(traffic))
        notes.append(f"Your explicit {traffic.lower()} traffic preference is kept.")
    if frame_cap == "keep":
        proposed.pop("Video/FrameLimiter", None)
        notes.append("Your current simulator frame limit is kept. A limit is a pacing choice, not a predicted frame rate.")
    else:
        proposed["Video/FrameLimiter"] = int(frame_cap)
        notes.append("Simulator frame limit: " + (f"{frame_cap} FPS. This caps output; it does not guarantee that performance." if frame_cap != "0" else "unlimited, as you selected."))
    notes.append("Display resolution, render scaling, anti-aliasing and frame generation are kept.")
    visible_note = evidence + (" Best visuals remains the priority." if focus and goal == "Best visuals" else "")
    return preset, proposed, notes, {"focus": applied_focus, "sample": sample, "scenario": scenario, "frame_cap": frame_cap, "note": visible_note}


def explain_change(path):
    if path.startswith("GraphicsVR/"):
        path = path.replace("GraphicsVR/", "Graphics/", 1)
    if path == "Graphics/Preset":
        return {"workload": "Custom setup", "explanation": "MSFS needs its Custom preset to keep individual graphics choices. This follows the graphics changes you select."}
    if path == "Video/FrameLimiter":
        return {"workload": "Frame pacing", "explanation": "Limits the simulator’s output. A cap can improve pacing but also limits peak FPS; it does not make an overloaded frame faster."}
    if path == "Graphics/Texture/Quality":
        return {"workload": "Video memory", "explanation": "Higher-resolution textures use more VRAM. Lower resolution leaves more room for complex aircraft and airports, at the cost of close-up detail."}
    if path == "Graphics/OffscreenTerrainPreCaching/Quality":
        return {"workload": "System memory", "explanation": "Preloads surrounding scenery to reduce camera-turn loading. Higher levels use more RAM."}
    if path in CPU_PATHS:
        return {"workload": "CPU and scenery", "explanation": "Detail distance, scene complexity and traffic affect the work needed around the aircraft. Lower settings can ease main-thread load, with less detail or fewer objects."}
    if path in GPU_PATHS:
        return {"workload": "GPU effects", "explanation": "Cloud, shadow and surface effects add graphics work. Lower settings can leave more GPU headroom, with simpler effects."}
    tip = next((row[5] for row in sim.SETTINGS if row[0] == path), "Compare the proposed value with your current setting, then test it in the same flight conditions.")
    return {"workload": "Graphics", "explanation": tip}
