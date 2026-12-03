"""SkyTune Pro features. The free build does not import this module.

Measured A/B uses frame-time CSVs. PresentMon is not bundled.
Official builds: https://github.com/GameTechDev/PresentMon/releases (MIT).
Snapshot history lists backups SkyTune already made and can trim old ones.
"""
import os, json, math, shutil, subprocess

def trim_backups(cfg_path, keep):
    """Delete older settings backups beyond keep. Does not touch the live file. keep must be at least 1."""
    keep = int(keep)
    if keep < 1: raise ValueError("Keep at least one backup.")
    from msfs_tweaker import list_backups, review_sidecar
    files = list_backups(cfg_path)
    old = files[:-keep] if len(files) > keep else []
    for path in old:
        for extra in (path, review_sidecar(path)):
            if os.path.isfile(extra):
                try: os.remove(extra)
                except OSError: pass
        folder = path + ".bindings"
        if os.path.isdir(folder): shutil.rmtree(folder, ignore_errors=True)
    return len(old)

# PresentMon is not bundled. The official build is MIT licensed: https://github.com/GameTechDev/PresentMon
PRESENTMON_URL = "https://github.com/GameTechDev/PresentMon/releases"
AB_PROCESSES = {"2024": "FlightSimulator2024.exe", "2020": "FlightSimulator.exe"}

def presentmon_command(exe, process_name, output_file, seconds):
    """Documented PresentMon 2 console flags. The caller starts the process; this only builds the command."""
    seconds = int(seconds)
    if seconds not in (60, 90, 120): raise ValueError("Capture length must be 60, 90 or 120 seconds.")
    if process_name not in AB_PROCESSES.values(): raise ValueError("Unknown simulator process.")
    return [exe, "--process_name", process_name, "--output_file", output_file, "--timed", str(seconds)]

def start_presentmon(exe, process_name, output_file, seconds, popen=None):
    """Start a capture. Tests pass popen. SkyTune does not invent frame times if this fails."""
    if not exe or not os.path.isfile(exe):
        raise FileNotFoundError("PresentMon was not found. Download it from %s" % PRESENTMON_URL)
    cmd = presentmon_command(exe, process_name, output_file, seconds)
    popen = popen or subprocess.Popen
    return popen(cmd)

def frame_times_from_csv(text):
    """Read PresentMon, CapFrameX or FrameView CSV when a frame-time column is present. No other layout is guessed."""
    import csv, io
    rows = list(csv.reader(io.StringIO(text or "")))
    if len(rows) < 2: raise ValueError("The CSV has no frame rows.")
    header = [c.strip().lower() for c in rows[0]]
    idx = None
    for name in ("msbetweenpresents", "frametime", "frame_time"):
        if name in header:
            idx = header.index(name); break
    if idx is None:
        raise ValueError("No frame-time column. Expected MsBetweenPresents or FrameTime.")
    times = []
    for row in rows[1:]:
        if idx >= len(row) or not str(row[idx]).strip(): continue
        try: value = float(row[idx])
        except ValueError: continue
        if value > 0: times.append(value)
    if len(times) < 30: raise ValueError("Not enough frame times to measure.")
    return times

def _percentile(sorted_values, p):
    n = len(sorted_values)
    if n == 1: return sorted_values[0]
    pos = min(n - 1, max(0, int(round(p * (n - 1)))))
    return sorted_values[pos]

def frame_metrics(times):
    """Numbers from the frames that were supplied. An empty list is refused."""
    if not times: raise ValueError("No frame times.")
    ordered = sorted(times)
    n = len(ordered)
    mean = sum(ordered) / n
    def low_fps(frac):
        cut = max(1, int(round(n * frac)))
        slow = ordered[-cut:]
        return 1000.0 / (sum(slow) / len(slow))
    median = ordered[n // 2]
    return {
        "frames": n,
        "avg_fps": 1000.0 / mean,
        "low_1_fps": low_fps(0.01),
        "low_01_fps": low_fps(0.001),
        "p99_ms": _percentile(ordered, 0.99),
        "pct_over_33ms": 100.0 * sum(1 for t in ordered if t > 33.3) / n,
        "stutters": sum(1 for t in times if t > max(33.3, 2 * median)),
    }

def _mann_whitney_p(a, b):
    """Two-sided p from the normal approximation. Small samples return 1 so they cannot decide a verdict."""
    import math
    def take(xs, cap=1200):
        if len(xs) <= cap: return list(xs)
        step = len(xs) / float(cap)
        return [xs[int(i * step)] for i in range(cap)]
    a, b = take(a), take(b)
    n1, n2 = len(a), len(b)
    if n1 < 8 or n2 < 8: return 1.0
    pooled = [(v, 0) for v in a] + [(v, 1) for v in b]
    pooled.sort(key=lambda item: item[0])
    ranks = [0.0] * len(pooled)
    i = 0
    while i < len(pooled):
        j = i
        while j + 1 < len(pooled) and pooled[j + 1][0] == pooled[i][0]: j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1): ranks[k] = avg
        i = j + 1
    rank_sum = sum(ranks[k] for k, item in enumerate(pooled) if item[1] == 0)
    u = rank_sum - n1 * (n1 + 1) / 2.0
    mu = n1 * n2 / 2.0
    sigma = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12.0)
    if sigma == 0: return 1.0
    z = abs(u - mu) / sigma
    return math.erfc(z / math.sqrt(2.0))

def _run_fps(times):
    mean = sum(times) / len(times)
    return 1000.0 / mean if mean else 0.0

def ab_verdict(before_runs, after_runs):
    """Keep, Roll back, or Inconclusive. A difference inside the run-to-run noise is Inconclusive."""
    before_runs = [r for r in before_runs or [] if r]
    after_runs = [r for r in after_runs or [] if r]
    if len(before_runs) < 2 or len(after_runs) < 2:
        return {"verdict": "Inconclusive", "reason": "Use 2 or more runs on each side. One run cannot be told from noise.",
                "before": frame_metrics(before_runs[0]) if before_runs else None,
                "after": frame_metrics(after_runs[0]) if after_runs else None}
    before_fps = [_run_fps(r) for r in before_runs]
    after_fps = [_run_fps(r) for r in after_runs]
    def spread(xs):
        mu = sum(xs) / len(xs)
        return (sum((x - mu) ** 2 for x in xs) / len(xs)) ** 0.5
    noise = max(spread(before_fps), spread(after_fps))
    diff = (sum(after_fps) / len(after_fps)) - (sum(before_fps) / len(before_fps))
    p = _mann_whitney_p([t for run in before_runs for t in run], [t for run in after_runs for t in run])
    before_m, after_m = frame_metrics([t for run in before_runs for t in run]), frame_metrics([t for run in after_runs for t in run])
    base = {"before": before_m, "after": after_m, "fps_change": diff, "noise_fps": noise, "p": p}
    if abs(diff) <= max(noise, 0.5) or p > 0.05:
        base.update(verdict="Inconclusive", reason="The change is inside the run-to-run noise.")
        return base
    if diff > 0:
        base.update(verdict="Keep", reason="The later runs are faster than the noise between repeats.")
    else:
        base.update(verdict="Roll back", reason="The later runs are slower than the noise between repeats.")
    return base

def ab_result_document(verdict, version="1.7.0"):
    """Local JSON. No file paths and no account name."""
    doc = {"format": "skytune-ab", "version": 1, "app_version": version}
    for key in ("verdict", "reason", "fps_change", "noise_fps", "p", "before", "after"):
        if key in (verdict or {}): doc[key] = verdict[key]
    return doc

def chart_points(times, width=360):
    """Downsample frame times for the chart. Empty input draws nothing."""
    if not times: return []
    width = max(2, int(width))
    if len(times) <= width: return list(times)
    step = len(times) / float(width)
    return [times[int(i * step)] for i in range(width)]

def draw_chart(canvas, times):
    """Draw frame times. An empty series clears the canvas and draws nothing."""
    canvas.delete("all")
    w = max(canvas.winfo_width(), 320)
    h = max(canvas.winfo_height(), 120)
    pts = chart_points(times, max(2, w - 16))
    if not pts:
        return
    lo, hi = min(pts), max(pts)
    span = hi - lo or 1
    coords = []
    for i, value in enumerate(pts):
        x = 8 + (w - 16) * i / max(1, len(pts) - 1)
        y = 8 + (h - 16) * (1 - (value - lo) / span)
        coords.extend((x, y))
    if len(coords) >= 4:
        canvas.create_line(*coords, fill="#d97706", width=2)

def add_controls(parent, api):
    """Add the Pro buttons. api supplies Tk widgets and the free app's restore callback."""
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    link = api["link"]
    link(parent, "Test a change…", lambda: open_ab(api),
         "Measure a before and after with frame-time CSVs. PresentMon is optional and is not bundled.").pack(side="left", padx=(14, 0))
    link(parent, "Snapshot history…", lambda: open_history(api),
         "Every backup, with the date and what changed. Restoring still asks, and a safety copy is made first.").pack(side="left", padx=(14, 0))

def open_ab(api):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root, T = api["root"], api["T"]
    d = tk.Toplevel(root); d.title("Test a change – SkyTune Pro"); d.configure(bg=T["bg"]); d.transient(root)
    d.geometry("760x640+%d+%d" % (root.winfo_rootx() + 40, root.winfo_rooty() + 30))
    wrap = ttk.Frame(d, padding=12); wrap.pack(fill="both", expand=True)
    ttk.Label(wrap, text="Fly the same short segment before and after. SkyTune only uses frame times you capture or import.",
              wraplength=700).pack(anchor="w")
    ttk.Label(wrap, text="PresentMon is separate and MIT licensed. Download it from " + PRESENTMON_URL,
              wraplength=700).pack(anchor="w", pady=(4, 8))
    seconds = tk.StringVar(value="60")
    exe_var = tk.StringVar()
    row = ttk.Frame(wrap); row.pack(fill="x")
    ttk.Label(row, text="Seconds").pack(side="left")
    ttk.Combobox(row, textvariable=seconds, values=("60", "90", "120"), width=6, state="readonly").pack(side="left", padx=8)
    ttk.Entry(row, textvariable=exe_var, width=48).pack(side="left", padx=8)
    ttk.Button(row, text="Find PresentMon…", command=lambda: exe_var.set(
        filedialog.askopenfilename(parent=d, title="PresentMon.exe", filetypes=[("PresentMon", "*.exe"), ("All", "*.*")]) or exe_var.get()
    )).pack(side="left")
    state = {"before": [], "after": []}
    summary = tk.StringVar(value="No capture yet.")
    canvas = tk.Canvas(wrap, height=140, bg=T["card"], highlightthickness=0)
    canvas.pack(fill="x", pady=8)
    ttk.Label(wrap, textvariable=summary, wraplength=700, justify="left").pack(anchor="w")

    def process_name():
        return AB_PROCESSES.get(api["edition"](), "FlightSimulator2024.exe")

    def show():
        result = ab_verdict(state["before"], state["after"])
        state["result"] = result
        if not state["before"] and not state["after"]:
            summary.set("No capture yet."); canvas.delete("all"); return
        lines = [result.get("verdict", ""), result.get("reason", "")]
        for side in ("before", "after"):
            m = result.get(side)
            if not m: continue
            lines.append("%s: avg %.1f FPS, 1%% low %.1f, 0.1%% low %.1f, p99 %.1f ms, %.1f%% over 33.3 ms, %d stutters" % (
                side, m["avg_fps"], m["low_1_fps"], m["low_01_fps"], m["p99_ms"], m["pct_over_33ms"], m["stutters"]))
        summary.set("\n".join(lines))
        last = (state["after"] or state["before"])[-1]
        draw_chart(canvas, last)

    def capture(side):
        try:
            import tempfile
            out = os.path.join(tempfile.mkdtemp(), "capture.csv")
            proc = start_presentmon(exe_var.get(), process_name(), out, int(seconds.get()))
            proc.wait(timeout=int(seconds.get()) + 30)
            times = frame_times_from_csv(open(out, encoding="utf-8", errors="replace").read())
        except Exception as e:
            messagebox.showerror("SkyTune Pro", str(e), parent=d); return
        state[side].append(times); show()

    def import_csv(side):
        path = filedialog.askopenfilename(parent=d, title="Frame-time CSV", filetypes=[("CSV", "*.csv"), ("All", "*.*")])
        if not path: return
        try: times = frame_times_from_csv(open(path, encoding="utf-8", errors="replace").read())
        except Exception as e:
            messagebox.showerror("SkyTune Pro", str(e), parent=d); return
        state[side].append(times); show()

    buttons = ttk.Frame(wrap); buttons.pack(fill="x", pady=8)
    ttk.Button(buttons, text="Capture before", command=lambda: capture("before")).pack(side="left")
    ttk.Button(buttons, text="Capture after", command=lambda: capture("after")).pack(side="left", padx=6)
    ttk.Button(buttons, text="Import before CSV", command=lambda: import_csv("before")).pack(side="left", padx=6)
    ttk.Button(buttons, text="Import after CSV", command=lambda: import_csv("after")).pack(side="left")

    def save():
        if "result" not in state:
            summary.set("No capture yet."); return
        dest = filedialog.asksaveasfilename(parent=d, title="Save the measurement", defaultextension=".json",
                                            initialfile="SkyTune-ab.json", filetypes=[("JSON", "*.json")])
        if not dest: return
        doc = ab_result_document(state["result"], api["version"])
        json.dump(doc, open(dest, "w", encoding="utf-8"), indent=1)
        summary.set(summary.get() + "\nSaved on this PC. It was not uploaded.")

    def roll():
        result = state.get("result") or {}
        if result.get("verdict") != "Roll back":
            messagebox.showinfo("SkyTune Pro", "Roll back is offered when the later runs are slower than the noise.", parent=d); return
        d.destroy(); api["restore_latest"]()

    foot = ttk.Frame(wrap); foot.pack(fill="x")
    ttk.Button(foot, text="Save JSON", command=save).pack(side="left")
    ttk.Button(foot, text="Roll back", command=roll).pack(side="left", padx=8)
    ttk.Button(foot, text="Close", command=d.destroy).pack(side="right")

def open_history(api):
    import tkinter as tk
    from tkinter import ttk, messagebox
    root, T = api["root"], api["T"]
    d = tk.Toplevel(root); d.title("Snapshot history – SkyTune Pro"); d.configure(bg=T["bg"]); d.transient(root)
    d.geometry("720x520+%d+%d" % (root.winfo_rootx() + 50, root.winfo_rooty() + 40))
    wrap = ttk.Frame(d, padding=12); wrap.pack(fill="both", expand=True)
    ttk.Label(wrap, text="Each row is a backup SkyTune made. Restoring asks first and keeps a safety copy of the current file.",
              wraplength=680).pack(anchor="w")
    lb = tk.Listbox(wrap, height=12, activestyle="none")
    lb.pack(fill="both", expand=True, pady=8)
    items = []
    def reload():
        nonlocal items
        items = list(reversed(api["list_backups"]()))
        lb.delete(0, "end")
        for path in items:
            review = api["read_review"](path) or {}
            lb.insert("end", api["backup_label"](path, review))
        if items: lb.selection_set(0)
    reload()
    keep = tk.StringVar(value="20")
    row = ttk.Frame(wrap); row.pack(fill="x")
    ttk.Label(row, text="Keep last").pack(side="left")
    ttk.Spinbox(row, from_=1, to=100, textvariable=keep, width=6).pack(side="left", padx=6)
    def do_trim():
        if not messagebox.askyesno("SkyTune Pro", "Delete older backups beyond the last %s? The current settings file stays." % keep.get(), parent=d, default="no"):
            return
        n = trim_backups(api["cfg_path"](), int(keep.get()))
        reload()
        messagebox.showinfo("SkyTune Pro", "Removed %d older backup%s." % (n, "" if n == 1 else "s"), parent=d)
    def do_restore():
        sel = lb.curselection()
        if not sel: return
        src = items[sel[0]]
        d.destroy(); api["restore_path"](src)
    ttk.Button(row, text="Trim older backups", command=do_trim).pack(side="left", padx=8)
    ttk.Button(row, text="Restore selected", command=do_restore).pack(side="right")
    ttk.Button(row, text="Close", command=d.destroy).pack(side="right", padx=8)

