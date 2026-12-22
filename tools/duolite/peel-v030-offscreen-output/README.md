# Peel 0.3.0 Duo Lite software offscreen readback review

**Disabled by default. No ROM, core, real BananaUI, physical panels, device,
firmware, CI or OTA.** This is an independent, dedicated diagnostic that
actually creates an EGL/GLES FBO and hands its completed pixels to a
headless owner process. It is not the legacy DRM frontend nor a game mode.

## Source and boundary

- Use the [official Peel 3DS v0.3.0 Beta corresponding source](https://github.com/ievy3/Peel-3DS/releases/tag/v0.3.0)
  at tag commit `bd43ac7abb739ad0d6fd209972f8c581490348d3`.
  The exact source archive and canonical `standalone/front/peel.c` hashes
  are enforced in the script, together with the two earlier Duo patches.
- `0003` adds an exclusive QA mode at official `main`, before profile/log
  opening and well before `drm_open(); if (!vk_direct) egl_open(); input_open();`.
  It rejects all invocations except exact `--duolite-no-rom-offscreen-smoke`.
  Without the compile define, the main function's original behavior is
  unchanged. This never replaces the existing .11 diagnostic/production path.
- The exact official `screen_rect` chooses upper 400×240 and centered
  lower 320×240 from canonical 400×480. Alternate crops, scales, swaps and
  rotation are intentionally not admitted. Physical rotation remains the
  owner's job. Explicit Mesa surfaceless software EGL uses a GLES 3 context,
  1×1 pbuffer and a real offscreen 400×480 RGBA8 FBO with a complete
  DEPTH24_STENCIL8 attachment. No GBM or DRM scanout buffer is created.
- `readback.c` inverts bottom-first GL rows exactly once, strips alpha to
  XRGB8888, crops the validated official rectangles and publishes one
  completed pair. The child only writes the frame ring. The headless owner
  uses the already-reviewed atomic shared ring API from the sibling
  `peel-v030-owner-session-qa` review and copies both surfaces into its own memory.
  Bad geometry/length/sequence and back pressure do not overwrite a frame.
- Only C source and scripts are added. No Peel pack art, third-party assets,
  upstream board binaries or drivers are copied.

## Reproduce

Use trusted Bootlin AArch64 GCC, qemu-aarch64, headers for libdrm,
ALSA/libpng/FreeType and Khronos EGL 1.5/GLES3, and a host Mesa
llvmpipe software runtime (EGL/GLES sonames). The host probe intentionally
requires no /dev/dri device. Supply existing checked files, not an
untrusted downloaded runner. For example:

```sh
CROSS_CC=/sdk/bin/aarch64-buildroot-linux-gnu-gcc \
QEMU_ARM64=/usr/bin/qemu-aarch64 DRM_HEADERS=/sdk/drm/include \
SYS_HEADERS=/sdk/usr/include EGL_HEADERS=/usr/include \
sh reproduce.sh /official/Peel-3DS-v0.3.0-source.tar.gz \
  ../peel-v030-input/0001-peel-v030-duolite-lower-touch.patch \
  ../peel-v030-frontend-smoke/0002-peel-v030-duolite-frontend-dry-entry.patch \
  ../peel-v030-owner-session-qa /new/isolated-output
```

- Host: exact full frontend object, then link-section GC deliberately
  drops ordinary DRM/input/core startup. Real llvmpipe verified every pixel
  from asymmetric generated patterns across the actual owner boundary:
  96,000 upper + 76,800 lower pixels. Unsupported software renderer, ROM
  argument and default invocation fail closed, even with legacy
  Vulkan/lease/log/profile environment values. Native syscall tracing
  is unavailable on this host; this is not evidence that Mesa never
  makes unrelated library/filesystem syscalls.
- AArch64: the complete official frontend with the seam compiled to object.
  The standalone CPU fixture separately uses the exact same extracted
  `screen_rect` and readback component; all 172,800 XRGB pixels,
  invalid inputs, bounded queue saturation and reuse passed under QEMU.
  The CPU fixture, not EGL, was statically linked and traced in AArch64 QEMU
  with no openat/ioctl/mkdir calls. No target EGL/GL implementation was run.
- Two independent local builds produced identical ELF bytes. Scratch-only
  SHA-256: host executable `f01758d5fd7cea999746482edf122daf56197b6cd02c7303de1658683e6b628f`;
  AArch64 CPU fixture `e48adef161b043add4a59777851f4146b405bc41ce3b8ed9f470f5a3a3b0b221`.
  Neither ELF is bundled here.

## Before a native run

A new owner-admitted launcher mode must create a private session before
the generic release-master/no-lease route. Keep both physical panels and
lower raw touch with BananaUI. Negotiate actual target GLES/device/render
node (never silently use software or the Vulkan experiment), bind the
core's completed offscreen FBO and validate its GL origin, optional
geometry changes and depth/stencil callback contract. Then attach the
real owner output/input handlers, enforce lower-only pen and clean Home
return on both normal and forced teardown, and measure readback/owner
copy and physical frame pacing on Duo hardware. The test here does not
validate any of those or imply supported game performance.
