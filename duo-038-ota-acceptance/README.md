# Duo Lite .38 migration: stock-updater, file-backed acceptance

Run from the cloud workspace. This is not a firmware installer. It may allocate
several GB temporarily and never requires a real card, USB device, root, sudo,
a mounted boot partition, host drop_caches, Windows, or live GitHub publication.
No target binaries from the candidate are executed.

Known historical reproducibility vector with the exact .64 installed source and
published .65 archive:

```sh
python3 -B duo-038-ota-acceptance/check-file-backed-ota.py --known-65
(cd duo-038-ota-acceptance && python3 -B -m unittest -v test_preflight.py)
```

Once a genuine .38-derived **Duo** archive and independently agreed outer
digest are available, use:

```sh
python3 -B duo-038-ota-acceptance/check-file-backed-ota.py \
  --candidate /path/to/candidate.update.tar \
  --version EXACT_EMBEDDED_VERSION \
  --candidate-sha256 EXPECTED_LOWERCASE_SHA256
```

The exact previously published .65 OTA and host `unsquashfs` are read from the
known workspace staging inventory. They can be selected explicitly with
`--stock65`, `--unsquashfs`, and `--libs`; the stock package/content SHA pins
remain mandatory. The validator has no command to publish or install any package.

Acceptance checks:

1. Bounded safe regular archive inventory; matching outer and member hashes;
   exact embedded board/version; only the pinned Duo kernel and DTB and a
   genuinely different rootfs. Image contents are also separately subject to
   the project's source/ELF/features preflight, not proved by a differing hash.
2. Exact installed shell updater and OpenABL boot helper extracted from the
   stock rootfs, as well as matching tools inside the candidate. On the mock,
   only boot, kernel observations, regular-file block-device tests, and
   physical mount/cache/network interfaces are substituted. Actual
   update/guard/version/checksum/install/readback/BLS logic remains in place.
3. Mocked GitHub JSON enables and disables prerelease discovery; skips draft,
   wrong board and missing checksum releases; real curl `file://` transfers
   the candidate and rejects a false advertised SHA before a valid download.
4. Installs into the inactive regular file from either running slot, verifies
   independently read back root bytes plus kernel, DTB and slot version, and
   checks expected PARTUUID, unchanged kernel options and recovery when
   simulating reboot + rollback. Full active-file hash, original image
   kernel/DTB, mock ROM/save/state/per-game config, and the inactive file
   out-of-span tail sentinel must remain unchanged.
5. Rejects update while playing a game, while the inactive root appears
   mounted, after a mid-write interruption, and after positive readback
   corruption. A candidate with no verified complete write is never selected
   as the default. Abort is confined to the harness.

A published .65 pass is evidence for the harness/updater logic, not a new .38
build. A synthetic file test further validates the reusable CLI, not firmware.
Neither is evidence of a real device booting/swapping slots: actual SD I/O,
OpenABL behavior, panel/touch/audio/emulator checks, power-loss recovery and
release-feed discovery over a user's network require separate acceptance.
