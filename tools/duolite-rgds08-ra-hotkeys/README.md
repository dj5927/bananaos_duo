# Duo Lite: RG DS .38 hotkey trial for stock RetroArch

Source-only, disabled in every default. This branch is based on the exact
[Duo Lite alpha.65 tag](https://github.com/dj5927/bananaos_duo/commit/4e1a00505dc23f505001aeccf03e8934ed9e9840)
and imports the common hotkey convention from our
[RG DS v0.8.0.38](https://github.com/dj5927/BananaLinux/commit/760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32),
not an RG DS binary, config wholesale, or updater.

| Physical chord | Action | Stock SDL GameController binding |
| --- | --- | --- |
| F + L1 | Load current state slot | Guide button 5 + shoulder button 9 |
| F + L2 | Toggle FPS | Guide button 5 + trigger axis +4 |
| F + R1 | Save current state slot | Guide button 5 + shoulder button 10 |
| F + R2 | Toggle fast forward | Guide button 5 + trigger axis +5 |

Alpha.65 RetroArch already declares the first load, save, and fast-forward
bindings. The candidate emits only `input_fps_toggle_axis = "+4"` and
`video_font_enable = "true"` into the existing temporary append config. This
allows stock RetroArch's native text overlay for the duration of the qualified
session. It leaves existing save/load notification settings, menu routing,
standalone emulators, lower panel and the three existing binds unchanged.
The same font switch can make other native RetroArch text visible during the
trial. Inspect the upper display before broadening to more platforms.

## Scope and reversibility

The guarded source candidate has no new settings UI and no release/OTA. It
does not add this feature to an installed, unmodified alpha.65. On a separately
validated developer build only, the local card opt-in would be
`ra_hotkeys_038_trial.psx = on` in Banana's settings file. Removing the entry
or setting it to `off` immediately restores the original behavior on the
next launch. Nothing persists in RetroArch's configuration from the helper.

Only the OS's exact PCSX-ReARMed PSX route, one recognized stock Duo gamepad
in pre-launch udev metadata, and known alpha.65 RetroArch, SDL, core, base
config and controller mapping digests qualify. Check with no external pads;
the helper does not monitor devices connected after launch. A remapped
trigger, relevant user config (even an explicit `nul`), config include or
redirect, PSX override, unrecognized image component or controller keeps the
trial off. An unrelated user setting does not get modified. This intentionally
conservative pilot may leave an existing heavily configured RetroArch setup
unchanged. Do not reset someone's configuration to enable the trial.

The stock RG DS/Duo convention must not replace Duo's button numbers. The
pinned Duo DT/rsinput identify digital inputs; its shipped GUID table maps raw
F/L1/R1/L2/R2 as b10/b4/b5/b6/b7. SDL translates those as the table above,
including trigger axes. Duo's installed GBA/GBC/GB/NES/SNES/MD/C64/ZX Spectrum
profiles already assign R2 alone to fast forward, so those systems are not
eligible here. Citra, standalone emulators, shader paths and animation/scanout
are not touched.

## Reproduce cloud verification

Use the known alpha.65 rootfs (SHA-256
`38d4297451dcbb514adceba1427cac2f605b397efdb14400ddd79efd6b111709`),
its ARM64 runtime libraries and `retroarch.real`, native `unsquashfs`, and QEMU
user mode. No boot, system settings, content or hardware access is required.

1. Run `python3 -B test-policy.py <alpha.65-rootfs.squashfs> <unsquashfs> <scratch> <new-verified-append.cfg>`.
   This tests the actual shell policy with the published image's files and
   fake udev metadata. It verifies that user config and stock input files
   remain byte- and timestamp-identical.
2. Compile the original `fixture-retro.c` as an ARM64 shared libretro module
   (`-march=armv8-a -mtune=cortex-a73 -std=c11 -Wall -Wextra -Werror -fPIC -shared`),
   using public SDL 2.32.10 headers, a public libretro API v1 header and stock
   SDL libraries. This is a synthetic module, not the PSX core or a ROM.
3. Run `sh test-runtime.sh <qemu-aarch64> <alpha.65-runtime-root> <retroarch.real> <fixture.so> <verified-append.cfg> <virtual-SDL-lib-dir> <scratch> <new-evidence-dir>`.
   The two parser cases use the exact shipped RetroArch and SDL in a null
   graphics session and verify effective parsed bindings. For the other three
   cases use an ARM64 build of [official SDL 2.32.10](https://github.com/libsdl-org/SDL/commit/5d249570393f7a37e037abf22cd6012a4cc56a71)
   with `SDL_HIDAPI=ON`, `SDL_VIRTUAL_JOYSTICK=ON` and `SDL_HIDAPI_LIBUSB=OFF`.
   Stock SDL does not support the virtual-joystick API; this alternative
   library is **only** for cloud QA and must not be installed or packaged.
   The synthetic device uses the stock mapping fields with its virtual GUID
   and no real device. The tested RetroArch executable stays byte-identical
   in both modes.

Stock and candidate runtime cases verify save/load callbacks, FF on/off,
and that ordinary shoulder/trigger inputs continue reaching the emulated game
without F. The candidate alone toggles the running frontend's FPS state.
This is not physical pad, FPS overlay pixels, real games, real GPU or OTA
validation. Those and the existing user's custom settings must be checked
before any decision to enable or broaden the route.

Verified here: 26 policy fixtures and 5 ARM64 RetroArch cases passed.
