# SkyTune v3.4.0

The desktop keeps SkyTune's navy, teal, wing logo and Sierra Originals credit.

## Game workspace

Each Windows game has Overview, Tests & bottleneck, Driver settings, Notes and Recovery tabs. Overview shows the latest saved test and provides a practical next action. The tabs support arrow keys, Home and End. Switching games resets the view to Overview and clears driver review state. Existing benchmarks and notes stay in their original AppData stores.

The NVIDIA section continues to read the selected application's supported profile. Writes still require the existing native review, backup and game-closed checks. Recovery directs users to these existing controls; it does not invent recovery for games whose settings SkyTune does not edit. MSFS backups remain in the dedicated simulator tools.

## App tour

A five-step tour explains the game library, recording, timing analysis, driver settings, cache review and update recovery. New installations open it automatically. Returning users see an invitation, and Settings can replay it. Completion or skipping is stored in AppData/welcome.json as tour_version 1, separately from tuning preferences. Replaying the simulator welcome guide preserves tour completion. No game, driver or graphics changes are performed by the tour.

## Cache inventories

AI Cleaner and Update Cleaner use the existing protected-path traversal to measure eligible files. Each preview includes location, eligible file count, total size, excluded/unreadable counts and up to five largest relative filenames. The inventory keeps at most five examples in memory. Protected directories, redirected roots and links remain excluded. Previewing does not delete files. Actual deletion retains the native confirmation, scan token, simulator-closed and allowlist checks. Cache estimates may change while other programs run; locked files can remain.

## Update checks and recovery

The manual release checker shows an indeterminate progress bar and elapsed wait during the bounded network request. It verifies the existing Flightsim.to listing ID and numeric release version. A failed check never reports the installed version as current. The most recent successful version and date are retained as explicitly historical information. Connection, rate-limit/service and verification failures provide retry, official release pages and setup/recovery help.

Downloads and installation remain user initiated through the official release page and SkyTune Setup. The checker does not silently download or execute installers, and does not claim to verify installation success. SkyTune's GitHub release shortcut is a fixed URL controlled by the main process.

## Validation

Tests cover per-game isolation, saved notes, navigation, tour persistence, cache inventory exclusions, historical update results and offline/rate-limit behavior. Desktop checks use synthetic timing data and disposable cache files. They do not exercise live gameplay, driver writes or deletions of real caches. The installer must also pass the packaged-app checks before being delivered.
