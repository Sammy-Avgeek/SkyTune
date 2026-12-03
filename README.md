# SkyTune 3.0.1

Graphics tuning, maintenance and repeatable flight testing for Microsoft Flight Simulator 2020 and 2024 on Windows x64. Created by **Sierra Originals**, powered by **Trimline Engine**.

[Download the Windows release](https://github.com/Sammy-Avgeek/SkyTune/releases/tag/v3.0.1) · [Flightsim.to listing](https://flightsim.to/addon/117307/sky-tune) · [SkyTune YouTube](https://www.youtube.com/channel/UChwInfAzg8ZircKuO2a22nA)

![SkyTune flight desk](screenshots/v3.0.1-flight-desk.png)

## What changed

- Navy and teal flight desk with hardware facts, saved drafts and backup shortcuts.
- Separate PC/VR graphics and display editing, explicit previews, backups and verified Undo.
- Experimental NR model selection, model-dependent readiness checks and prepared-file checksum verification.
- Twelve supported NR controls when present, named NR looks per simulator, and staged INT8/off starting points.
- Mixed-case and UTF-16 renderer configurations, with previous recovery preserved after a denied write.
- Tools & Help with recorder checks and five guided troubleshooting workflows.

## Install

Extract the Windows ZIP and run SkyTuneSetup.exe. Read and accept the installer agreement if you agree, choose your shortcuts and install for your Windows user. The app, Go installer and Intel PresentMon recorder are included. The installer is unsigned. Settings, profiles, captures and recovery data use AppData.

Select your simulator and close MSFS before confirming graphics or renderer changes. Read the proposed values, apply selected changes, then restart the simulator to check the result.

## Experimental NR

SkyTune configures a separately deployed compatible OptiScaler NR renderer. Setup can prepare the pinned package in AppData; deployment beside the simulator executable is a separate step described in the app. NVIDIA/FP8 models require a compatible proprietary runtime supplied separately. Independent INT8/NVFP4 models use the package files on supported hardware. File checks and saved controls do not prove live output. Live NR compatibility and FPS gains have not been verified by this release's automated tests.

This is original SkyTune integration. OptiShade's Fusion Engine, live effects editor and glass-cockpit fix are not included. The NR controls follow the [pinned upstream configuration](https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass/releases/tag/v0.10.0).

## Development and checks

Electron interface, Python backend, Go setup. See source/build_desktop.ps1 for the verified local Electron archive and Forge build. Python 3.14 and Go 1.24 or later are used for current validation.

```powershell
python source/tests/run_release_checks.py
python source/tests/prepare_installer_test_payload.py
cd source/wizard
go test ./...
```

The focused release suite covers NR models/looks/encoding/recovery, components, drafts, native PC/VR controls, previews, Undo, recording and update checks. Legacy tests remain in the source for reference; this is not a claim that the entire historical suite is green. Installer and installed Electron workflows were also checked against disposable sample simulator files. Screenshots use sample settings.

Source work is AI-assisted and reviewed through code inspection and automated checks. Copyright © 2026 Sierra Originals. Third-party components retain their licences and notices.
