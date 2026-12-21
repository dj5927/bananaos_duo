# Peel 3DS v0.2.11 baseline for Duo Lite (development only)

[Official v0.2.11](https://github.com/ievy3/Peel-3DS/releases/tag/v0.2.11)
is a pre-release tagged at [27c7cf0d5734…](https://github.com/ievy3/Peel-3DS/commit/27c7cf0d5734a22fe8e4ce36acd99d487eda6759).
The official corresponding source archive's own BUILD record identifies
its matching source revision as
`b1eb2096e4b079b552af1f333413b7937eca29e4`. The exact asset
`Peel-3DS-v0.2.11-source.tar.gz` has SHA-256
`3d5366e3077b9756090c784be836bba435cd497f781e0d3138c16a33516bd3fd`.
The release's bundled ARM64 runtime targets RG DS Plus Mali-G52/Panfrost;
it is not a native Adreno Duo package. See the official
[build guide](https://github.com/ievy3/Peel-3DS/blob/v0.2.11/docs/build.md)
and [component notices](https://github.com/ievy3/Peel-3DS/blob/v0.2.11/THIRD_PARTY.md).

This branch builds no core, third-party driver, protected content tool, or
updater. It ships no binaries, games, keys, program/ROM preparation code,
or official archive copy. It adds a source patch and an opt-in test only.
The official selected input module is GPL-3.0-or-later, the patch/harness
use that license, and the existing Duo display fixtures retain MIT.
The script stages the official license and third-party notice with the
selected official files. There is no claimed official signing or release.
The installed alpha.65 Citra route and its .10 diagnostic, stock
firmware packages, and OTA are intentionally unmodified.

## Actual lower input rebase

`prepare-input-qa.py` reads a tight file allowlist from the pinned official
archive: frontend input sources, official frontend patch, C-Stick mapping,
Libretro ABI and notices. It applies the official patch then the existing
DSI-1/DP-1 connector route at zero fuzz (two one-line offsets). The new
`duolite-lower-touch.patch` then applies at zero fuzz, with no offsets.
Its input-poll and Libretro pointer entry use the same calibrated physical
lower mapping; corrected upper panel rotation is not applied to lower
coordinates. Lower screen letterboxing, invalid geometry and blocked
menu presses reject touch. The rebased source does **not** claim Duo
support for the new swapped top-touch mode: it fails closed for Duo
when swapped, leaving other boards' existing behavior intact.

The fixture compiles the actual patched frontend callback functions and
official v.11 C-Stick mapping, then sends in-memory events through the
official Libretro ABI on both host and ARM64 using exact .65 runtime
libraries. Passed 27 assertions covering D-pad plus independent left
Circle Pad, L2/R2 with face buttons, release/re-press, lower coordinates,
letterbox, menu isolation and ordinary upstream non-Duo behavior.
This does not start the full menu or actual kernel input.

## Graphics and shader cache evidence

The exact old direct-display patch initially rejected seven of its 17
hunks against v0.2.11. The new `duolite-graphics-bridge.patch` explicitly
rebases those graphics integrations instead of changing the old package
pin. Duo uses its own native DP-1 output buffer and fixed DSI-1 upper route.
Normal upstream fixed-low/screen swap behavior is retained for non-Duo
boards; the Duo candidate logs and ignores a swap request without
rewriting the user setting. The Duo branch deliberately keeps the simple
menu path while real layout/brightness/restore are unverified, and
requires a verified scanout row order before native startup.

The complete patched frontend translation unit compiled for Cortex-A73
with original public frontend UI, audio, menu, keyboard and rendering
companions. The guarded AArch64 executable strictly linked against the
exact alpha.65 EGL/GLES/DRM runtime and its shipped ALSA/libpng/glibc
dependencies, with no Mali linkage and no library RPATH. A separate
non-LTO gate retains the real frontend references in the binary but
allows only `--duolite-front-link-proof`: under QEMU that flag passed,
and four ordinary/hardware/content-like invocation forms were denied
before any display/input/sound device, content file, network service or
profile storage was touched. This is not an installable gameplay binary.

Separately, the official .11 Libretro ABI loaded the synthetic plugin
under llvmpipe. The exact new frontend crop/composition/plane-property
functions were extracted into the no-device fixture: real GLES pixel
readback verified upright upper, lower pointer and marker separation and
clean teardown. A mock recorded (not applied) physical-size upper/lower
DRM properties. No claim is made about actual DRM modesetting, native
Adreno, Vulkan, or installed display behavior.

The read-only `plan-stock-cache.py` accepts only known alpha.65
Freedreno GLES or known Turnip Vulkan, verifies the actual selected
driver files and prints a versioned cache subdirectory. Drivers and
backends never share a namespace, while the same binaries consistently
select the same directory. An unrecognized/changed driver or Mali
must be refused. The software GLES test writes its own disposable
cache only and reported:

```text
cold disk shader cache: hits=3 misses=9
warm disk shader cache: hits=12 misses=0
```

No cache from Mali or llvmpipe is imported into Adreno; there is no
native cache purge. This verifies standard
[Mesa disk-cache warm reuse](https://docs.mesa3d.org/envvars.html),
not .11's game-shader lookahead or physical Turnip preload. The
official package's Panfrost-specific optimization stack is not
assumed to transfer to Adreno. Native prewarming on the correct
driver remains opt-in and untested, not enabled by this branch.

## Reproduce in a GPU-free cloud shell

```sh
./run-input-and-cache-qa.sh "$peel_v0211_source_archive" "$scratch" \
  "$unpacked_duolite_alpha65" "$absolute_aarch64_cc" "$absolute_qemu"
./run-full-frontend-qa.sh "$peel_v0211_source_archive" "$scratch" \
  "$unpacked_duolite_alpha65" "$absolute_aarch64_cc" "$absolute_aarch64_cxx" \
  "$absolute_qemu" "$libdrm_gbm_headers" "$signed_distro_headers"
```

Supply a verified AArch64 toolchain and signed distro ALSA, PNG, FreeType,
Zstd, DRM and GBM development declarations. The frontend staging script
selects only the public UI/panel sources; from a mixed optional API header
it copies only the metrics structure/version used by the panel sampler,
not any installer/title interfaces or implementation.
Supply development EGL/GLES3 headers via `GLES_EGL_CFLAGS` and host
software Mesa EGL/GLES libraries via `GLES_EGL_LIBS`. The script fails
if it sees hardware GPU nodes, does not install files, and prints its
disposable output location. Real hardware, content, tabs, frame pacing,
and OTA activation are outside this evidence.
