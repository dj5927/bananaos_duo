# Duo Lite: private offline PortMaster seed

This is an **opt-in local technical test**, not a normal image/OTA build option.
It stages only a PortMaster GUI ZIP the operator already obtained, and never
downloads anything or changes partitions. The source branch and CI contain no ZIP,
runtimes, game files, or seed by default. Do not put generated seed bytes in a
public build, source archive, release, or OTA feed.

## What exactly fits

- The [official 2026.10.03-1041 release](https://github.com/PortsMaster/PortMaster-GUI/releases/tag/2026.10.03-1041)
  lists `PortMaster.zip` at 24,131,471 bytes with SHA-256
  `6e4fa938c39efdb9237aa9973b3ce3f318242ada171f26cd72511b09e393fdf2`.
  It is the GUI package, **not** the `Install.Full.PortMaster.sh` 663,978,984-byte
  AArch64 installer with separate runtime archives. The
  [exact release recipe](https://github.com/PortsMaster/PortMaster-GUI/blob/b7172f655e8ec348709d88f0b297f9c16cf89aa3/do_release.sh)
  excludes lib SquashFS runtimes from the GUI ZIP and packages the separate
  architecture-specific runtime archives only into the Full installers.
- The pinned GUI release recipe packages variants of helper binaries for
  AArch64, ARMhf and x86-64. Duo is AArch64; its existing
  `/usr/share/banana/portmaster/bin/python3` adapter reports `DEVICE_ARCH=aarch64`
  and uses system SDL. Seeding does not add, select or change drivers or
  emulator runtimes; individual ports may need their own runtime downloads.
- The published alpha.65 root SquashFS is 219,521,024 bytes and the existing
  `genimage.cfg` uses two separate 1,073,741,824-byte root slots. Adding the
  compressed ZIP by size gives 243,652,495 bytes (232.37 MiB), leaving 830,089,329
  bytes before filesystem/metadata overhead; validation also requires a 2 MiB
  reserve. This is a size estimate, not a final image build. After any local
  repack, measure the actual final SquashFS against the same 1 GiB slot limit.
- The full image uses this same read-only root layout, creating writable DATA
  separately. OTA replaces the inactive root, not DATA. Keep the ZIP in
  the read-only root, not FAT16 boot or a DATA seeding operation. On first open,
  verify/extract into writable `roms/ports` as before. The manifest reports
  the archive and expanded file sizes so the operator can allow for staging
  plus filesystem overhead. Existing PortMaster is used as-is; installed
  ports, saved data, and custom shortcuts are never overwritten.

## Why this is not a public bundle

The [tagged GUI source LICENSE](https://github.com/PortsMaster/PortMaster-GUI/blob/b7172f655e8ec348709d88f0b297f9c16cf89aa3/LICENSE)
is MIT. But the release recipe also includes
[`Aero Matics Regular.ttf`](https://github.com/PortsMaster/PortMaster-GUI/tree/b7172f655e8ec348709d88f0b297f9c16cf89aa3/PortMaster/utils/pmsplash/assets),
whose [separate notice](https://github.com/PortsMaster/PortMaster-GUI/blob/b7172f655e8ec348709d88f0b297f9c16cf89aa3/PortMaster/licenses/LICENSE-aeromatics.txt)
states CC BY-NC-SA 3.0. The recipe does not exclude this font. The
[tagged gptokeyb2 notice](https://github.com/PortsMaster/PortMaster-GUI/blob/b7172f655e8ec348709d88f0b297f9c16cf89aa3/PortMaster/licenses/LICENSE-gptokeyb2.txt)
is GPLv2; [7zzs](https://github.com/PortsMaster/PortMaster-GUI/blob/b7172f655e8ec348709d88f0b297f9c16cf89aa3/PortMaster/licenses/LICENSE-7zzs.txt)
uses multiple terms including LGPL and the unRAR restriction. Do not infer
a firmware distribution grant from the upstream ZIP download or the GUI MIT
license alone. A public seed should replace or obtain separate clearance for
the splash font, pin matching sources and notices for remaining helpers, and
validate the resulting newly built archive. The exact official binary was
not downloaded or run for this source-only validation.

## Local build fixture

On the matching opt-in source tree, with an existing official ZIP:

```sh
python3 tools/duolite-portmaster-seed/pack-local-seed.py \
  --zip /path/to/PortMaster.zip \
  --baseline-rootfs /path/to/rootfs.squashfs \
  --output /path/to/new-private-seed-directory
```

The tool outputs `LOCAL-SEED.json` and one file under `overlay/`. Only
for a private build, merge that output's `overlay/` into a disposable staged
root tree before making SquashFS, using the bootstrap on this same branch.
Never add generated files to the project overlay or CI. No content goes in
FAT16 boot. Without the seed, normal shipping behavior remains unchanged.
The launch order is: existing install, user ZIP at `roms/ports/PortMaster.zip`,
private packaged seed, then the existing online first-run fallback. A corrupt
seed fails without extraction or networking. Nothing installs just by booting
and an incomplete preexisting install still requires deliberate repair.

`python3 -B tests/test-duolite-portmaster-local-seed.py` runs a synthetic
pack-to-bootstrap CLI round trip, including first offline open, preservation and
corruption handling. It validates BananaOS preparation, not the upstream GUI,
catalog/updates, physical controller/display, or actual device hardware.
