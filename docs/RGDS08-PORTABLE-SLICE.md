# RG DS 0.8.0.38 → Duo Lite: platform defaults (trial)

The shipping Duo Lite `v0.1.0-alpha.65` tree points to BananaLinux
`54123092f4cb8195d01b82ad12c880d35de059d0` (version `0.5.3.6`).
The donor is **dj5927/BananaLinux** `v0.8.0.38`
(`760dc2ac87b16a6bfc1c7bbf57b1f8f165b02a32`), not Bananalinux 0.8.1.
They share the .65 pin as merge base. Its `ui/src/main.cpp`
`openHomePlatformDefaults`, `ui/src/settings.cpp` `openPlatformDefaults`,
and `ui/rnds/RndsUI.cpp` “Platform defaults” hint are the navigation reference.

On a supported Home platform, X selects that platform's **existing Duo**
Settings → Other systems → Emulators row. B from this shortcut returns
directly to Home; B after manual Settings entry still follows the usual
breadcrumbs. The original game-list X and touch-based Home Edit remain.
Collections, app and Ports tiles, parental mode, and platforms without a
matching installed emulator option follow stock X behavior. This trial adds
neither new settings nor missing native/emulator providers.

It requires both a UI binary built with `-DBANANA_DUO_RGDS08_DEFAULTS_TRIAL`
and `BANANA_DUOLITE_RGDS08_HOME_DEFAULTS=1` in its environment. No packaged
defaults/boot profiles are enabled by this branch. This is not a rebase of
the firmware, a replacement of its Qualcomm board/KMS layer, or an OTA.

## Headless regression

First prepare the pinned .65 UI and vendors with the repository's source
preparation scripts, including the new trailing patch. On a disposable build
machine, build with the UI's usual dependencies, no ALSA for headless tests,
the trial macro, and the data-only link wrapper. The wrapper substitutes
presence checks for gpSP and mGBA; it never loads a core. Example (bash,
run from this repository, with `UI_SRC` set to the prepared UI directory):

```sh
repo="$PWD"
test_obj="$(mktemp -d)"
cc -c "$repo/tests/rgds08-platform-defaults-cores.c" -o "$test_obj/cores.o"
make -C "$UI_SRC" ALSA=0 CXXFLAGS='-O0 -DBANANA_DUO_RGDS08_DEFAULTS_TRIAL' \
  LDFLAGS="-Wl,--wrap=access $test_obj/cores.o" banana-ui
sh "$repo/tests/rgds08-platform-defaults-headless.sh" "$UI_SRC/assets/rnds" "$UI_SRC/banana-ui"
```

For an AArch64 CPU build, compile the same fixture with the target C
compiler and run the same test with an executable QEMU user-mode wrapper
as its second argument. The fixture changes only disposable settings, has
no actual game data, and does not use DRM, input, sound, or a handheld.
