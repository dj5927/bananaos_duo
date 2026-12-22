# Duo Lite Qt 6 offscreen smoke (review only)

This opt-in fixture tests the Qt Widgets ABI and host build tools without
opening a real display or launching an emulator. Nothing in this directory
is read by the default firmware build, launchers, update feed or CI.

## Scope and evidence

- Base: [Duo integration review 6a7c23c8](https://github.com/dj5927/bananaos_duo/commit/6a7c23c8f283ba622a03ebf5349b197ef89adb43). The prepared Duo defconfig is identical to the one at the alpha.2 build input 35b612d. Neither enables Qt 6.
- The exact [Buildroot Qt version pin](https://github.com/buildroot/buildroot/blob/679b9ead7620bbf193620d1ebf56f53c1764d37a/package/qt6/qt6.mk) is **6.9.1**. The existing Duo ABI is AArch64 Cortex-A73, Bootlin GCC 14.3/glibc 2.41.
- Verified with the pinned Buildroot Kconfig: the copied defconfig plus this fragment selects Qt6Base GUI/Widgets and auto-selects LinuxFB. XCB, EGLFS, OpenGL, Vulkan, SQL and QtWayland stay off; no default QPA override is set. Qt's [platform-plugin source](https://github.com/qt/qtbase/blob/v6.9.1/src/plugins/platforms/CMakeLists.txt) enables offscreen with FreeType. Kconfig does **not** prove that the plugin builds or is present in any firmware. No Qt runtime, display or gameplay test has been run.
- This is not a DuckStation port. The [audited DuckStation dependency file](https://github.com/stenzek/duckstation/blob/7b84426ce0bf2cfa6e1ec5c31a001082cac8d640/CMakeModules/DuckStationDependencies.cmake#L543-L576) requires Qt **6.12.1** with Qt Gui private APIs, LinguistTools and Linux D-Bus, SDL3 3.4.20 or newer, and its known dependency prefix. The [license at that same commit](https://github.com/stenzek/duckstation/blob/7b84426ce0bf2cfa6e1ec5c31a001082cac8d640/LICENSE) identifies per-file CC BY-NC-ND and PolyForm Strict terms; do not assume GPL or permission to adapt or redistribute. This fixture includes no DuckStation changes, source or assets.
- Keep the native Peel 3DS DRM route separate from its optional desktop Qt frontend. EasyPSP and EasyCast use SDL/DRM rather than Qt; BananaDS, Nano DS and libretro routes do not acquire a Qt dependency. Add Qt modules only if an individual adopted app actually requires them; native SQLite alone is not QtSql.

## Isolated opt-in

Use a disposable checkout, enough disk space, and the existing Duo build
prerequisites. From the repository root:

```sh
make prepare
qa="$PWD/tools/duolite/qt6-offscreen"
br="$PWD/build/source/.buildroot"
out="$(mktemp -d)"
cat build/source/buildroot/configs/banana_duolite_defconfig \
    "$qa/duolite-qt6-offscreen.fragment" > "$out/duolite-qt6.defconfig"
make -C "$br" O="$out" BR2_DEFCONFIG="$out/duolite-qt6.defconfig" defconfig
grep -E '^BR2_PACKAGE_QT6(BASE_(GUI|WIDGETS|LINUXFB|DEFAULT_QPA))?=' "$out/.config"
# Next, only in that disposable builder:
make -C "$br" O="$out" qt6base
cmake -S "$qa/smoke" -B "$out/offscreen-smoke" \
    -DCMAKE_TOOLCHAIN_FILE="$out/host/share/buildroot/toolchainfile.cmake" \
    -DQT_HOST_PATH="$out/host" \
    -DQt6_DIR="$out/staging/usr/lib/cmake/Qt6"
cmake --build "$out/offscreen-smoke"
```

Use the matched [Buildroot Qt6Base recipe](https://github.com/buildroot/buildroot/blob/679b9ead7620bbf193620d1ebf56f53c1764d37a/package/qt6/qt6base/qt6base.mk)
and its host moc/rcc/uic. Verify that CMake resolves against the target
sysroot, that the app and offscreen plugin are AArch64, and that they load
the matching target libraries. Do not copy a host distro Qt installation.
Before distributing even a trial runtime, inventory the installed Qt
components and their [upstream license files](https://github.com/qt/qtbase/tree/v6.9.1/LICENSES),
and review notices/corresponding sources from Buildroot `legal-info`.

Run only in an isolated matching trial root with the intended plugin and
an empty temporary home/config/cache. From the directory containing the
cross-compiled test:

```sh
trial_home="$(mktemp -d)"
env -u DISPLAY -u WAYLAND_DISPLAY -u QT_PLUGIN_PATH -u QT_QPA_PLATFORM_PLUGIN_PATH \
    HOME="$trial_home" XDG_CONFIG_HOME="$trial_home" XDG_CACHE_HOME="$trial_home" \
    QT_QPA_PLATFORM=offscreen QT_DEBUG_PLUGINS=1 ./duo-qt6-offscreen-smoke
```

Expected: `DUOLITE_QT6_OFFSCREEN_OK pixels=48 moc=ok rcc=ok eglfs=not_tested kms=not_tested`.
Check that missing or wrong QPA exits 78 before QApplication. Capture which
QPA shared object actually loaded. This demonstrates QWidget pixels,
a generated moc class and rcc content only.

An on-device GUI is a separate gate: no evidence yet that stock EGLFS
consumes BananaOS's borrowed DRM lease. Test Adreno/DSI-1 ownership,
upper-panel rotation, unchanged lower-panel touch, and Home restoration
on both normal and forced exit before adopting a lease-aware or compositor
handoff. Do not set a system-wide Qt platform. Measure A/B SquashFS size
and rerun update/rollback before any firmware integration.
