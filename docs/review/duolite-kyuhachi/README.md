# Duo Lite native Kyuhachi prototype — not enabled in alpha.3

The six-file source patch is rebased onto wrapper 7941f8e, with the
inner patch ordered 0012 after the integrated HOME/F work. The alpha.3
artifact-only child 92661b2 changes preparation metadata/workflows, not
the individual touched integration files. Nothing here was pushed,
released, or started as a firmware build.

- Corresponding source: official BananaLinux v0.7.53 asset
  Kyuhachi-X-0.8.1-BananaOS-0.7.53-corresponding-source.tar.gz,
  SHA-256 2af253f845b2a1c38f466a3f0588658c1a3cb33b624b58111256fcbd9aa0697a.
  The package does not install or copy any RG DS donor executable.
- Source archive/license pass the pinned Buildroot 679b9ead check-hash
  script. The donor’s linked FluidSynth is an ABI control, not a
  source-built candidate. The source-derived compile and strict
  symbol-ownership linker scripts were adapted and syntax-checked
  against the verified source archive's extracted scripts.
- Stock Buildroot configuration leaves the package off. Explicit opt-in
  resolved SDL2/GLES, Opus, Vorbis and FluidSynth; the pre-existing
  NP2kai selector and default remain unchanged. No PCM setting or audio
  fallback is forced by this patch.
- The new package installs its executable, language text, limited
  redistributable resources and libraries only behind a complete-runtime
  marker. A genuine source-built ARM64 **microfixture** (not an emulator)
  ran under QEMU, then exercised installation; the wrong machine, bad ELF,
  relocatable object, or missing library all failed with no ready marker.
- Exact wrapper and prepared source both pass git apply --check. ARM
  Cortex-A73 C++ front-end syntax check passed with the exact Duo header
  set. Launcher shell tests reject absent, malformed and reserved
  lease FDs and an incomplete install; scoped fixtures exercise the
  positive environment routing. A failed native lease cannot fall
  through to both screens or fork the full-card launcher.
- The previously built exact patched SDL2 ARM64 ELF (SONAME
  libSDL2-2.0.so.0) replayed against the archived Duo userspace: missing,
  malformed, closed and not-DRM FDs were rejected, preserving inherited
  FDs. Synthetic DRM succeeded with one DSI-1 modeset, zero new master
  claims and 1080x1920 physical → 1920x1080 logical, using 270° rotation.
  Synthetic timing and ownership are not physical Adreno proof. The older
  donor executable reached SDL_Init but was intentionally refused the
  bogus FD; neither rendered a game nor proved sound/input.

Publication/build gate: reserve sufficient space on a dedicated builder
with cpio, rsync, bc and standard exact Buildroot toolchain setup. Enable
BR2_PACKAGE_BANANA_KYUHACHI only in the isolated opt-in build; require the
real emitter's successful strict symbol audit, inspect its actual ELF
and dependencies under the exact resulting rooted userspace, and execute
the resulting product entrypoint on physical Duo hardware. Confirm
leased DSI-1 rotation, lower ownership and guest key/mouse, F pause/quit
and HOME return, identity of redistributable license/source archives,
and ALSA/MIDI with user data separately before promoting. Do not enable
the package or describe it as runnable before those gates.
