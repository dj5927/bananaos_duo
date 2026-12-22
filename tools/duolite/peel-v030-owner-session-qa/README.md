# Peel 3DS 0.3.0 Duo: opt-in no-ROM owner session fixture

Standalone diagnostic for the [canonical 0.3.0 input review](https://github.com/dj5927/bananaos_duo/commit/fb08c4545730f49289c788098bdce9d99ef85c0e).
No launcher entry, default profile, firmware, game, app binary, source archive,
KMS/DRM, display master, evdev, remote socket or save file is touched.
It does not run the Peel frontend/Core. It validates the next owner-session
entry shape with a synthetic pattern and real interprocess channels.

The entry is disabled unless `PEEL_DUO_OWNER_PATTERN_QA=1`, requires
`--no-rom-pattern` and one of three fixed scenarios, and never treats input
as a file name. The parent creates a three-slot shared pair and two private
close-on-exec pipes, starts one child, and keeps the copied display pair and
touch state. The child writes one asymmetric canonical pair (400×240 top,
320×240 bottom); the parent checks corner colors and a shared generation.
No DRM or game FD exists on either side. A normalized lower press is
acknowledged, while top input is rejected. The result records only a
simulated lower touch release in the owner, not observed physical input.

```sh
sh test.sh
CROSS_CC=/absolute/aarch64-buildroot-linux-gnu-gcc \
  QEMU_ARM64=/absolute/qemu-aarch64 sh test.sh
```

Verified on x86-64 host UBSan and Cortex-A73 AArch64 QEMU: normal release
ack + child exit, peer fd disconnection while pressed, actual child stop
then bounded kill/reap and touch release, frame-pair isolation inherited
from the frame-pair protocol, opt-in off and ROM-argument refusal. A guest
ROM-refusal trace has no `openat` or `ioctl`. It is triple-buffered
(three shared slots); default host/ARM runs test actual `fork`, shared
mapping, control channel, `waitpid` and owned cleanup, not a substituted
compositor or fake exit.

## Boundary for the next integration

Provide a new explicit dormant BananaUI owner-session test action, not a
change in generic no-lease behavior. For approved hardware QA, BananaUI
retains both DSI-1 and DP-1 DRM/event ownership and places the synthetic
logical frame pair in its existing two presentation canvases, with only
the upper scanout's existing rotation. No live Qt/Wayland compositor,
child DRM, card master fallback or emulation. Convert the scope's
wait/cancel path to a separate UI state and keep normal Home/boot intact.
Only the foreground owner can decide when the lower game region takes
input; on disconnect it emits release/reset before returning to Home.
On a normal exit test both displays, lower-only touch and Home; on forced
exit ensure the exact child is reaped before retiring shared state or
redrawing. The current in-memory fixture proves no hardware behavior
and is not ready for publication as a package/OTA.
