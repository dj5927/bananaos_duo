# Qt 6 Wayland smoke proposal: private, headless, not an OS session

## Verified upstream comparison

| Source | Qt | SM6115 and compiler workflow |
| --- | --- | --- |
| [Official ROCKNIX 20261202](https://github.com/ROCKNIX/distribution/commit/1f458414f03e0ae6ce946c742f1580d1421c93b8) | [6.10.3](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/packages/graphics/qt6/package.mk) | [Freedreno, Wayland, swaywm-env](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/projects/ROCKNIX/devices/SM6115/options); [Qt/modules AArch64 job](https://github.com/ROCKNIX/distribution/blob/1f458414f03e0ae6ce946c742f1580d1421c93b8/.github/workflows/build-aarch64-qt6.yml). |
| [Aleksei/ROCKNIX dev](https://github.com/aleksei74/ROCKNIX/commit/4fe7ba50802e489272236fbaa53c6061b94c2b4e) | [6.11.3](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/packages/graphics/qt6/package.mk) | [Freedreno, Wayland, kwin-env](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/devices/SM6115/options); [Qt/KWin/modules AArch64 job](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/.github/workflows/build-aarch64-qt6.yml). |
| [BananaOS Duo optional offscreen QA](https://github.com/dj5927/bananaos_duo/commit/7941f8e55bbf9a9b09139c6c0e058873cf929af3) | Buildroot pinned 6.9.1 | Does not activate QtWayland, EGLFS, XCB or a compositor in stock firmware. Keep this first check independent. |

The useful reuse is the matched host/target Qt build, SM6115/Freedreno platform
selection, and explicit geometry/touch roles. Do not reuse the full image,
package payload, global compositor service, releases, or native executables.
Aleksei's [KWin session](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/packages/kde/rocknix-kwin-session/scripts/kwin-session)
starts KWin with DRM and XWayland and changes touch mapping through runtime udev
rules. Its [081 quirk](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/packages/hardware/quirks/devices/Retroid%20Pocket%20Duo%20Lite/081-dual_screen_mode)
writes a global profile flag when DP-1 discovery is insufficient; it does not
supply a lower lease or detect display ownership.

The official-style standalone [PPSSPP](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/packages/emulators/standalone/ppsspp-sa/scripts/start_ppsspp.sh)
and [Flycast](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/packages/emulators/standalone/flycast-sa/scripts/start_flycast.sh)
launch their own native executables, not Qt merely because the host session
is Qt-based. [DuckStation](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/packages/emulators/standalone/duckstation-sa/scripts/start_duckstation.sh)
runs an existing distro binary and removes/relinks config, memcard and
state paths. Never transplant that script or substitute its binary. The
[audited newer upstream](https://github.com/stenzek/duckstation/blob/7b84426ce0bf2cfa6e1ec5c31a001082cac8d640/CMakeModules/DuckStationDependencies.cmake#L543-L576)
specifies Qt 6.12.1 plus private GUI interfaces. None of these Qt versions
meets that pin. Preserve per-component source/license obligations; a Qt
package's license label does not license an emulator or a third-party binary.

## Harmless first tests and physical gate

1. Merge this fragment into a **separate copy** of the stock Duo defconfig.
   Invoke Buildroot 2026.02.3 using `BR2_EXTERNAL=<prepared source>/buildroot`
   and separate `O=` (the external Adreno GLES provider is required; vanilla
   Buildroot drops Qt6Wayland). Real Kconfig resolves stock Adreno,
   Qt6Wayland client, GLES2 and Weston 14.0.2 headless/kiosk; Weston DRM,
   XWayland and Qt EGLFS remain off. No global QPA override.
2. When capacity is available, build matched host/target Qt6.9.1 with the
   generated toolchain and compile the widget sample; run Weston 14.0.2
   headless/pixman and the widget explicitly using
   `DUO_WAYLAND_QA=1 sh run-private-headless.sh /absolute/weston /absolute/duo-qt6-wayland-smoke`.
   Use disposable home/runtime and no DRM node or live lease. The runner
   rejects inherited lease/Wayland socket, forces a private socket and
   timeout, and does not launch app settings, ROMs, or vendor software.
   Expect the Wayland QPA and an exposed xdg surface, 48 QWidget pixels;
   the local QWidget readback is not proof of compositor scanout.
3. Then prove compositor-level SHM frame readback, with BananaUI remaining
   the sole physical owner. Feed one bounded asymmetric memory frame through
   the existing BananaUI presentation path for the upper DSI-1 (native
   1080×1920, orient once by 270°). No physical touch capture or compositor
   device open at this stage; lower DP-1 UI and input stay with BananaUI.
4. If direct upper presentation is needed later, keep it a separate,
   explicit per-app branch: verified SM6115/Adreno board and same device,
   existing single-panel lease descriptor and exact DSI-1 connector/CRTC/
   plane, ABGR/modifier import validation and demo buffer only. Normal
   KWin/Weston DRM options take a DRM device/session and are **not evidence
   of consuming the borrowed lease**. Do not reopen a device path to
   replace the inherited FD. Validate rotation, real fence/flip, bottom
   touch unchanged and Home recovery on normal, cancel and forced exit.
   If no verified lease-consuming backend exists, use owner-rendered frames
   rather than start a global compositor or borrowing lower DP-1.

Evidence is Kconfig plus 4 runner guard/invocation/cleanup tests; the cloud
kernel denied creation of a private AF_UNIX socket, so no positive mock
bind, actual Qt/Weston, compositor buffer, Adreno, or device result
is claimed. No CI, OTA, firmware configuration or global setting changed.

## Source and reproduction

This directory contains only originally authored test code/configuration and
references to upstream packages; no ROCKNIX or Weston/Qt binaries or their
package payloads are copied. Keep [Qt module notices](https://github.com/qt/qtbase/tree/v6.9.1/LICENSES)
and the [Weston package license information](https://github.com/buildroot/buildroot/blob/679b9ead7620bbf193620d1ebf56f53c1764d37a/package/weston/weston.mk)
with any later trial runtime, and review Buildroot `legal-info`. Review
emulator licenses separately before incorporating or distributing any one of
them. No software is installed by this directory.

After `make prepare` in a disposable checkout, inspect the Kconfig result
without building any packages:

```sh
qa="$PWD/tools/duolite/qt6-wayland-headless"
prepared="$PWD/build/source"
out="$(mktemp -d)"
cat "$prepared/buildroot/configs/banana_duolite_defconfig" \
    "$qa/duolite-qt6-wayland.fragment" > "$out/duolite-wayland.defconfig"
make -C "$prepared/.buildroot" O="$out" BR2_EXTERNAL="$prepared/buildroot" \
    BR2_DEFCONFIG="$out/duolite-wayland.defconfig" defconfig
grep -E '^(BR2_PACKAGE_(MESA3D_ADRENO|QT6WAYLAND|QT6BASE_OPENGL_ES2|WESTON_DEFAULT_HEADLESS|WESTON_SHELL_KIOSK)=y|# BR2_PACKAGE_(WESTON_DRM|WESTON_XWAYLAND|QT6BASE_EGLFS) is not set)$' "$out/.config"
python3 "$qa/test-runner.py"
```
