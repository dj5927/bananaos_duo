# Shared Qt 6.12.1 SDK candidate (Duo Lite, package-only)

A separate QA lane using the maintainer's opt-in Wayland profile as the
starting point. This does not replace the Qt 6.11.3 runtime trial.
It patches a private copy of pinned Buildroot 2026.02.3, keeping QtBase,
QtWayland, Qt Multimedia, Qt Shader Tools and host Linguist tools on
one release. No edits to the stock defconfig, Mesa recipe or release workflow.

The package delta is scoped to the required Qt modules and derived from
[Buildroot 679b9ead..ce3c277](https://github.com/buildroot/buildroot/compare/679b9ead7620bbf193620d1ebf56f53c1764d37a...ce3c277588164b72640e173f4e78f754443a6c19).
It retains upstream source and license hashes, host/target tool setup,
and the relevant Qt Multimedia and Wayland changes. The isolated profile
rejects enabling other Qt modules not covered by this backport.

- Azahar RF needs Widgets, Multimedia, Concurrent, D-Bus and private GUI/QPA.
- ARMSX2 3.0.4's Qt frontend needs at least Qt 6.10, matching private Qt
  headers and host tools.
- The audited DuckStation source snapshot requires at least Qt 6.12.1.
  This is a version-gate check, not a proposal to repackage its AppImage
  or proof that its standalone source build is supported here.
- The existing PPSSPP 2.0.1 SDL frontend does not require Qt.

After `make prepare` in a disposable checkout, run with a fresh path
outside the source tree (and a Linux PATH without whitespace):

```sh
work=/absolute/new-qt6121-qa
python3 tools/duolite/qt6121-common-sdk/prepare.py build/source "$work"
make -C "$work/br" O="$work/out" BR2_EXTERNAL="$PWD/build/source/buildroot" \
    qt6base-source qt6wayland-source qt6multimedia-source qt6shadertools-source host-qt6tools-source
```

The checks applied the recipe patch exactly, matched pinned host and target
versions and enabled the intended dependencies, and downloaded and verified
the five selected module archives. Local SDK compilation and the three
Qt emulator frontend builds have not been completed. Wayland is enabled in
the Vulkan loader; the stock Turnip ICD recipe remains X11-only. No GPU,
physical panel or gameplay result is claimed.
