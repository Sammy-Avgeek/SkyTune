# Performance Bottleneck Finder

SkyTune analyses a saved Game Library recording locally. No network request, game injection, settings change or driver write is needed for analysis. Choose the target presented FPS and report whether a frame cap or V-Sync was active **during that recording**. Export creates a text report through the normal Save dialog.

## Measurement contract

The bundled, SHA-256-verified Intel PresentMon 2.6 console recorder now uses its default CSV metrics with GPU/display tracking enabled and input tracking disabled. Both the ordinary recorder and the bounded Windows permission helper use the same options. See [Intel's column definitions](https://github.com/GameTechDev/PresentMon/blob/v2.6.0/README-ConsoleApplication.md#csv-columns) and [accuracy notes](https://github.com/GameTechDev/PresentMon/blob/v2.6.0/README.md#tracking-gpu-work-with-hardware-accelerated-gpu-scheduling-enabled).

`MsBetweenPresents` continues to supply existing FPS, 1% low, p99 and timeline calculations. On the selected process ID's primary swap chain, the parser also reads paired `MsCPUBusy`, `MsGPUBusy` and `MsCPUWait`. Non-finite, missing, negative or out-of-range timings are excluded from hardware assessment without removing otherwise valid present intervals. All-zero GPU timings yield no hardware verdict. Old interval-only recordings remain readable.

CPU busy is elapsed time preparing a frame, not processor utilization or the load on the busiest core. CPU frame period is busy plus wait. GPU busy measures time when at least one GPU engine works for the target process, not whole-system GPU utilization. CPU and GPU work overlap and must not be added together. These measurements do not expose memory pressure, disk stalls, temperatures or the cause of shader-compilation stutter.

## Conservative decision rules (schema version 1)

- Require at least 100 paired frames, at least 80% timing coverage, and a positive median GPU busy time.
- Report a possible intentional limit when the user reports cap / V-Sync enabled. Do not assign CPU or GPU responsibility in that case.
- Withhold a verdict if median GPU busy exceeds the median CPU frame period by more than 25%; scheduling and overlapping work need further investigation.
- For each paired frame, a CPU or GPU lead requires its busy time to occupy at least 85% of the CPU frame period and exceed the other stage by at least 20%. A likely verdict requires this lead in at least 70% of paired frames and the same 20% lead between medians.
- A likely CPU result additionally requires the user to report cap / V-Sync off. Otherwise ask them to check intentional waiting first. The game engine can still contain waits outside Present, so this remains a hypothesis, not proof of CPU saturation.
- Mixed load requires both stages to occupy at least 70% of the period, within 20% of one another, in at least 70% of paired frames. Other results are inconclusive.
- Independently flag p99 intervals of at least 50 ms and twice the average present interval. This flags large tail latency; its absence does not prove stutter-free output.

These thresholds are explainable heuristics, not a trained model or calibrated confidence percentages. Timing coverage describes available data, not diagnostic confidence. Hardware-accelerated GPU scheduling and API instrumentation can affect the estimates. Confirm a hypothesis with repeated tests of the same warmed-up scene, changing one setting at a time. Restore preferred frame caps after diagnostic comparisons.

The FPS goal only sets a frame-time budget (1000 / FPS) and evaluates the recorded average; it does not change the workload classification. Presented FPS does not include final displayed / generated FPS. No hardware upgrade or performance gain is promised.

## Validation

`tests/test_bottleneck.py` covers CPU, GPU, mixed, capped and inconclusive samples; exact coverage / dominance thresholds; NaN, infinity, missing and zero data; process and swap-chain isolation; old recordings; persistence; MSFS recording compatibility; report privacy; read-only analysis; and recorder/helper option parity. Synthetic timings test decision logic and are not evidence of a performance gain on real hardware. Desktop integration checks exercise the secured IPC bridge and actual UI using disposable AppData fixtures. A live gaming run on each supported driver / API remains necessary to assess hardware-specific accuracy.
