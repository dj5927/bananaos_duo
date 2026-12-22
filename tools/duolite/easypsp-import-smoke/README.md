# EasyPSP Duo Lite: private ROM-free binding qualification

**No firmware changes, game launcher, retail game or standalone runtime.**
This is the missing intermediate physical check between lease metadata
and a visible game frame. The C fixture uses one temporary KMS dumb buffer
and the same LINEAR import geometry/usage as the isolated EasyPSP candidate:
ABGR8888/R8G8B8A8_UNORM, 1080×1920, one plane, color attachment plus transfer.
It closes/destroys the imported image, memory and BO on completion.
It never calls DRM master, creates a lease, adds a framebuffer, changes
a plane/mode, flips, submits a Vulkan queue, switches modules, starts
an app/ROM, or reads/writes save paths. Its direct output is text only.

## Physical route on exact public alpha.2

Use only an explicitly authorized physical/session with a recovery card.
Baseline: [Duo Lite v0.8.0-alpha.2](https://github.com/dj5927/bananaos_duo/releases/tag/v0.8.0-alpha.2)
at `35b612d94d88a90bc1039cb5980eef37e9087487`. No ordinary play profiles
are used. Build just the probe using the exact SDK (no firmware/CI build):

```sh
# The SDK environment must supply installed AArch64 libdrm/Vulkan headers and libs.
"$CC" -march=armv8-a -mtune=cortex-a73 -O2 -Wall -Wextra -Werror \
    $(pkg-config --cflags libdrm vulkan) probe.c -o probe \
    $(pkg-config --libs libdrm vulkan)
readelf -h -d -V probe       # AArch64, libdrm.so.2, libvulkan.so.1, GLIBC ceiling
sha256sum probe
```

With the verified **test probe only**, copy `EasyPSP-Import-Smoke.sh`
and `.easypsp-import/probe` under a disposable local **Ports** test
directory (standard first-card `/data/roms/ports`). Set the probe executable.
Do not install any other PSP binary, replace any system file or point the probe
at `/dev/dri/card0`. Use the standard Ports two-screen mode (lower UI
retained), select **EasyPSP-Import-Smoke** once, and collect only the
fixture lines from the normal Ports log. The stock Ports launcher
lets BananaUI remain display owner, passes the top lease through its normal
port supervisor, selects Freedreno on Duo Lite without a module swap, and
releases its descriptor on exit. No dedicated grant endpoint or SSH handoff
is used. The runner refuses no lease, wrong board/release/GPU mode, missing
Turnip manifest, and any argument, including `--game-test`.

The successful device evidence must show **both** markers, with Home and
the lower touch panel still working before and after:

```
EASYPSP_DUO_KMS_METADATA_OK connector=DSI-1 mode=1080x1920 required_rotation=270 crtc=...
EASYPSP_DUO_TURNIP_IMPORT_OK format=ABGR8888 modifier=LINEAR buffers=1 draw=not_tested addfb=not_tested scanout=not_tested
```

A timeout, ownership denial, nonmatching associated render node, absent
ABGR LINEAR, or Turnip import rejection carries its actual failure reason.
The fixture has a 12-second process deadline; an uninterruptible kernel
failure is not a pass. Do not retry with DRM master or a fake capability
marker. Remove the test files after copying the result. The stock Ports
entry can generate its ordinary logs (not saves). This probe is pinned to
alpha.2; a future, separately authorized alpha.3 test must repin/rebuild and
retest against that exact firmware.

## Evidence and next gate

- Cross-compiled from source with GCC 14.3 and linked against the exact alpha.2 OTA
  libdrm/Vulkan userspace. Full public OTA SHA-256
  `fa8965665b6d8e409967b59dba42e1fc514d0c5deeb6701839aa7f6bab2faf36`
  verified before extraction. QEMU resolves libdrm 2.4.131, libvulkan.so.1 and libc
  from that extracted payload. The AArch64 binary SHA-256 is
  `0da9237da443667856b2fbe7cdbba4c64a2e111abf010e4b5f185ffdd910d8cb`
  (GLIBC ceiling 2.38; no bundled libraries). This is not native DRM/Vulkan proof.
  The image has PSP and Dreamcast libretro cores, not these native runtimes.
- Off-device: 11/11 format-blob cases on host UBSan and AArch64 QEMU;
  5/5 invalid FD probes exit 78 before any ioctl; 9/9 Ports wrapper cases
  use a mock executable to prove inherited-FD pass and clean trial environment,
  board/release/path rejections, no game mode. No positive physical result.
- After an actual import pass: qualify one asymmetric ROM-free Vulkan
  pattern (channel order, 270° and exactly once), AddFB/upper plane scanout,
  timeline or render-fence completion, normal + canceled return to Home.
  Only then start one licensed homebrew PSP test in an isolated profile.
  A cloud headless PRX/triangle pass proves guest CPU/video logic, not this
  launcher or device. Keep the standard PSP route until all gates pass.

## EasyCast after EasyPSP

For the first 0.3.3 Duo port, follow the simpler ownership structure:
borrow the same single DSI-1 upper lease; let BananaUI retain DP-1, lower
touch and Home. Publish readonly current 48×32 VMU LCD samples through a
new versioned IPC route, based on the existing BananaUI VMU consumer
(`BANANA_EASYCAST_VMU` in the old optional r3 route). Its existing reader
checks exactly 1,537 bytes (active bit + 48×32 row-major 0/1 pixels),
polls every 50 ms, and has a headless `easycast-vmu-check` entry.
For that consumer publish complete frames atomically; do **not** activate
the old RG DS module/runtime or reuse its `.ready` marker. If a later actual
EasyCast feature needs independent scanout of both panels, qualify a new
owner-granted unequal-geometry lease/restore on the hardware. The existing
legacy dual lease rejects rotated/unequal screens. CPU VMU layout and mock
format/synchronization are already verified independently, but neither
proves Linux Turnip interop, installed 0.3.3 game launch, button response,
sound or actual save loading. Keep stock libretro distinct while testing.

## Official corresponding-source inputs (not redistributed here)

- [EasyPSP v0.0.5 official release](https://github.com/artmanul7/easypsp/releases/tag/v0.0.5)
  provides its GPL corresponding source archive and checksum. Local archive
  SHA-256 `765326a78fd4632bb141cd008f06c0f8ec9336eea7c9198d1ecaa953ccd4ca06`.
- [PPSSPP 2.0.1 BananaOS .32 corresponding-source asset](https://github.com/dj5927/BananaLinux/releases/tag/v0.8.0.32)
  includes the specific `easypsp-0.0.5-ppsspp-2.0.1-banana-jeanne-names-source.tar.gz`
  changes used in our isolated candidate (SHA-256
  `1b117644369e3db61c1c6b32b354bb611440e34abf975d91328516b88f91dfcb`).
  Preserve `LICENSE.TXT` (GPLv2 text and inherited PSPSDK notices) and the
  notices for each built dependency/asset. Do not use the RG DS executable.
- [EasyCast v0.3.3 official release](https://github.com/artmanul7/easycast/releases/tag/v0.3.3)
  and [corresponding GPL archive + checksum](https://github.com/artmanul7/easycast/releases/expanded_assets/v0.3.3);
  `easycast-0.3.3-gpl-sources.tar.gz` SHA-256
  `290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee`.
  `source/LICENSE` contains GPLv2; retain per-file/vendor notices and audit
  resource/firmware and non-code rights separately. No bundled Mali
  stack, proprietary BIOS/flash or downloaded consumer runtime is needed
  for this diagnostic or authorized by these checks.
