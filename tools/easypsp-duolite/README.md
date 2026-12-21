# Duo Lite EasyPSP synthetic QA

Source-only developer fixture. It is not an installer, emulator download, firmware inclusion, or OTA. The deployed PSP launcher and all other systems are unchanged.

## Scope

- Exact firmware reference: BananaOS Duo Lite `8276fb0caf3f8e19a5aa7bccd4183f92339c6db0` (alpha.64).
- The optional PPSSPP patch targets the existing EasyPSP 2.0.1 integration checkout at `c605ca39d5c0fe47e952ebb2301771263c96c389`, not stock upstream PPSSPP v2.0.1. This folder does not redistribute that underlying checkout; `verify-source.sh` requires it and checks the exact revision, original file hashes and patch applicability.
- `BANANA_EASYPSP_DUOLITE_EXPERIMENTAL` permits only `--version` and `--duolite-lower-panel-proof`. It reuses the EasyPSP lower companion Canvas on an in-memory 1280��960 XRGB8888 fixture. All other app startup is denied in this QA build; it neither starts a game nor requests physical display, input, USB, or a KMS/DRM lease.
- The exact upper-panel geometry is recorded separately (DSI-1, 1080��1920 physical, 270��). That is not a claim of physical scanout, GPU buffer import, upper-panel rendering, lower touch, or return-to-menu on-device.
- The separate model only accepts a Duo Lite PSP synthetic pair and rejects RetroArch ownership, missing or mismatched panels, and stale sessions. It has no firmware registration, executable launcher selection, production wiring or access to the actual display.

## Developer checks

```sh
bash tools/easypsp-duolite/test-policy.sh
bash tools/easypsp-duolite/verify-source.sh /path/to/pristine-c605-source
```

The policy test needs a C++17 compiler. To repeat it for AArch64, pass a second argument to `test-policy.sh` in the form `--arm` and then the absolute path to the already-verified stock Duo Lite user-space root; it also needs `aarch64-linux-gnu-g++` and `qemu-aarch64`. The second command is a read-only check. The optional source patch applies only to its exact matching checkout.

An independently built ARM64 QA executable can be checked with:

```sh
bash tools/easypsp-duolite/test-qa-launch.sh /path/to/QA/PPSSPPSDL /path/to/stock-rootfs /path/to/private-sdl-libs
```

Use only a verified binary built with the experimental macro. This script runs its two synthetic modes and verifies that ordinary boot, a game argument, an invalid proof invocation, and the firmware helper are refused. It produces local QEMU syscall traces; no benchmark or hardware verification is implied.


## PSP save compatibility before any future engine switch

Keep the `psp` platform, ROM directory and other core selection intact. Preserve the verified `PSP/SAVEDATA` tree, existing per-game options, and the original RetroArch save states. The stock libretro core in the corresponding firmware build is based on PPSSPP v1.20.4, while the optional QA code is EasyPSP/PPSSPP 2.0.1. RetroArch `.state*` or automatic resume files are not directly interchangeable with standalone `.ppst`. This fixture does not attempt conversion or migration, or access any user saves.

Before changing the default, test real two-panel ownership, Adreno/MSM scanout, rotation, touch, save/load, fast-forward/FPS, suspend/resume and display restoration. Keep other platforms and owners unaffected.

New C++ files/patch additions are GPL-2.0-or-later, following the EasyPSP/PPSSPP sources. No external binaries, firmware artifacts, game files, game assets, runtime configurations or secrets are included.

## Mock lifecycle rollback

From this folder, run `c++ -std=c++17 -O2 -Wall -Wextra -Wconversion -Werror test-lifecycle.cpp -o /tmp/easypsp-lifecycle-test` and then `/tmp/easypsp-lifecycle-test` (choose a scratch location with free space). The fake adapter acquires upper, lower, lower touch and frame routing as a pair, rolls back in reverse order at every injected failure, and rejects stale or mixed ownership. It does not implement real leases or driver access and is not connected to the firmware launcher.
