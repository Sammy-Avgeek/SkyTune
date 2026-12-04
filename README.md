# SkyTune 3.1

A Windows game library, repeatable performance tests and NVIDIA application-profile controls, alongside the established graphics and maintenance tools for Microsoft Flight Simulator 2020/2024. Created by **Sierra Originals**, powered by **Trimline Engine**.

[Download SkyTune 3.1](https://github.com/Sammy-Avgeek/SkyTune/releases/tag/v3.1.0) · [Flightsim.to](https://flightsim.to/addon/117307/sky-tune) · [YouTube](https://www.youtube.com/channel/UChwInfAzg8ZircKuO2a22nA)

![SkyTune Game Library, shown with sample entries](screenshots/v3.1-game-library.png)

The screenshot uses sample library entries. It does not show a measured result from a real game.

## New in 3.1

- Add a Windows gameplay executable, or find installed Steam titles and link their actual game executable.
- Keep favourites and settings notes for each game. Launch Steam-linked games through Steam, or use the selected executable for other entries.
- Record 30, 60 or 90 seconds with Intel PresentMon, save named tests and compare presented FPS, 1% lows and frame intervals.
- Match the selected executable to its running process and record that process ID, avoiding a different game with the same filename.
- Read supported NVIDIA application-profile settings, preview changes, confirm a write and review the previous SkyTune values for recovery.
- Keep game notes, benchmarks and driver recovery files in `%APPDATA%\SkyTune\games`. Removing a library entry keeps the game and benchmark files.

## Install

Extract **SkyTune-v3.1.0-Windows-x64.zip** and run **SkyTuneSetup.exe**. Review the installer terms, choose your installation folder and shortcuts, then install. Install over your existing SkyTune folder to upgrade. The Electron app, Python Trimline backend and Intel PresentMon recorder are included. The Windows installer is unsigned. User data stays in AppData. Uninstall through Windows Settings → Apps → Installed apps.

## Compatibility

Any selectable Windows gameplay EXE can be added. Recording depends on Windows permissions, PresentMon and the game's rendering path; some protected games cannot supply usable frame data. Measurements describe application presents, not final displayed or generated FPS. Run the same scene under equivalent conditions and repeat tests before drawing conclusions.

NVIDIA controls require a supported NVIDIA driver and an existing application profile. The preview shows how many executable entries share the profile. Global driver settings are not edited. Close the selected game before saving driver changes.

Native graphics editing, PC/VR profiles, drafts, AI advice, cache cleanup, Community isolation and NR linking remain **MSFS-specific**. Adding another game does not make its proprietary settings format editable or deploy DLSS/NR into it.

## MSFS and experimental NR

MSFS tools retain preview, backups and verified Undo, independent PC/VR settings, saved profiles and PresentMon flight tests. Clear caches only after reviewing the proposed cleanup; deleted caches rebuild and cannot be restored by graphics Undo.

Optional NR uses a separately deployed compatible OptiScaler NR renderer. Setup can prepare the pinned package in AppData; deployment beside the simulator is a separate step explained in the app. NVIDIA/FP8 models need a separately obtained compatible proprietary runtime. Independent INT8/NVFP4 models use the package files on supported hardware. File checks and saved controls do not prove live rendering. NR is experimental; no FPS improvement is guaranteed. OptiShade's Fusion Engine, live effects editor and glass-cockpit fix are not bundled.

## Development and validation

Electron interface, Python backend, Go setup. Build with `source/build_desktop.ps1`, the locked Forge dependencies and the verified Electron archive.

```powershell
python source/tests/run_release_checks.py
python source/tests/prepare_installer_test_payload.py
go -C source/wizard test ./...
```

The focused Python suite ran 158 tests: 156 passed and two skipped. Go tests passed. Development and packaged Electron workflows passed using disposable game/simulator fixtures, including search, favourites, notes, benchmark comparison, process selection and preserved UserCfg bytes. Actual gameplay and driver behaviour across every game have not been validated. Historical legacy tests remain for reference; the entire historical suite is not claimed green.

AI-assisted source, reviewed through inspection and automated checks. Copyright © 2026 Sierra Originals. Third-party components retain their own licences and notices.
