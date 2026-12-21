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

### Optional host geometry and context gate

Run `tests/run-peel-duo-geometry-gate.sh` on Linux with a C11 compiler, EGL/GLES3
development headers, and surfaceless Mesa with no-config-context support. This
does not change the on-device app, release configuration or installed firmware.
It calls the same compositor with synthetic coloured atlases and reads back
both outputs at reduced and actual panel pixel sizes. The test changes source
width/height and crop origins between frames, exercises all row-order pairs,
rejects an invalid lower source without updating either output, and checks the
producer's EGL context, framebuffer, viewport, scissor and mask after every
draw and teardown. It is not a test of the core's Libretro environment
negotiation, physical Adreno/KMS, menus, input, performance, or a running game.

### Optional synthetic plugin startup gate

On a Linux host with Mesa EGL/GLES development packages, run
`sh tests/run-peel-duo-pattern-startup.sh /path/to/libretro-include`.
Pass the directory containing `libretro.h` from the verified upstream source
bundle. The test compiles and loads only this package's fixed synthetic pattern.
It negotiates the Libretro GLES3 environment, renders its first two frames,
checks that an injected pointer is drawn only on the lower image, reads the
oriented top and bottom colors at actual Duo panel dimensions, and tears down
the callback and compositor. It needs no content file, save data, or DRM card.
Software GLES verifies the synthetic path only; the official full GUI, physical
Adreno/KMS and device input still require their own checks.

### Optional image dependency audit

After building the image, run
`python3 tests/audit-peel-duo-runtime.py path/to/rootfs.squashfs` with
`unsquashfs` and `readelf` on the host. It inspects the installed launcher,
AArch64 frontend/probe/pattern, the MSM DRI library and their shared-library
closure in the image without mounting it or running any target binary. This
can separate a missing file, wrong architecture, or missing ABI export from a
render-output bug. EGL extension support, buffer import, display ownership, and
visible output can only be checked on the Duo Lite device.

For a device check, open **Peel 3DS Display Test** from the home menu. The
probe log must show pass for both DSI-1 and DP-1 with identified row order.
The top coloured quadrants must be upright; the lower magenta/cyan marks must
stay at their respective corners, and touching inside the lower image must
move the white pointer without moving the top image. Let it end normally and
verify that both panels return to the launcher. This still measures the
fixed-size synthetic tile, not an emulator or live resolution changes.
