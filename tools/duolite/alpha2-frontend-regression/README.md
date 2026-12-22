# Duo Lite alpha.2 frontend regression review

Source-only isolations, based on exact [public alpha.2 tag](https://github.com/dj5927/bananaos_duo/releases/tag/v0.8.0-alpha.2) (`35b612d94d88a90bc1039cb5980eef37e9087487`).
No default, workflow, image, release, on-device operation or save migration.
The patches in this directory do not become active merely by landing here.

## What the shipped alpha.2 image actually does

The measured released OTA and rootfs SHA-256 are, respectively,
`fa8965665b6d8e409967b59dba42e1fc514d0c5deeb6701839aa7f6bab2faf36` and
`f9522cc09d2b6d84f3231a9a40cde3b1161c651b5d924b0a7629bb752fcb4ae4`.
Read-only SquashFS extraction and comparisons verified exact matches for
`run-retroarch`, `run-bananafront`, `run-retroarch-duolite`,
`retroarch-duolite` and the stock Duo RetroArch append config.
Both AArch64 executables actually ship: `usr/bin/bananafront` (SHA-256
`7bac4eaff696e4d7d808730357a108001bbea0df80487c507dc29c925c5a3548`,
includes `--duo-display-probe`) and `usr/libexec/banana/retroarch.real`
(`173b09c54a457905e7f7608f2c514f2b3d4d028b52ba83683c6f76dbe8943e0c`,
contains RGUI and Ozone). No blind explanation based on missing binaries.

### Ozone only (RGUI and game orientation stay as shipped)

The [RetroArch v1.22.2](https://github.com/libretro/RetroArch/tree/v1.22.2)
base uses a GL2 draw stream for Ozone, not the RGUI software-menu texture.
Duo alpha.2's package patch 0007 rotates that texture in `gl2_draw_texture`;
it does not rotate Ozone's draw MVPs, glyphs or scissors. Changing global
`video_rotation`, EDID, KMS rotation, or only the default MVP would rotate
the wrong layer or leave icons/glyphs/clipping wrong.

Trial patch 0009 admits only an active Ozone menu, actual/configured KMS
and GL2, and the native upper DSI-1 profile with 1080×1920 and mounting
rotation 270°. It uses a logical 1920×1080 menu and applies the same +90°
GPU clip transform as stock RGUI/game to Ozone's draw rectangles, explicit
and default MVPs, scissors, and glyphs. It restores the previous viewport,
scissor and frame dimensions before returning. The Ozone frame is scoped;
no other menu, GPU game, global video setting, lower screen or handheld
gets a forced rotation. It remains off unless
`BANANA_DUO_OZONE_PORTRAIT_TRIAL=1` is explicitly set in the native wrapper
environment after deliberate candidate integration.

Local checks: after replaying exact package patch 0007 onto v1.22.2
archive SHA-256
`245ef18c8fa8fbd9fbb5eb25cf43e17c6aace2f95c1ed99873cbd794012bb232`,
both modified actual GL2 and Ozone translation units compiled with the
Duo AArch64 Cortex-A73 SDK and GLES3/KMS configuration. On x86_64
Mesa llvmpipe, `test-ozone-render.c` includes exact patched GL2 and
drives actual draw, scissor and glyph functions using GLES3, with a
scratch shader and test-only supplies for unrelated driver branches.
Asymmetric pixel checks, explicit/default MVP, default-off and restoration
passed; this is **not a full menu runtime, input, device, or game test**.
Build from the prepared patched RA directory using
`-DHAVE_OPENGLES -DHAVE_OPENGLES3 -DHAVE_OPENGL -DHAVE_MENU -DHAVE_GLSL -DHAVE_CONFIG_H -DRARCH_INTERNAL`;
include its root and libretro-common/include, Khronos GLES3/EGL and
normal dependency headers. Link the same source's `glsym_es3.c` and
`rglgen.c` with host EGL, GLESv2, math and function-section GC. The test
does not need actual DRM; do not run on a physical target for this proof.

Minimum on-device acceptance: same core and regular touch/gameplay on
Duo's DSI-1, before/menu/after screenshots with RGUI and Ozone separately;
verify Ozone scroll text/sidebar/icons/clipping and button navigation,
regular native game, lower BananaUI, return/relaunch; test no core rotation
changes. Opt-out must reproduce unchanged stock RGUI and game.

### BananaFront legacy monitor setting is not the Duo physical panel

The donor launcher used its old RG DS config monitor index to reject
BananaFront before it called the probe. Exact alpha.2 reproduced this
with `video_monitor_index=1`; using value 2 reached the stub in the same
fixture. On Duo, however, `Display::lease(0)` already selects the top
DSI-1 and the native RA KMS profile itself uses monitor index 1. The
legacy screen number is therefore not proof of the real output. We do
not infer that this is the only reason any particular device fell back.

The paired shell patch ignores that legacy number **only** for the
existing explicit `bananafront_duo_test` selection on the bundled
2D allowlist. It keeps per-game/per-system selection, identifies the
fallback reason before startup, and requires an inherited fd and private
command FIFO. The package patch 0019 (after 0018 in
[BananaFront's pinned source](https://github.com/JorreFog/BananaFront/tree/1e087ab262b0eacf093eb20a7061b620ce7d7e43))
validates the single top lease's connector/CRTC/primary and optional
overlay before the existing TEST_ONLY preflight. Wrong or missing lease
never falls into BananaFront's generic primary node path, which could
otherwise affect the other panel. Hardcore, Auto/legacy choice/N64
keep stock RetroArch; errors after actual BananaFront entry are never
replayed. The fallback itself remains the stock RA path, not a claim
that the native probe will pass on the device.

Local checks: exact prepared shell baseline 3 route cases, repaired
shell 20 cases with a real private FIFO/fd and stub emulators. Verify with
`python3 test-bananafront-lease.py PREPARED_SYSTEM_USR_LIBEXEC_BANANA before`
and after applying the shell patch with the `after` argument.
Actual KMS C compiled for Cortex-A73. Tests extract the exact
`duo_lease_matches` function from patched `kms.c` into
`exact-bf-lease.inc`; `test-bf-lease-objects.c` passed 14 fixtures on
host UBSan and again in AArch64 QEMU with no openat/ioctl/mkdir syscalls.
No driver ioctl is verified by the fixture. The physical pass requires
the real owner lease and native TEST_ONLY on Duo before a legally supplied
2D game; verify that only one emulator starts and the BananaUI panel,
commands, input, sound and Home return survive.
