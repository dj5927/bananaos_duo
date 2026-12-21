# EasyCast 0.3.3: software proof for the Duo lower VMU

This is sufficient to verify native **pixel projection**, not to launch
EasyCast on a Duo and not to replace Flycast. No game, disc, BIOS, saves,
external input, physical display, or driver changes were used. Nothing
installs or runs in the shipped firmware.

## Exact source and the useful boundary

Our [RG DS 0.8.0.9 manifest and notes](https://github.com/dj5927/BananaLinux/blob/e891267df8887322194b00a1133708ed01941511/release-source/easycast-0.3.3/README.md)
say the 0.3.3 standalone trial used the official binary byte for byte,
separately from the integrated 0.3.2 Dreamcast route. The
[RG DS trial launcher](https://github.com/dj5927/BananaLinux/blob/e891267df8887322194b00a1133708ed01941511/system/rootfs/usr/libexec/banana/run-easycast-033)
explicitly clears lease/panel variables. The
[official 0.3.3 release](https://github.com/artmanul7/easycast/releases/tag/v0.3.3)
pairs with upstream source commit `b6ae933549ea1b6d91a37a828fe60f971552a838`.
This fixture uses its GPL source archive with SHA-256
`290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee`.

| Stage in that pinned archive | Actual data and scope |
| --- | --- |
| `core/hw/maple/maple_devs.cpp` LCD block write, then `maple_cfg.cpp` | 192 bytes, decoded to 48×32 byte pixels. `MapleConfigMap::SetImage` passes the logical VMU bus/port. |
| `core/rend/osd.cpp` and `core/ui/duo_impl.h` | `push_vmu_screen` maps bus and port into 8 slots, publishing to `duo::publish` in standalone, not Libretro builds. `drawLcd` handles bottom-first live rows. `duo::readPanel` copies a 640×480 32-bit canvas into caller memory, a monotonically updated serial and Dashboard, VMU Only or Keyboard frame kind; it returns false for the same serial. |
| `core/rend/vulkan/drm_presenter.h` and `duo_drm.h` | The main Vulkan present calls `secondary.present()`, but **the lower panel itself is CPU XRGB8888, not a Vulkan import**. Secondary owns separate DRM dumb framebuffers, waits for its callback before reusing them, and its RG DS painter fits the 640×480 and 1024×768 modes. Its route discovery is for the other DSI connector; the 1024×768 painter hardcodes geometry and is not safe to call against a 1280×960 output. |
| `core/ui/duo_linux.h` and `duo_impl.h` | RG DS-specific touch bus, evdev discovery/grab and lower backlight are distinct from the pixel pipeline. The source normalizes event frames and handles cancellation before sending logical touch coordinates. `DuoDrm::restore` detaches, reapplies saved CRTC/backlight, and cleans up on RG DS under its own DRM ownership; those write operations are **not** borrowed by this port. |

The new in-memory lower adapter reuses the Duo's existing native
`overlay/ui/src/scanout.h` sampling code. A lower DP-1 buffer must be exactly
1280×960, 32-bit XRGB, unrotated, with valid caller-owned stride/capacity.
The canonical canvas fits at exact 2×, without blur/cropping. Synthetic
lower renderer comparisons do not imply working display presentation.
Input mapping accepts only already normalized, lower-panel physical
coordinates from a future trusted owner (not raw evdev calibration).
No calls to establish an FD, DRM master, mmap, mode, file, GPU, or touch route
are in the adapter; it does not choose a front or back buffer.

## Reproduce without a device

```sh
sh tools/easycast-duolite/test-vmu-lower.sh --synthetic-only /existing/path/easycast-0.3.3-gpl-sources.tar.gz
```

Python 3.11+ and C++17. The extractor verifies the pinned source archive,
reads only named source members and constructs a disposable test header from
exact upstream function bodies. It never downloads, unpacks into the repo,
executes an emulator core, writes a disk image, or accesses user media. The
test supplies its own asymmetric patterns, clock and host data; it runs the
upstream LCD decode, publisher, LCD drawer, frame copy, RG DS CPU painter,
and exact touch/VMU arrow handlers. The GUI shell/config is not linked.
`CXX` and `VMU_TEST_RUNNER` can override the host defaults.

Verified on x86-64, Cortex-A73-targeted ARM64 under QEMU, and x86-64 UBSan:
two independently selected VMUs, row orientation, four exact 2× destination
pixels per logical pixel in both important layouts, RG DS Plus solo paint
reference, changed serial vs repeat, padded stride/canaries, invalid and
overlapping buffers rejected without writes, real touch release and dropped
gesture cancellation, stock VMU-only input gate, and discarding prior
LCD state on the upstream reset. The reset test means VMU content resets,
**not physical exit/recovery to the BananaOS launcher**. Actual panel
touch calibration, on-device performance, live game, menus and save writes
were not tested.

## What remains for a launchable port

The current Duo bridge at
[36d65db](https://github.com/dj5927/bananaos_duo/commit/36d65dbe42ccfd1732cfa54df4729d13e358b0e8)
qualifies a trusted, already-owned idle snapshot; it is not a display handoff.
Alpha.65's usual game lease covers the top panel only. A final hybrid route
needs both the upper game renderer/Adreno import and a **separately
owner-authorized writable lower XRGB buffer**, lower touch events from the
right existing owner, proper frame reuse and real physical release/restore
tests. There is no architectural requirement to Vulkan-import the lower VMU
just because the broad current diagnostic checks two offscreen ABGR buffers.
Conversely this CPU raster proof does not demonstrate a usable native
lower buffer mapping or plane; it merely isolates that next milestone.
Do not reuse RG DS's DSI/Goodix discovery, master operations, or backlight
writes on Duo. Keep current Flycast and OTA intact until proven on hardware.
