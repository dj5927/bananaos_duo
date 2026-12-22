# Peel 3DS 0.3.0: actual frontend translation-unit dry entry

[Official v0.3.0 Beta source](https://github.com/ievy3/Peel-3DS/releases/expanded_assets/v0.3.0)
at [bd43ac7](https://github.com/ievy3/Peel-3DS/commit/bd43ac7abb739ad0d6fd209972f8c581490348d3).
It is an exact corresponding-source build input, not a stock donor binary.
After the [verified lower-input patch](https://github.com/dj5927/bananaos_duo/commit/fb08c4545730f49289c788098bdce9d99ef85c0e),
this patch inserts a **compile-time separate** entry before startup/logging in
the actual canonical `standalone/front/peel.c`. The default production
frontend is unchanged. A diagnostic build accepts **one** argument:
`--duolite-no-rom-smoke`. Any other invocation exits 78 before a device,
core, log, save path or ROM can be read or opened, irrespective of env flags.
No BIOS, firmware, original artwork, prebuilt executable or ROM is stored here.
GPL/frontend and individual upstream notices remain applicable.

This **whole frontend translation unit** compiles with the existing target
headers and AArch64 GCC. A static diagnostic link uses
`-ffunction-sections -fdata-sections -Wl,--gc-sections` to remove all
unreachable production operations (including device/render sections).
It does not build a working game frontend or core, load renderer libraries,
or exercise anything those link-pruned functions would do. It is stronger
than an extracted callback fixture but not a playable emulator.

The no-ROM entry uses the official source's `screen_rect`, patched
`touch_frame`, and ordinary `input_state` with a generated 400×480
composite. It checks canonical 400×240 upper and 320×240 lower rectangles
and their 8 asymmetric XRGB corners, pad port routing and lower press/
release. No physical screen or compositor is involved.

## Reproduce

With a trusted Duo Bootlin AArch64 SDK, QEMU user-mode, and target libdrm,
ALSA, png and FreeType headers, use a fresh output path:

```sh
CROSS_CC=/trusted/sdk/bin/aarch64-buildroot-linux-gnu-gcc \
QEMU_ARM64=/usr/bin/qemu-aarch64 DRM_HEADERS=/sdk/drm/include SYS_HEADERS=/sdk/usr/include \
sh reproduce-dry.sh /official/Peel-3DS-v0.3.0-source.tar.gz \
  ../peel-v030-input/0001-peel-v030-duolite-lower-touch.patch /new/isolated-output
```

Exact SHA verification, selected C headers only, both patches zero-fuzz,
complete translation unit compilation and AArch64 diagnostic link all
passed. QEMU tested both generated output and forced ROM/default denial.
Both paths made no openat/ioctl/mkdir; a supplied log and save path never
appeared. Scratch-only test ELF SHA-256
`23e7a977a107e59dc00c3bee0cf37848d641a4fc51b727c77ccb03133dc2cb35`.
No artifact, firmware CI, or OTA has been started.

## Remaining production seams

In ordinary main, `drm_open()` opens card0 and sets master,
`egl_open()` creates an EGL display using DRM GBM, and
`bufs_make()` / `present()` / `commit_fb()` manage DRM framebuffers.
`input_open()` / `input_poll()` access input devices directly and
cleanup calls `drmDropMaster`. That path is not safe to reuse while
BananaUI controls hardware. Select an explicit owner-controlled mode
before `drm_open()`. Its presenter must use an independently validated
offscreen EGL/readback path and copy framed outputs to the existing owner
session. Route pad/pen via the owner and make input release/child cleanup
different from the legacy DRM path. No fallback to hardware master,
Mali/Panfrost, Vulkan experiment or the stock libretro emulator.
The diagnostic does not prove the future local EGL render, Adreno, real
two-screen display, HOME return, sound, or legal homebrew gameplay.
