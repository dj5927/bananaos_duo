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

### Optional image dependency audit

After building the image, run
`python3 tests/audit-peel-duo-runtime.py path/to/rootfs.squashfs` with
`unsquashfs` and `readelf` on the host. It inspects the installed launcher,
AArch64 frontend/probe/pattern, the MSM DRI library and their shared-library
closure in the image without mounting it or running any target binary. It also
checks ELF version requirements against their actual SONAME providers (for
example GLIBC, GLIBCXX, ALSA and Mesa). It compares version definitions, not all
symbol relocations or driver behavior. A wrong architecture, missing export
or newer ABI version can therefore be separated from a render-output bug. EGL extension support, buffer import, display ownership, and
visible output can only be checked on the Duo Lite device.

For a device check, open **Peel 3DS Display Test** from the home menu. The
probe log must show pass for both DSI-1 and DP-1 with identified row order.
The top coloured quadrants must be upright; the lower magenta/cyan marks must
stay at their respective corners, and touching inside the lower image must
move the white pointer without moving the top image. Let it end normally and
verify that both panels return to the launcher. This still measures the
fixed-size synthetic tile, not an emulator or live resolution changes.

### Standalone source and Duo launch boundary

The latest published beta, [Peel 3DS v0.2.11](https://github.com/ievy3/Peel-3DS/releases/tag/v0.2.11),
supplies a BananaOS Linux AArch64 installer for RG DS Plus and a distinct
[corresponding source bundle](https://github.com/ievy3/Peel-3DS/blob/v0.2.11/THIRD_PARTY.md).
The bundle includes the combined GPLv3 core plus the frontend, menu, component
licenses and build sources. The package's [Mesa build](https://github.com/ievy3/Peel-3DS/blob/v0.2.11/test-device/mesa/README.md)
targets Mali-G52/Panfrost; Linux AArch64 on its own does not imply compatible
Duo Lite/Adreno output. [Peel Brew 3DS](https://github.com/ievy3/Peel-Brew-3DS)
is a separate project.

A native Duo candidate needs independent AArch64 CPU/ABI and graphics checks:
A73/ARMv8-A compilation for both frontend and core, the stock Duo dynamic
loader and versioned system dependencies, the Duo Mesa MSM DRI backend (no
bundled Panfrost driver or Mali shader objects), the established upper panel
rotation/lower touch route, and normal return of both panels to the launcher.
A licensed, unprotected homebrew test can validate first frame/input/exit;
the synthetic display test is not a substitute for it. Retain Citra and
existing saves and leave native activation disabled until those checks pass.
