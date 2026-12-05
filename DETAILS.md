# SkyTune — Compatibility and data

Release version: 3.2.0

## Windows games

Game Library opens by default and requires no MSFS settings file. Steam library folders, standard Epic `.item` manifests and installed GOG registry entries are read without executing launch commands. Gameplay EXE selection is explicit and must stay inside the selected discovered installation folder. Other launchers and new metadata formats use Add a game.

Steam-linked games launch through Steam. Other entries launch the selected EXE without shell commands or elevated permissions. If a game needs its own launcher, open it normally there before recording.

PresentMon verifies its bundled binary before recording and targets the selected executable's verified running process ID. A different game with the same EXE filename is not substituted. Recording still depends on the game's rendering path and Windows permissions. Application presents are not final displayed or generated FPS.

NVIDIA controls update supported settings in an existing per-application driver profile. Writes require preview, confirmation and a closed game. Recovery records and shared-profile executable counts are retained. No global driver settings are changed.

## MSFS tools

MSFS 2020/2024 retains native graphics editing, PC/VR profiles, saved drafts, previewed changes, backups, Undo, the cleaner, update-cache review and Community isolation/recovery. These tools do not edit other games' proprietary graphics files. Deleted caches must rebuild; graphics Undo does not recover cleared caches.

## Removed renderer

The DLSS 5 / experimental NR UI, backend actions, linking, configuration writes, model controls and installer downloader were removed in 3.2. Setup includes the app and verified PresentMon recorder. It performs no optional model download. Existing AppData, backups and renderer files already deployed into games are preserved.

## Data and validation

Library, notes, test history and driver recovery records are stored below %APPDATA%\SkyTune\games. Removing a library entry keeps the game and saved history. Normal Steam re-linking preserves the same game ID and records.

The automated suite uses disposable files and mocked driver/recorder operations. Actual gameplay and hardware behaviour across every game have not been validated. Protected applications may prevent executable access or usable frame measurements. No graphics API, GPU vendor or launcher is universally guaranteed.
