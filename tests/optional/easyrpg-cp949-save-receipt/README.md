# Optional EasyRPG CP949 / same-slot regression receipt

Use this after building the explicitly opted-in ARM EasyRPG standalone
package in an isolated Buildroot output. It is **not** part of the firmware
and does not enable the compact trial on any installed device. No game,
archive, save, firmware image, image capture, compiler or binary is included.

Inputs:

- Prepared Banana source root for the exact reviewed candidate (for
  `run-rpg-duolite`, `run-rpg`, and its sibling `emulator-defaults`).
- Completed isolated Buildroot output (`host/` staging/toolchain and
  `target/` for the private SDL and Player). The stock defconfig is left
  unchanged; first use a separate output and the explicit package option.
- Host `qemu-aarch64`, Bash, Python 3.12+ with Pillow, and the usual basic
  shell utilities. `QEMU` may point to an available executable.
- The **official** EasyRPG TestGame archive for
  [`4bbedb73492c80b79d8290e0b06ea86875b0bdc8`](https://github.com/EasyRPG/TestGame/tree/4bbedb73492c80b79d8290e0b06ea86875b0bdc8).
  The tested [codeload tar.gz](https://codeload.github.com/EasyRPG/TestGame/tar.gz/4bbedb73492c80b79d8290e0b06ea86875b0bdc8)
  has SHA-256 `871a60d2370f529e3df8ea47b7c5bba45fb5b13b3216a27a9505a00f5741478c`.
  Stage it separately; the runner verifies its hash and extracts only
  regular files from the official TestGame-2003 subtree.

```sh
bash ./run.sh "$PREPARED_BANANA_SOURCE" "$BUILDROOT_OUT" "$OFFICIAL_TESTGAME_ARCHIVE"
```

An optional fourth argument selects a separately built ARM Player for a
local engine-only test. Omit it on the cold hosted build: that positively
selects the just-installed binary, not a prior proof binary. The script
compiles only the two small synthetic-fixture/probe helpers. It does not
build a kernel/image, create a release, enter any real game directory or
require any credentials.

The launcher paths are relocated only inside a new disposable `RUNNER_TEMP`
(or `TMPDIR`) directory. A harmless inherited FD stands in for a physical
lease. The wrapper must still choose DSI-1, KMSDRM and the same FIFO; only
then does the runner substitute SDL dummy video/audio for ARM QEMU. Save path
and Korean encoding arguments are never overridden by the probe. Glibc
loader tracing verifies target-only libraries and the actual private SDL.
For the package-only pre-finalize tree it inhibits an earlier FreeType
staging RPATH without changing runtime/staging files; exit 77 means this
optional lane cannot establish a target-only runtime, not a package failure.

Positive/negative assertions:

1. Loose and legacy-byte ZIP copies produce distinct `Save01.lsd`, at the
   folder and `<archive>.save` paths respectively. The separately parsed
   saved actor names match the synthesized Korean strings. Load ZIP then
   folder, exercise genuine FIFO pause/freeze/resume/quit, and confirm no
   wayward writes to either source or the two established saves.
2. The same exact engine renders 9,216 unique test-color pixels from each
   Korean-named indexed PNG (loose folder and legacy CP949 ZIP name; UTF-8
   flag absent). Changing only the internal ZIP image name yields zero of
   either test color. This checks content/asset lookup, not merely the UI
   translation. It does not check audio, glyph appearance, or real KMS.

The receipt consists of the console success line and game/loader logs in
its printed scratch directory. Screenshots and saves are disposable;
**do not upload** scratch fixtures or outputs as Git source or release
assets. Keep this diagnostic separate from the baseline artifact job. If
needed, retain only this source kit and the textual status/receipt.
