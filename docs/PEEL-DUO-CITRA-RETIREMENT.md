# Duo Lite: retiring the bundled RetroArch 3DS route, after Peel verification

The switch is **not active**. In alpha.65, the normal Nintendo 3DS tile
launches RetroArch/Citra, and that path renders both game screens on the upper
display. The separate Peel 3DS Display Test is a synthetic panel test. Success
there does not establish that a full native Peel runtime works. Keep the
existing Nintendo 3DS launcher and bundled Citra intact until the checks below
pass on a Duo Lite.

## First hardware trial: no default change

1. Keep the current bootable SD or recovery slot. Use a specifically marked
   Duo Lite test image on a spare SD, or test on the inactive SD root slot using
   the ordinary updater. Do not change Android, the internal disk, or the
   previous system slot. Do not write any release to the regular feed.
2. Verify the installed root matches the tested package. Launch the fixed
   synthetic display test twice. Both connectors must report successful
   native GBM/DMA-BUF rendering and a known row order. The upper logical image
   must be upright and show **only** the upper content; the lower panel must
   show **only** the lower content, with no mirrored upper content or
   RetroArch companion overlay. Test lower touch at four interior corners and
   the center, and verify that upper content does not react to a lower pointer.
   On exit, both panels must return to the usable launcher, with no visible
   black panel, stuck input, orphan process or device reboot.
3. Before removing Citra, repeat split-screen, touch, normal in-game save,
   next-launch reload and exit with the proposed native Peel build using
   purpose-built unprotected homebrew. Repeat from a cold boot and a subsequent
   launch, and verify a non-3DS RetroArch platform still opens correctly. The
   synthetic-only image cannot meet this second gate. If either test fails,
   keep Citra and report the first failed condition, build identity and
   sanitized logs; use the recovery slot rather than resetting writable data.

## Cutover changes, only after the device gate

- Keep the **same platform ID `3ds`**, Nintendo 3DS tile, default ROM folder
  `3ds` and aliases. Use the verified native entry as its single official
  launcher, with both panels handed over together. Scan only formats proven to
  work with that new entry; do not rename, move or delete any existing game
  files. Keep the synthetic diagnostic separate from the ordinary game catalog.
- Update the backed-in route in
  `overlay/buildroot/board/duolite/systems-extra.conf` (assembled by
  `overlay/buildroot/board/duolite/post-build.sh`). Remove the 3DS/Citra row
  from the shared RetroArch system table in `patches/0001-duo-lite.patch`;
  update `tests/test-emulator-settings.py` for the native exception. The
  home/quick-launch path must use the same canonical route, not different
  settings or the RetroArch single-panel handoff.
- A card's `/data/banana/systems.conf` is merged over the image. Alpha.65
  `systems.history` has no old 3DS route row. Register the exact old stock
  route as historical. If removing the stock diagnostic tile, record all its
  old defaults too. History alone does not catch different whitespace, an
  empty `run` or a customized command. Under the Duo-only native policy,
  protect just the **effective** `[3ds].run` after the merge; never edit the
  user's card config. Preserve chosen folders, aliases and all unrelated
  platforms. An old `core.3ds` value must remain harmless, not become a
  fallback. Do not remove the user's manually installed RetroArch cores.
- Disable `BR2_PACKAGE_LIBRETRO_CITRA` in the Duo Lite build configuration
  and replace the Citra-presence rules in `overlay/tools/duolite/check-image.py`.
  In the final SquashFS, assert that the validated native entry is present,
  the normal 3DS tile appears once, and the old bundled Citra core file
  `/usr/lib/libretro/citra_libretro.so` is absent, including after an
  incremental build. Leave RetroArch itself and all other cores unchanged.
- Test both an empty data card and one with a full alpha.65 config copy plus
  separate cards with an explicit old 3DS launcher, a blank old launcher and
  an intended folder override. Verify A/B update/rollback keeps the old slot
  game, saves and settings accessible. Only then build the normal OTA.

### Save compatibility

The Duo stock RetroArch profile points to `/data/saves`, `/data/states` and
`/data/bios`. The [Libretro Citra directory documentation](https://docs.libretro.com/library/citra/#directories)
also notes that Citra's persistent user directory and save location can vary
with its core option. Preserve the whole writable data partition and custom
paths. Keep new native saves and states separate during the test; use an
explicit, independently verified workflow for any supported in-game save
transfer. Never automatically load or replace a Citra quickstate with Peel:
cross-core save-state compatibility has not been established. Recommend a
normal in-game save and a backup before the eventual switch.

### Current offline regression

```sh
python3 tests/test-peel-duo-citra-transition.py path/to/alpha65/rootfs.squashfs
```

The test inspects the unchanged local alpha.65 image and runs the known
`systems-merge` on isolated config fixtures. It reproduces the stale Citra
route and reappearing diagnostic tile, verifies exact-history handling, and
models the single effective route lock without changing runtime source,
firmware or card files.

The file-backed updater regression also verifies that synthetic 3DS library,
legacy in-game save/state, user-installed core and settings files are
unchanged after applying an update and rolling back. It does not attempt to
load a legacy state in the new runtime.
