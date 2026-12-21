# Duo Lite home display copy experiment

Development source only; **default off**. No change to the kernel, panel modes,
driver, setup scripts, firmware image, OTA, game/lease path, boot animation, or
frame cap. The only opt-in for a later explicitly built trial is
`BANANA_DUOLITE_HOME_DAMAGE=1` for its existing UI process. Unset the variable
(or use any value other than `1`) and restart that UI to roll back. The shipped
alpha.65 does not contain this change.

## What actually differs

- The [published Duo Lite alpha.65 source](https://github.com/dj5927/bananaos_duo/tree/4e1a00505dc23f505001aeccf03e8934ed9e9840)
  pins [JorreFog's BananaLinux 54123092](https://github.com/JorreFog/BananaLinux/tree/54123092f4cb8195d01b82ad12c880d35de059d0),
  with Duo's `patches/0001-duo-lite.patch` and overlay. The normal home loop
  draws one software canvas while the previous flips are in flight, then
  checks the shared `flipPending()` before submitting again. It does **not**
  synchronously render and wait once for each panel on every home frame.
  The shared counter still couples the two panels if the previous frame flipped both.
  Duo's startup `BANANA_SERIAL_MODESET=1` is separate from per-frame presentation.
- Our [RG DS v0.8.0.38 trial](https://github.com/dj5927/BananaLinux/releases/tag/v0.8.0.38)
  is [760dc2ac](https://github.com/dj5927/BananaLinux/tree/760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32).
  Its home checks [the same shared barrier](https://github.com/dj5927/BananaLinux/blob/760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32/ui/src/main.cpp#L5582-L5604);
  it is not a source for an independent refresh scheduler. In the matched
  RG DS source, unrotated/no-scale scanout can copy only changed spans;
  Duo's 270-degree upper panel rewrites all 2,073,600 pixels even on a small
  change. Lower screen native copying is left alone.
- The experiment restricts writes to the changed region of the upper
  buffer, including damage the back buffer missed while previously hidden.
  It reuses the existing exact rotation, nearest-neighbor coordinates and
  letterbox rules. Each buffer is fully initialized before partial writes;
  blank or flip fallback invalidates that record. Home/library with settings
  closed and no leased panel only. Existing presentation and DRM event
  semantics are unchanged; if one panel stalls, both can still wait.

For the measured synthetic 430×200 logical rectangle at Duo geometry, the
rotated physical write count is 108,900 instead of 2,073,600 (0.44 MB vs
8.29 MB per 32-bit frame, about 95% fewer writes for that rectangle).
Full-screen updates cannot be expected to see this saving. This is a copy
count, **not** an on-device FPS or latency claim.

## Scope and next evidence

`sh tools/duolite-home-damage/test-home-damage.sh --synthetic-only /path/to/pinned/BananaLinux`
builds the actual patched `Display::present` against mock KMS functions (no
devices), and compares output with the exact unchanged alpha.65 transform.
Run from a Git checkout with the alpha.65 parent reachable. Toolchain overrides:
`CXX`, `NATIVE_CFLAGS`, `NATIVE_LIBS` and `UI_TEST_RUNNER`.

Validated on x86-64 and Cortex-A73-targeted ARM64 under QEMU: 2,560 seeded edge
and randomized rotations/scales, three physical top cases, stock scanout
regression, and mock withholding of either panel's completion (no draws to
pending buffers), release order, buffer history, opt-out, flip failure, and
blank. The exact prepared main translation unit passes syntax checks on both.
No frame-pacing or scroll data from a real Duo Lite was collected.

A later authorized machine trial can A/B the same list and theme over multiple
runs with the preexisting `BANANA_FRAME_STATS` logging. Compare draw time,
copy time and frame intervals separately. If logs still point to the barrier,
decoupling is a separate change: per-CRTC completion identity, event retirement
across restore/blank, and handover to/from the existing lease must be verified
before permitting early writes to another panel. Do not treat this copy
optimization as that change.
