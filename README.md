# SkyTune

A Windows game library, measured performance tests and NVIDIA game-profile controls, with dedicated graphics and maintenance tools for Microsoft Flight Simulator 2020/2024. Created by **Sierra Originals**, powered by **Trimline Engine**.

[Download SkyTune](https://github.com/Sammy-Avgeek/SkyTune/releases/latest) · [Website](https://sammy-avgeek.my.canva.site/skytune) · [Flightsim.to](https://flightsim.to/addon/117307/sky-tune) · [YouTube](https://www.youtube.com/channel/UChwInfAzg8ZircKuO2a22nA)

![SkyTune Game Library with sample entries](screenshots/v3.2-game-library.png)

## Install or update

Download **SkyTuneSetup.exe** from the [latest GitHub release](https://github.com/Sammy-Avgeek/SkyTune/releases/latest) and run it directly. If downloading the Windows ZIP from Flightsim.to, extract it first and run **SkyTuneSetup.exe**. Review the terms, choose shortcuts and install. To upgrade, choose your existing SkyTune installation folder. Setup includes the Electron app, Python Trimline backend and Intel PresentMon recorder. No renderer download is required. The Windows installer is unsigned.

Your library, settings notes, benchmarks and recovery records stay in AppData. SkyTune appears in Windows Settings → Apps → Installed apps.

## Your games

1. Open **Game Library**. It is the opening screen and works without MSFS.
2. Select **Find installed games** to read installed Steam library manifests, standard Epic `.item` metadata and GOG registry entries. Choose the actual gameplay EXE for each title.
3. For other launchers or unsupported discovery formats, use **Add a game** and choose the gameplay EXE manually. Keep using the normal launcher where the game requires it.
4. Record a 30, 60 or 90 second baseline. Save the scene and settings used, change one option in the game and repeat the same scene.
5. Compare presented FPS, 1% lows and frame intervals. Latest-test insights explain the sample without inventing bottlenecks or predicted gains.
6. On supported NVIDIA systems, read the game's application profile, preview changes and confirm them while the game is closed. Recovery records are kept.

Steam-linked entries launch through Steam. Other entries launch the chosen executable; games that need launcher authentication should be opened from their usual launcher. Discovery never executes install scripts or manifest launch commands. Adding the same EXE again keeps the existing notes and tests; linking it to Steam updates its launcher association.

## Compatibility

Any selectable Windows gameplay EXE can be added. Recording depends on Windows recording permissions, PresentMon and the rendering path. Protected games and some launchers may hide their gameplay EXE or suppress usable frame events. Do not change WindowsApps permissions. New or unknown launcher metadata can be handled through manual EXE selection.

Measurements describe application presents, not final displayed or generated FPS. Repeat comparable scenes and warm up shader caches before drawing conclusions. No universal FPS improvement is promised.

NVIDIA controls require a supported NVIDIA driver and an existing application profile. The preview shows how many executable entries share the profile. Global driver settings are not edited. AMD and Intel systems can still use the game library, notes and supported recordings.

Native graphics editing, PC/VR presets and drafts, automatic MSFS advice, cache cleanup and Community isolation remain **MSFS-specific**. Other games use their own graphics menu plus the supported driver controls. SkyTune does not guess proprietary configuration formats.

## Removed in 3.2

The DLSS 5 / experimental neural-rendering feature and its installer downloads have been removed. SkyTune no longer links, installs or writes an OptiScaler NR configuration. Existing user backups, AppData and renderer files previously deployed into games are preserved. Remove an existing external renderer using that renderer's own uninstaller or recovery guidance.

## Development

Electron interface, Python backend and Go setup. Build with `source/build_desktop.ps1`, the locked Forge dependencies and a checksum-verified Electron archive. Intel PresentMon is distributed with its licence.

Focused automated checks cover disposable games, saved frame-data fixtures and mocked driver/recorder operations. Live gameplay across every title has not been validated.

Copyright © 2026 Sierra Originals. All rights reserved. Third-party components retain their own licences.
