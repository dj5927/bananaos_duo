# Duo Lite: stock ALSA frontend checks

This is non-installable QA for the RG DS 0.8.0.38 foundation port on Duo Lite
alpha.65 (base frontend `fd9d4e6`). It does not change or update a firmware
release, board, emulator, device, or boot card.

The tests build the prepared checkout's **real** `sound.cpp` and `mic_test.cpp`
with `BANANA_ALSA`, and exercise them on AArch64 QEMU with the alpha.65
`libasound.so.2`. ALSA is given a private configuration containing exclusively
file and null endpoints. There is no real microphone reading, capture from a
user, or speaker playback.

```sh
sh tools/duolite-rgds08-audio-qa/run.sh \
  /path/to/prepared/ui /path/to/aarch64-cxx /path/to/qemu-aarch64 \
  /path/to/extracted-alpha65-root /path/to/alsa/parent/include
```

Use an AArch64 compiler wrapper configured for the target sysroot and
`-march=armv8-a -mtune=cortex-a73`. Supply the directory that contains
`alsa/asoundlib.h` as the last argument.

- The menu check plays the bundled scroll cue, verifies non-silent PCM, and
  releases the stream.
- The microphone check opens synthetic PCM capture, records to RAM, requests
  playback, and compares 240,000 stereo frames sample-for-sample.
- The alpha.65 rootfs verified here had SHA-256
  `38d4297451dcbb514adceba1427cac2f605b397efdb14400ddd79efd6b111709`.
  Its ALSA library had SHA-256
  `dc039b8de8998d0a3adb8fc48afe2684f970bd60c60b1d6e68d3d8fd829f2aaf`.

A Debian GCC 14 cross SDK and Debian ALSA 1.2.14 headers were used for the QA
compilation, not the original Bootlin release SDK. The runtime library above is
the original alpha.65 library, not Debian's. This validates audio code and its
library calls without claiming physical speakers, microphone, panel/controller
behavior, stock hardening/build reproducibility, or a release-qualified binary.


## Full frontend qualification (virtual only)

The normal `make ALSA=1 banana-ui` target linked without fixture hooks;
the optimized hardened variant also linked from all 78 product objects.
The hardened QA ELF SHA-256 is
`44c81684c96797960064fdf7f0762d0054a879c700fd4e9c673c2755c4ad3fe4`.
It is not a release artifact.

- The unmodified alpha.65 loader resolved the complete dependency list
  from the stock root and the binary imports the same 13 versioned ALSA
  symbols as the installed frontend. No RPATH, RUNPATH or access wrappers.
- The ELF has PIE, immediate binding, RELRO, a non-executable stack, stack
  canary imports and fortified libc calls.
- Both complete 3DS visibility and RG DS platform-settings shortcut
  headless suites passed on ARM64 QEMU. The shortcut tests use actual
  alpha.65 gpSP/mGBA files, with an isolated missing-core case; no fake
  core-presence hook. A separate full stock core inventory check also
  confirmed X opens the GBA settings, saving mGBA and closing with B.

Release SDK and physical hardware checks are still required before updating a
device. No release, OTA, settings defaults, or existing tag was changed.
