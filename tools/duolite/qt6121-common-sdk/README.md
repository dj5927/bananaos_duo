# Duo Lite shared Qt 6.12.1 SDK, package-only test

Based on [Aleksei's draft PR #2](https://github.com/dj5927/bananaos_duo/pull/2),
head `b5e43bd5a2c62d64a4ab042441d155031801e8be`, with unchanged Qt recipe source and
license hashes from [the Buildroot delta](https://github.com/buildroot/buildroot/compare/679b9ead7620bbf193620d1ebf56f53c1764d37a...ce3c277588164b72640e173f4e78f754443a6c19).
The runner prepares exactly `232860e8adfcc3e77dfda7886c162dcc9974eb77` with
Buildroot 2026.02.3. Neither firmware defaults nor the Qt 6.11.3 branch changes.
This is independent of Azahar PRs and the SDL EasyPSP frontend.

## Why the branch has a small extra QtBase patch

The [Qt 6.11.3 QA run](https://github.com/dj5927/bananaos_duo/actions/runs/50978094429)
reached compilation and installed QtBase and Weston. Both legacy QtWayland
configurations produced no work; CMake ignored the legacy client option and
no Qt scanner or platform plugin was installed. Its software widget did not run.

The actual 6.12.1 [Wayland client and QPA](https://github.com/qt/qtbase/blob/v6.12.1/src/plugins/platforms/wayland/CMakeLists.txt)
and [host scanner](https://github.com/qt/qtbase/blob/v6.12.1/src/tools/qtwaylandscanner/CMakeLists.txt)
build in QtBase. The supplemental patch uses a QA-only Kconfig option and
adds direct Wayland build dependencies before QtBase configuration, with the
host scanner forced on and target Wayland + EGL forced on. This is not the
legacy QtWayland compositor package. Weston headless/kiosk is only a local test
compositor, not a firmware service. The existing Mesa/Turnip recipe is
untouched; loader Wayland WSI is not evidence that the stock X11-only
Turnip ICD can present on Wayland.

## Test gates

1. `make prepare` from the pinned firmware input; independently run this
   branch's `prepare.py <prepared source> <fresh isolated scratch>`.
   This applies the upstream backport and the supplemental diff. Exact Buildroot
   module hashes, matched versions and expected dependency edges must pass.
2. The internal branch-only workflow first verifies the disposable runner, at
   least 40 GiB free, and the real AArch64 QEMU AF_UNIX/memfd/SCM_RIGHTS probe.
   It compiles only QtBase, Qt Multimedia, ShaderTools, host Linguist and
   headless Weston (including their Buildroot dependencies). No firmware
   images, credentials, release, public assets, device access, or OTA.
3. Require the actual 6.12.1 host and AArch64 SDK modules, GuiPrivate config,
   platform plugin and exact ARM ELF libraries. Exercise `qtwaylandscanner`
   on original protocol XML, and verify real native moc, rcc, uic, lrelease
   and qsb version output. Report failed checks to the logged receipt.
4. Compile and start the client with the just-built target and forced named
   Wayland socket, no X11/offscreen fallback. Observe the Qt QPA plugin,
   real `xdg_surface` configure, exposure and all 48 QWidget pixels in
   client memory. The test also directly exercises QtGui/QPA private headers,
   QtConcurrent, local D-Bus message construction and Multimedia audio format
   API, not a physical D-Bus bus or sound device.

The seven Qt tarball source hashes match [Qt's published SHA-256 files](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/).
Original PR and amended local metadata checks passed. SDK compile and runtime
pass require corresponding fresh hosted receipts; Kconfig is not evidence of
build, QPA, KMS, Adreno output, real two-panel ownership/touch, audio or gameplay.
Executables and rootfs are never uploaded from this workflow. Qt's version floor
alone does not solve newer DuckStation redistribution, Mesa WSI, or device
display/application requirements. ARMSX2/Azahar need their own source and running
application tests.

## First-build receipt and targeted retry

[Run 50985494215](https://github.com/dj5927/bananaos_duo/actions/runs/50985494215)
compiled and installed the Qt 6.12.1 packages, actual ARM Wayland QPA and
same-release native scanner; it stopped before CMake/client execution because
the verifier expected an `out/staging` alias. Buildroot only creates that alias
at `staging-finalize` (intentionally not run). The fixed verifier executes the
validated compiler symlink by its original name, because the Buildroot wrapper
dispatches by that name, and checks the exact local `-print-sysroot`. The Qt
client uses the same verified path. Nothing changes in Qt build recipes or
production. The lost hosted job uploaded diagnostics only; testing the client
in a new job needs new QA package outputs, not a full firmware rebuild.

[Run 50995811765](https://github.com/dj5927/bananaos_duo/actions/runs/50995811765)
reached the exact sysroot and installed all Qt packages again. Buildroot used
`/usr/local/bin/cmake`, so no SDK-specific CMake was installed. The test now
asks Buildroot for its own tool choice, validates that executable/version and
the exact Bootlin target/sysroot, and compiles an ARM C++ witness via CMake
and runs it with QEMU's controlled arguments and environment **before** the
expensive Qt compilation. QT_HOST_PATH names only the matching native tools;
Qt6_DIR and CMake package search point only to the target root. The genuine
Qt SDK scanner, tools, module CMake configs and AArch64 plugin/libraries
are still verified after install, and the real test still requires XDG
surface and pixel evidence. The early CMake/QEMU witness is not a Qt app.

Only four byte-checked public Qt .tar.xz source archives may enter a pinned
GitHub Actions cache. This avoids re-fetching those sources on future runs;
it does not save or reuse an unknown SDK, runner image, build tree, binaries
or firmware. The previous sealed workflow artifacts contained diagnostics
only, so this does not recover their vanished compilation outputs.
