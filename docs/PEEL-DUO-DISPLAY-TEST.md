# Peel 3DS Display Test on Retroid Pocket Duo Lite

This is an experimental firmware display test, not a full Peel 3DS integration.
The home entry runs the Peel dual-panel frontend with a built-in synthetic
colour pattern and input test. The regular Nintendo 3DS/Citra system stays
unchanged. The display test never scans or loads a ROM, a key, a BIOS, or
user game data. No external installation is required.

The test uses the stock menu's display handoff and returns when the app exits.
It records per-run probe and renderer logs under `banana/peel-display-test/`
on the data card. This is a new location for the reproducible CI smoke test;
the earlier private test and its logs are not modified.

The Buildroot package downloads the exact
[Peel v0.2.10 corresponding source](https://github.com/ievy3/Peel-3DS/releases/tag/v0.2.10)
and verifies the archive and notices against the package hash file.
The build compiles only the display frontend, native probe, and synthetic
Libretro pattern. It does not compile or ship a Peel/Azahar emulator core,
private Mesa drivers, firmware files, or cheat databases. The release
corresponding source includes the upstream input, local adaptations and
component notices. Existing Adreno runtime libraries are used.
