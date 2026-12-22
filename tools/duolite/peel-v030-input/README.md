# Retroid Pocket Duo Lite: Peel 3DS 0.3.0 Beta source review

Duo-only. No RG DS OTA, Alpha.3 changes, package registration, copied GPU
driver, payload download, user-data migration, homebrew/ROM/external-media
execution, or hardware acquisition. The existing proven older display test
remains unchanged; a fixture pass here is not a new game-capable app.

## Verified inputs

- [Official Beta v0.3.0 release](https://github.com/ievy3/Peel-3DS/releases/tag/v0.3.0),
  tag commit [bd43ac7](https://github.com/ievy3/Peel-3DS/commit/bd43ac7abb739ad0d6fd209972f8c581490348d3).
  [Corresponding source asset](https://github.com/ievy3/Peel-3DS/releases/expanded_assets/v0.3.0)
  exact 81,830,106 bytes SHA-256
  `303c66e3338fe23d584dd3a5107d1940c7a215b4247d03b459fa83937156268d`.
  It includes both real core and the standalone frontend. Native code is
  GPLv3-layered and [per-component notices apply](https://github.com/ievy3/Peel-3DS/blob/bd43ac7abb739ad0d6fd209972f8c581490348d3/THIRD_PARTY.md).
  Original artwork is expressly excluded from Peel's GPL grant. Omit it
  and the RG DS runtime/vendor payload unless independently authorized.
- 0.3.0 builds canonical `standalone/front/peel.c` directly (its archived
  internal README says older releases used `front/` and a build-time patch).
  The exact canonical SHA is
  `c99d1e9a3fa009c1337954d36767fe41b463705e4210c372efae86878b9207d0`.
  Blindly replaying old Duo display patches rejected 2 input + 1 route +
  11 frontend hunks in the test sequence; neither an asset-name swap nor
  carrying over the device binary is a supported port.
- The optional OpenGL source plan checks archived configure metadata; it
  uses Peel's own modified Azahar/GLES core behind the standalone API,
  not a stock Citra or externally downloaded libretro app. Qt, Vulkan
  and old A55/PGO are not selected. Upstream build-core.sh prepares both
  renderer trees even in check-only mode, and its release helper assumes
  the original build paths. Our plan is not a verified hosted core build.
  The named public core API header SHA is
  `5dcffdd482741d9a70260f08e8c5070abb35dbd63840d57c2ce6e743844511c7`.

## What this change proves

`0001-peel-v030-duolite-lower-touch.patch` introduces the Duo DP-1 transform
in the actual 0.3.0 callback. It uses unrotated 1280x960 lower coordinates
to map the 3DS touch rectangle, preserves gamepad and menu masking, rejects
unknown geometry and swapped topology rather than mapping DSI touch.
The new mode defaults to **unarmed**; no launcher or presenter arms it yet.

Run `python3 prepare-input-and-plan.py <official-tar> <fresh-dir>` to verify
the source, apply the patch, and extract only the named callback/input ABI
members. `test-v030-input.c` compiles against that generated callback header,
the selected `standalone/play-card/button-map.h`, core `libretro.h`,
and patched `standalone/front/duo_touch.h`, with `-std=c11 -lm`. Host
UBSan and AArch64 QEMU each passed **27** cases. The independent
`test-panel-admission.c` passed **11** cases on each build: demand DSI-1
1080x1920 / 270°, DP-1 1280x960 / 0°, distinct connector/CRTC/primary-plane
objects and only lower touch. It is a pure metadata contract, not possession
of that hardware or a runtime that consumes a lease.

## Required next native gates

1. In a separate sized builder, reproduce the pinned official
   GPL core/common + OpenGL series, supply the real Duo ARM64 SDK and
   produce new ABI-checked front/core binaries. Keep the validated older
   display-only path installed until a new test image passes.
2. Obtain an explicit two-output lease or a UI-owned two-output bounded
   handoff with exact MSM/DSI-1/DP-1, callbacks, modes and ownership verified.
   Stock legacy dual lease refuses unequal/rotated geometry. The metadata test
   cannot bypass this. Never launch the original card0/DRM master path
   while BananaUI holds either connector. No Mali/Panfrost/Vulkan fallback.
3. Do a ROM-free two-output dry boot with one asymmetric known pattern:
   top rotation once, lower row order/bounds and touch only on DP-1, physical
   pad and sound, reliable display and input release on exit/forced timeout.
4. Only then test a legitimately redistributable homebrew game with isolated
   clean profiles, no old saves. Measure both panels/input/frame pacing and
   Home recovery. No current whole core link, full frontend start, Adreno
   scanout, input hardware, game, or OTA result is claimed.
