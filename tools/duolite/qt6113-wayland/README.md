# Duo Lite Qt 6.11.3 source-first trial

Implement the available 6.11.3 tooling now. This adds no Qt package to the
stock firmware and does not depend on Qt 6.12.1. It uses the approach
demonstrated by [Aleksei's Qt package](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/packages/graphics/qt6/package.mk)
and [SM6115 device options](https://github.com/aleksei74/ROCKNIX/blob/4fe7ba50802e489272236fbaa53c6061b94c2b4e/projects/ROCKNIX/devices/SM6115/options):
match the native host generators to the ARM64 Qt build and respect Freedreno.
This is not a copy of their all-module recipe, KWin session or binaries.

## Exact pins and limits

- [Duo's Buildroot pin](https://github.com/buildroot/buildroot/tree/679b9ead7620bbf193620d1ebf56f53c1764d37a)
  is 2026.02.3. `prepare.py` verifies the prepared version and base recipe
  digests before copying the tree to a separately supplied directory.
  It replaces the shared 6.9.1 release pin and only the source checksums for
  QtBase, QtWayland and an optional **host-only** Qt Tools. Native QtBase
  moc/rcc/uic and QtWayland scanner are tied to target 6.11.3, not guessed
  from the system's installed SDK. The four host/target packages retain the
  package framework dependencies and the target uses `QT_HOST_PATH`.
- Official module checksums: [qtbase](https://download.qt.io/archive/qt/6.11/6.11.3/submodules/qtbase-everywhere-src-6.11.3.tar.xz.sha256),
  [qtwayland](https://download.qt.io/archive/qt/6.11/6.11.3/submodules/qtwayland-everywhere-src-6.11.3.tar.xz.sha256),
  [qttools](https://download.qt.io/archive/qt/6.11/6.11.3/submodules/qttools-everywhere-src-6.11.3.tar.xz.sha256).
  The full URLs are derived by removing the suffix. These source hashes are
  **not** the Aleksei Qt monolithic tarball hash. Buildroot's existing
  corresponding-source/notice and license hashes remain intact; never
  bypass a mismatch. No archive body was fetched or built during verification.
- [QtBase v6.11.3 build config](https://github.com/qt/qtbase/blob/v6.11.3/.cmake.conf)
  requires CMake **3.22**; Buildroot plans host CMake **4.2.3**. The first
  widget uses its exact ARM64 Buildroot SDK, Bootlin GCC 14.3.0, QtBase
  GUI/Widgets/GLES and [QtWayland's client](https://github.com/qt/qtwayland/blob/v6.11.3/dependencies.yaml),
  not its optional QML or compositor module. QtSQL, networked Weston,
  DRM Weston, XWayland, XCB, and Qt EGLFS stay off. Do not copy all-module
  ROCKNIX outputs or enable a global QPA.
- The optional host LinguistTools selection also enables host QtNetwork as
  Buildroot requires. It deliberately does not select target QtTools. A
  standalone app requiring additional private interfaces, QtDBus, Linux
  input/backend libraries, SDL, or packaging changes needs its own fixture.
  This is not a claim of DuckStation/Pocket Native compatibility or permission.

## Reproduce the offline checks

Start with the prepared Duo tree from the [Wayland smoke reference](https://github.com/dj5927/bananaos_duo/commit/9ee0770de054b89ccab379088a2ab65c7112ff07).
Either profile uses its own new, isolated directory, not a shared build tree:

```sh
qa=/absolute/path/to/duolite-qt6113-upgrade
work=/absolute/path/to/new-qt6113-work
python3 "$qa/prepare.py" /absolute/prepared/duo/source "$work"
# For a separate optional host tools profile append --host-linguist.
python3 "$qa/test-sdk.py"
python3 "$qa/test-runner.py"
```

Kconfig and `RECIPE.txt` are metadata results. The script never invokes a
package build/download or starts Weston. The test fixtures exercise the
version/ABI gate and the clean headless launch/cleanup conditions. Where
the cloud disallows AF_UNIX, a positive mock socket case remains blocked by
that rule; it is not silently reported as a valid client connection.

In a separate builder with headroom, validate Qt dependencies with
`make -C "$work/br" O="$work/out" qt6base qt6wayland weston` using that
output's already selected `BR2_EXTERNAL`; add `host-qt6tools` only for the
optional profile. Proven source hashes do not prove Qt 6.11.3 compiles or
installs the expected plugins under the existing Buildroot recipes. Treat
missing/changed configure features, license files or plugins as blockers.

Then run `python3 "$qa/check-sdk.py" "$work/out"` (matching optional
Linguist flag if applicable). Build the widget using this SDK's versioned
CMake and Buildroot CMake toolchain, `QT_HOST_PATH="$work/out/host"`, and
`Qt6_DIR="$work/out/staging/usr/lib/cmake/Qt6"`. Resolve the Qt and QPA
paths inside the actual trial root, not host directories. The SDK gate is
metadata, not runtime proof. In a test root with POSIX timeout and no DRM:

```sh
DUO_WAYLAND_QA=1 sh "$qa/run-private-headless.sh" \
  /absolute/stock-trial-weston /absolute/duo-qt6-wayland-smoke
```

No live lease or inherited socket is accepted. The next physical test
requires the owner-managed DSI-1 bridge previously documented; only
BananaUI owns the lower DP-1 and its input, and neither test starts an
external display master. No real runtime test, firmware build, workflow,
active branch, release or OTA is part of this source trial.
