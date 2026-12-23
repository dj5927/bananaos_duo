# Changes

## 0.8.0-alpha.6

- Select the in-game menu from the actual per-launch frontend, not a stored preference. BananaFront uses its native Banana menu with an idempotent open command; RetroArch uses the original Banana game menu and opens the advanced RetroArch menu only when explicitly requested.
- Bound unavailable frontend and menu command waits, avoid redundant physical/touch toggles, and keep menu presentation responsive during lease transitions.
- Queue the lower Home/Library panel first on the verified independent Duo profile, skip idle backoff for new damage, and use bounded tiled rotation copies without changing pixel geometry.
- Keep Duo menu PCM warm on the actual route, normalize mono/stereo clips to the shared format, and keep ALSA setup/close off the cue mutex. Discard stale cues across game/microphone handoff.
- Diagnose separate panel work and audio phases. Field testing is still needed for physical smoothness and audible latency.
- Restore the previous Alpha.5 compiler/download cache before the broader cache fallback.

## 0.8.0-alpha.5

- Enable partial scanout and independent panel updates by default on the verified Duo Lite two-panel profile, without requiring fixed connector names.
- Keep the menu PCM primed through the first minute after startup so the delayed first menu cue does not fall outside the warm window.
- Apply the forced Nintendo/Xbox face layout in the Duo-only gameplay append config and log the selected layout per system.
- Increase the reusable compiler cache limit from 2 GB to 8 GB.
- Emit bounded Duo Lite menu diagnostics for PCM open/setup and first-cue acceptance, plus per-panel frame interval percentiles and long gaps.

## 0.8.0-alpha.4

- Restore executable mode on the Duo RetroArch runtime wrapper so BananaFront and RetroArch/LeaFront launches can reach their runner.
- Honor the user's explicit BananaFront choice even when RetroArch Hardcore is enabled; Hardcore achievements are unavailable for that BananaFront game session.
- Prime Duo menu audio during UI startup so the first cue and its game handoff do not pay the cold ALSA device-open delay.


## 0.1.0-alpha.46

- Initialize the upper touchscreen after panel power-up and expose both touchscreens to apps.
- Associate compositor touch devices with their physical panels and map rotated, unequal panels in native UI and SDL apps.

## 0.1.0-alpha.45

- Remove the multi-row home frame and page counter, and use the themed horizontal scroll rail for page navigation.
- Enlarge the selected grid tile with a thicker accent-colored outline; match edit controls to the system face buttons.

## 0.1.0-alpha.44

- Restore the original one-row home bubble, carousel and normal bottom face buttons.
- Show and activate zoom controls only in editing; keep compact multi-row layouts.

## 0.1.0-alpha.43

- Group emulators before apps by default and add an X-button home editor with persistent icon ordering.
- Add one-to-four-row home layouts, touch zoom controls and an optional home shortcut for installed PortMaster ports.

## 0.1.0-alpha.42

- Poll SDL nonblocking ALSA playback at 1 ms instead of sleeping at least one complete hardware period, and prefill two periods in a three-period playback buffer to avoid repeated refill underruns on the Duo Lite.

## 0.1.0-alpha.41

- Reset Qualcomm PCM queue and DSP ring positions on stream preparation so audio can recover after underruns instead of remaining silently stalled.
- Includes the Slopetanium v0.3.2-beta seed for fresh cards; existing independent app updates remain untouched.

## 0.1.0-alpha.40

- Kept SDL ALSA playback interruptible so closing a game cannot wait forever in a blocked audio write.
- Seeds Slopetanium v0.3.2-beta with correct legacy-port routing, cached startup checks and faster menu composition; existing independent app updates are preserved.

## 0.1.0-alpha.39

- Fixed Slopetanium startup on exFAT cards without data-partition symlinks.
- Moved Slopetanium itself to writable storage with atomic independent updates and rollback.
- Kept persistent settings, downloads and backups on the data card.

## 0.1.0-alpha.38

- Fixed gamepad registration when the optional rumble motor fails to initialize.
- Removed synchronous haptic module loading from the asynchronous gamepad probe.
- Kept button/axis mapping unchanged; expose force feedback only with a ready motor.

## 0.1.0-alpha.37

- Replaced the old Store with pinned, firmware-built Slopetanium on the home menu.
- Kept PortMaster package installation in its standard Ports folder.
- Added individual home tiles for installed native apps, refreshed immediately after Slopetanium exits.
- Separated immutable manager code from persistent settings/cache and upstream app payloads.
- Added the Duo Lite top-panel rotation profile and first-run checksum-verified vanilla PortMaster bootstrap.

## 0.1.0-alpha.27

- Added native speaker/headphone routing, jack switching and physical volume control for the integrated Duo Lite audio card.
- Included the Duo Lite ALSA UCM profiles and writable runtime mixer configuration.
- Fixed the built-in microphone's missing VA PDM-clock and MIC BIAS1 dependencies; verified capture with an acoustic tone test.
- Added Settings → Display & sound → Microphone test using the standard BananaOS theme, live level meter and RAM-only five-second recording/playback.
- Released launcher audio while the microphone test is open, preventing playback conflicts and menu clicks in recordings.
- Adapted the volume indicator to the wide launcher and added its handling to the single-screen game panel.
- Retained the existing kernel quiet-fan ceiling and emergency cooling policy.

Known issue: a known-working headset microphone is detected, but capture remains silent. The corrected SoundWire mapping alone does not resolve it.

## 0.1.0-alpha.26

- Published the Duo Lite port as pinned upstream submodules, patches and device files.
- Added public GitHub release discovery with independent port versions.
- Retained BananaOS A/B package/download/write/checksum behavior and added OpenABL boot/recovery handling.
- Added tests for interrupted writes, damaged read-back, repeated installs before reboot, fresh-image paths, wrong-board packages and release ordering.
- Added Docker build and GitHub Actions check/build/release workflows, manifests and corresponding-source packaging.

Includes the Alpha25 emulator additions and earlier native firmware work: unequal-panel widescreen UI, original in-game menu, quiet fan/charging LED policy, Wi-Fi, sleep/wake, BananaDS and native Adreno emulation. The unchanged ROCKNIX OpenABL folder remains on the image's boot partition. Current limits are listed in `docs/STATUS.md`.
