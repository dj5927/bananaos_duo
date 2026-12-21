# EasyCast: held owner and lower-frame channel proof

**Not a launcher, firmware change or home test package.** The source tools
neither install nor run on a handheld. No live DRM or touch device access,
lease creation, owner/FD acquisition, mode/power change, game file or
Adreno operation occurs. Stock Flycast, leases and overlays are unchanged.

## Exact alpha.65 limitation

The [published Duo Lite alpha.65](https://github.com/dj5927/bananaos_duo/tree/4e1a00505dc23f505001aeccf03e8934ed9e9840)
pins [54123092 of BananaLinux](https://github.com/JorreFog/BananaLinux/tree/54123092f4cb8195d01b82ad12c880d35de059d0).
The fixture regenerates only the relevant `ui/src/main.cpp` and
`ui/src/kms.cpp` from those sources and the exact release patch list.

- `runGame` treats existing Dreamcast as the RetroArch route. For a Duo
  with the game panel enabled, `gameScreen=0`. `Display::lease(s)`
  passes that screen's connector, CRTC and primary plane, plus an
  optional overlay if available (and retries with just the three
  essentials). There is no second output in that descriptor. Stock
  firmware hands only that selected display lease to the game; the
  owner keeps the other screen, while unrelated owner FDs stay with it.
- Calling that API again on the lower panel is not a retained-owner
  solution. It tracks **one** `leased` screen, overwrites the first
  record on a second success and doesn't retain the returned lessee ID.
  There is no same-owner two-panel release/reacquire contract. The actual
  upper lease with lower game panel also closes its display after game exit,
  reopens, and blanks before drawing Home. When the stock lease fails, it
  already falls back to giving up the panels; nothing here changes that.
- The legacy EasyCast presenter owns both RG DS displays itself. Its
  [lower VMU CPU route](VMU_DUOLITE.md) proves the lower LCD need not be a
  Vulkan/Adreno image. It still needs actual authority to submit a lower
  frame, which the upper-only game lease doesn't convey. Do not pass a
  primary/master FD, unrelated render or touch FD, or reuse the stock
  preload shim to make the child see more connectors.

## Narrow candidate: keep DP-1 with the trusted owner

The [pinned BOVL API](https://github.com/JorreFog/BananaLinux/blob/54123092f4cb8195d01b82ad12c880d35de059d0/ui/src/bovl.h)
already separates a pixel producer from the presenter and sends touch
coordinates back via a bounded ring. In exact alpha.65's launcher,
`BANANA_COMPANION_OVERLAY` is only set for the NDS companion path, **not**
EasyCast or stock Dreamcast. Reusing this protocol for VMU is a possible new
wiring task, not a feature already in the firmware.

The synthetic cohort uses the real pinned `bovl.c` in two processes and a
new disposable privately scoped shared file. The producer supplies only a
640×480 raster. BOVL v1 quantizes it to RGB565; the consumer expands the
quantized samples into the existing Duo 2× CPU projection at 1280×960. No
XRGB-bit-exact transport across RGB565 is claimed. Three 640×480 slots plus
its header total 1,908,736 bytes. The wire path proves new frame delivery,
no mutation of a claimed slot, one DP-1-native raster and the inverse-mapped
touch round trip. BOVL can still return a frame from an earlier open epoch:
a future consumer must reject mismatched `open_seq`, discard old touch
events when closing/reopening, detach both roles and never reuse the session
file. A transport pass says nothing about DRM master, hardware latency,
mode validity, lease termination, physical visibility or a real game.

## Before launch and after exit

`held_display_contract.h` is a **pure checklist** for observations from the
trusted owner. It accepts only the verified DSI-1 1080×1920 / DP-1 1280×960
route shapes with six distinct, nonzero DRM object IDs. It won't accept a
lower or arbitrary ID in the upper lease, duplicate resource, missing
authorized object proof, new owner generation, unrelated inherited
descriptor, pending flip, or missing lower channel.

The future owner must separately observe the child reaped, **no live
lessee** (PID exit alone isn't enough), frame/touch disconnected with stale
state removed, same owner generation and modes, no pending flip, and both
new Home frames actually observed. `ShapeOnly` is a verdict on the supplied
checklist, never permission to launch. In particular stock alpha.65's
close/reopen can't pass this held-owner contract. A new end-to-end owner
integration and a physical release/restore test are still required.

## Reproduce

```sh
sh tools/easycast-duolite/test-held-display.sh --synthetic-only /path/to/pinned/BananaLinux
```

Use a Git checkout with the pinned alpha.65 ancestor and C/C++ compilers.
The test executes the exact `Display::lease` body against one ordinary
mock descriptor function, with deterministic plane IDs, not a device.
x86-64 also does a real fork/exec to verify only the designated synthetic
lease pipe survives, not the owner or an unrelated pipe. Cortex-A73-targeted
ARM64 under QEMU verifies objects, descriptor flags and the real BOVL
forked protocol; nested foreign exec is not used there. No generated code,
archive, ROM, kernel module, firmware or runtime artifacts are published.
