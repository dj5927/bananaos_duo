# Duo Lite: RG DS 0.8.0.38 foundation review

This is an incremental **source review branch**, not a new Duo Lite build,
installation image, or OTA. The donor is our
[dj5927/BananaLinux v0.8.0.38](https://github.com/dj5927/BananaLinux/commit/760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32),
not the upstream Bananalinux 0.8.1 release. The recipient is the unchanged
[Duo Lite v0.1.0-alpha.65](https://github.com/dj5927/bananaos_duo/commit/4e1a00505dc23f505001aeccf03e8934ed9e9840)
with its existing BananaLinux 0.5.3.6 pin, Qualcomm board/display, FAT16
boot partition, and A/B layout. No new version is declared.

| Imported behavior | Scope and default |
| --- | --- |
| [Home platform defaults](RGDS08-PORTABLE-SLICE.md) | On eligible platforms, X jumps to the existing emulator defaults row and B returns directly. **Off** unless both the compile flag and the runtime opt-in are set. Touch Edit and the ordinary settings path remain. |
| [3DS shelf visibility](RGDS08-3DS-SHELF.md) | With games requires a matching file rather than helpers or empty folders. Always/Hidden and existing Tools/Ports rules remain. This is a library-only fix; it does not add a 3DS engine or enable a trial. |
| [Stock PSX RetroArch hotkeys](../tools/duolite-rgds08-ra-hotkeys/README.md) | F+L2 FPS is added temporarily for a qualified stock configuration. **Off** unless the local card opts in. Existing load/save/fast-forward, non-PSX launchers and personal settings are unchanged. |

## Reproduce

The source slice parents, merged without conflict, are:
- [Home X + 3DS visibility](https://github.com/dj5927/bananaos_duo/commit/d886162f97348d89c401151c60e5b6fc3f0daf43)
- [PSX-only launcher trial](https://github.com/dj5927/bananaos_duo/commit/eecbe4fe825d8611293534065a54d09dcdb22265)

Their shared merge base is alpha.65. The combined source tree before this
review document is `206ec95273bd9e3c876883c88039326578521e51`; the source
patch preparation order is the stock alpha.65 patches followed by
`0013-rgds08-platform-defaults-trial.patch` and
`0014-rgds08-3ds-shelf-visibility.patch`.

For the frontend, prepare the source on a disposable machine and follow the
linked build steps. Run both headless scripts listed there against the
compiled UI. Repeat with an ARM64 compiler (`-march=armv8-a -mtune=cortex-a73`)
and a QEMU wrapper. For the launcher, follow the linked policy and runtime
checks with the exact published .65 rootfs, SDL and RetroArch. Neither
procedure needs games, a handheld, or the ability to mount or modify media.

## Verification boundaries

The combined frontend was freshly linked and both UI suites passed on native
x86 and AArch64 QEMU. The combined launcher policy passed all 26 stock-profile
configuration fixtures; all five ARM64 RetroArch parser/runtime cases passed
with a synthetic gamepad. The boot/board/partition inputs, upstream pins,
updater/version files and release tag remain unchanged.

No physical boot, panel timing, GPU output, handheld controller or actual
gameplay test was performed. No binary or OTA is supplied.
