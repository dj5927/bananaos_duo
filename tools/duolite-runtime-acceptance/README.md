# Duo Lite — independent runtime acceptance

This gate is read-only on the supplied images and ELF, even though the frontend can write synthetic settings in its private run directory. It never boots a real SD card, mounts a hardware device, launches a real ROM, uses a network connection, writes an updater/OTA file, or reads user credentials.

## Cloud example

```sh
python3 ./duolite-runtime-acceptance.py \
  --stock-image /absolute/known-alpha65-rootfs.squashfs \
  --unsquashfs /absolute/unsquashfs \
  --extractor-libdir /absolute/extractor-libs \
  --qemu /absolute/static-qemu-aarch64 \
  --frontend /absolute/alpha65-compatible-qa-banana-ui \
  --candidate-sha SHA256_OF_THE_EXACT_ELF \
  --audio-probes /absolute/94f1d18-witnesses \
  --regressions /absolute/d43fbd2-tests
```

Use `--candidate-image /absolute/candidate.squashfs` instead of `--frontend` and supply its complete SHA-256 to qualify a full rootfs. Run on x86_64 Linux with Python 3.11+, Pillow, Bubblewrap, readelf, and a static QEMU user binary; the candidate must expose the normal Duo paths. Missing tools, malformed media, unsupported namespaces, hash mismatch, nonstock /lib or ALSA resolution, or failed tests stop the check. No ship command is included. The private per-run `/tmp/duolite-runtime-acceptance.*` directory contains logs, verified test screenshots, synthetic audio, and a JSON summary.

- Actual published stock .65 rootfs: `38d4297451dcbb514adceba1427cac2f605b397efdb14400ddd79efd6b111709`. Its installed frontend, ARM64 loader, and actual ALSA library are additionally hash checked.
- The QEMU guest receives only the readonly extracted stock/candidate lib/usr paths and writable test data, not host libraries, input/audio devices, host home data, or arbitrary network sockets. The fixed /usr/lib:/lib path is inside the guest, following 94f1d18’s verification approach. QEMU’s A72 model is an AArch64 software witness, not a hardware A73 or Snapdragon performance claim.
- Detectable fixture/link-wrapper markers are rejected. Compare all 13 versioned stock ALSA imports, use the actual loader to list the complete DSO resolution, and use actual gpSP/mGBA core files to drive X settings and its return/persistence. The two pinned scripts reuse d43fbd2’s inert names and disposable settings. Optimized frontends without immediate binding/canary/fortification can be characterized as QA witnesses, not qualified release rootfs binaries.
- Stock/candidate home, Start settings, B return, X game menu, actual Korean (“ko”) loading and changed pixels versus English are checked on both 1707×960 / 1280×960 and 1365×768 / 1024×768 emulated panel pairs. These checks do not cover 100% translation text or glyph inventory.
- The audio witnesses use the extracted ALSA library with a local file/null sink and synthetic PCM capture. No real microphone is opened, no audio is captured from users, and no headphone/speaker GPIO is tested. Fixture markings never enter shipping source.
- A full rootfs passing this tool still needs the independent firmware integrity/A/B check, exact release SDK/provenance, and physical gate below. The Home-X witness intentionally uses the versioned trial flag in isolated QA; check the production default on a real device without a flag.

## Verified cloud witness, 2026-12-21

- Exact stock .65 and the unwrapped AArch64 folder-UI witness (`bb96fdbaa6f609d685d5a4251f568c0725b6dde0322cc74b35ecf466916e0786`) passed the comparisons above. The loader lists matched after dropping ASLR addresses, with 13 exact versioned ALSA imports each.
- Actual stock ALSA produced 17,758 bytes of non-silent menu PCM and an exact 960,000-byte synthetic mic replay. The bounded manual/X/B/touch checks selected and persisted mGBA on real packaged core files.
- Both [3DS shelf](https://github.com/dj5927/bananaos_duo/blob/d43fbd2cb40ee735f633c79a0524eb5d3179ee7c/tests/rgds08-3ds-shelf-headless.sh) and [underscore folders](https://github.com/dj5927/bananaos_duo/blob/d43fbd2cb40ee735f633c79a0524eb5d3179ee7c/tests/rgds08-rom-folders-headless.sh) passed. The earlier [ALSA qualification source](https://github.com/dj5927/bananaos_duo/blob/94f1d180a5b9e765369ddb76d0df329d420f9468/tools/duolite-rgds08-audio-qa/README.md) documents the witnesses.
- **Not release-ready:** this particular ELF did not have immediate binding, stack protector, or fortified imports. No complete integrated candidate-image or physical tests were run in this witness check.

## Physical device checklist, not yet run

Use Retroid Pocket Duo Lite on the exact candidate and compare with booted .65. First test on a spare microSD and keep the known-good .65 card separate. Do not use internal storage or install/flash ABL as part of this checklist; record image hash, device model, boot slot and whether any test flags are enabled.

1. **Cold/warm boot:** both screens light, top upright, lower full-extent touch, clean Home focus and geometry; check both stock-style and Carts modes if shipped.
2. **Menu and language:** switch English ↔ 한국어 and navigate list/settings. Check long subtitles and missing-glyph boxes, and verify settings survive orderly reboot. Open platform default settings via X, return via B to the same platform, use lower touch Back, and test a platform with no selectable cores does not open blank settings.
3. **Folders and scan:** use your own harmless/homebrew test content only. Test underscore-named Korean folder + matching icon, nested A/B and touch, Favorites and rename on a disposable test file; ordinary folders stay flattened. A successful SD rescan must not expose symlinks, phantom helper content, or empty 3DS shelves.
4. **Real audio and input:** menu sound at a comfortable level, speakers/headphones, volume display, no stuck audio after resume. Test microphone only if the operator explicitly opts in. Confirm no ghost presses, and verify exact documented FPS/FF/save/load combinations using approved homebrew if those cores shipped.
5. **Display ownership/resume:** launcher→approved emulator→launcher restores both panels, controller/touch, and default rotation; exercise suspend/resume and orderly shutdown. Validate primary/secondary GPU mailboxes/flip timing on hardware rather than extrapolating QEMU.
6. **Boundaries:** no power loss test, no SD formatting or writes to existing user ROMs/saves, and no publish until independent artifact and hardware checks have owners. Attach only nonsecret logs/screenshots and name what was not measured.

Status for available QA witnesses is never “release passed”. Missing full candidate rootfs or physical coverage remains an explicit blocker, not a silent skip.

