# Azahar RF Qt/Wayland preflight (Duo Lite review only)

This is the next opt-in check after the private Qt Widgets/Weston smoke.
It is not a new firmware package, a compositor change, or an Azahar binary.
It does not use a ROM, touch the lower panel, acquire a DRM display/lease,
write emulator configuration, or alter the standard Ports launcher.

Our earlier BananaOS Duo Lite v2.3 trial launched RF through Qt/Wayland.
With a Wayland-capable Turnip ICD alone, the Vulkan instance request still
returned `VK_ERROR_EXTENSION_NOT_PRESENT`. Testing the paired Wayland-enabled
loader and ICD resolved `vkCreateInstance` and exposed the Wayland surface
entry point in QEMU; actual panel output was not established. No runtime
or third-party binaries from that image are included here.

The probe links the Qt modules that the
[pinned RF frontend](https://github.com/rfandango/azahar-rf/blob/b36570a5ad88ab60a60714a3f1634e0df85a6371/src/citra_qt/CMakeLists.txt#L288-L320)
uses and compiles against its private QPA header. It uses the private Weston
runner already on this review branch. Inside that session it checks the
loaded Vulkan loader's ability to create a Wayland-enabled instance and find
the Wayland entry point. It deliberately does not create a surface or submit
frames. Success says nothing about Qt Vulkan WSI scanout, rotation, touch,
menu restoration, actual RF compilation or NCE.

## Shared Qt SDK, per-app requirements

Keep one target/host Qt version per SDK and build each source-based
standalone frontend against it. Treat private Qt headers and QPA plugins as
version-matched; do not swap libraries under an independently built app.

| Frontend | What a shared SDK must support |
| --- | --- |
| Azahar RF, pinned above | Qt Widgets, Multimedia, Concurrent, DBus and private GUI/QPA; Linux Vulkan presentation via Wayland or XCB. The pinned CMake does not specify a minimum for system Qt. |
| [ARMSX2 3.0.4](https://github.com/ARMSX2/ARMSX2/blob/3.0.4/cmake/SearchForStuff.cmake) | Desktop Qt frontend requests Qt 6.10 or newer and host tools including LinguistTools; newer Qt also requires the matching Core/Gui/Widgets private modules. Not covered by the 6.9.1 QA SDK. |
| [PPSSPP 2.0.1](https://github.com/hrydgard/ppsspp/blob/v2.0.1/CMakeLists.txt) | Keep the existing SDL frontend independent of Qt. If a Qt frontend is selected later, test that build separately; the SDL build does not set the shared Qt minimum. |
| [DuckStation source snapshot](https://github.com/stenzek/duckstation/blob/7b84426ce0bf2cfa6e1ec5c31a001082cac8d29427/CMakeModules/DuckStationDependencies.cmake) | The audited newer source pin requests Qt 6.12.1 with private modules. Check the specific chosen pin before a source build. An official AppImage is a separate, bundled runtime and does not prove compatibility with this SDK. |

If the goal is to source-build the pinned ARMSX2 and the newer DuckStation
snapshot with one SDK, 6.9.1 and 6.11.3 are both insufficient. Evaluate Qt
6.12.1 with the relevant packages as a separate Buildroot uplift rather
than claiming cross-emulator support from this probe.

## Development checks

Use a matched host/target Buildroot SDK, including the target private Qt
headers and Qt Core, Gui, Widgets, Multimedia, Concurrent, DBus and Wayland
QPA. Include target Vulkan headers. The existing Widgets-only QA SDK is not
sufficient. In the isolated build/runtime under test, use a Vulkan loader
and an MSM Turnip ICD both built with Wayland WSI. Do not replace the stock
system Mesa or change global launch settings. The existing QA runner clears
the environment; dependencies and the one intended ICD must resolve from
the isolated runtime's own filesystem, not an inherited override.

For Kconfig only, layer `duolite-rf-qt.fragment` on the prepared Duo
defconfig and private Wayland fragment, replacing the earlier explicit
Vulkan-off setting. This enables Qt SDK dependencies and the Vulkan loader,
but does **not** change the X11-only stock Mesa recipe into a Wayland ICD.

```sh
qa=tools/duolite/azahar-rf-qt-preflight
prepared="$PWD/build/source"
cfg="$(mktemp -d)"
{
    cat "$prepared/buildroot/configs/banana_duolite_defconfig"
    sed '/^# BR2_PACKAGE_QT6BASE_VULKAN is not set$/d' \
        tools/duolite/qt6-wayland-headless/duolite-qt6-wayland.fragment
    cat "$qa/duolite-rf-qt.fragment"
} > "$cfg/duolite-qt.defconfig"
make -C "$prepared/.buildroot" O="$cfg" BR2_EXTERNAL="$prepared/buildroot" \
    BR2_DEFCONFIG="$cfg/duolite-qt.defconfig" defconfig
```

From a prepared QA environment (not an active BananaUI or Ports session):

```sh
qa=tools/duolite/azahar-rf-qt-preflight
out="$(mktemp -d)"
cmake -S "$qa" -B "$out" -DCMAKE_TOOLCHAIN_FILE=/absolute/sdk/share/buildroot/toolchainfile.cmake
cmake --build "$out"
# After copying the candidate into the separate QA runtime:
DUO_WAYLAND_QA=1 sh tools/duolite/qt6-wayland-headless/run-private-headless.sh \
    /absolute/weston /absolute/duo-azahar-rf-qt-preflight
```

The diagnostic prints the loaded loader path and the first failure.
`RF_QT_WSI_PREFLIGHT_OK` is only an instance/entry-point and Qt module
result. The next display check should follow the maintainer's order:
compositor buffer readback, then one upper-panel frame owned by BananaUI,
with lower screen and input left alone. No RF/Turnip optimizations are
in scope for this check.

The loader logic can be regression-tested with fake entry points without
Qt, Weston, a GPU or a Vulkan loader:

```sh
c++ -std=c++17 -Wall -Wextra -Werror -I /absolute/vulkan/headers/include \
    "$qa/test-vulkan-wayland.cpp" -o "$out/test-vulkan-wayland"
"$out/test-vulkan-wayland"
```


## Review evidence

- Prepared the pinned BananaOS source and resolved the combined Buildroot
  Kconfig: Qt Wayland/Vulkan, Concurrent, DBus, Multimedia/ALSA and the Vulkan
  loader selected; Weston remains headless.
- The C++ probe cross-compiled and linked as AArch64 ELF with the ROCKNIX
  Qt 6.11.3 SDK. That is a compile reference only, not a BananaOS SDK result.
- Host fake-Vulkan test covered success and missing loader, instance creation,
  Wayland extension and instance entry-point failures. The inherited Weston
  runner mocks passed. No actual Qt/Weston QA run or RF hardware game result.
