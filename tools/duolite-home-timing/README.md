# Duo Lite: distinguish copy cost from flip wait

Source-only diagnostic layered on the [off-by-default partial damage experiment](https://github.com/dj5927/bananaos_duo/commit/a72c219c72e51b7265dbe4b2e0a11f680f0b97f5).
On a future authorized build, set `BANANA_DUOLITE_HOME_TRACE=1` for its UI
process to opt in. Compare `BANANA_DUOLITE_HOME_DAMAGE=0` and `=1` on the same
scene. When tracing is absent, the stock libdrm v2 callback and no-clock path
remain. Trace is only enabled for Duo's DSI-1 upper / DP-1 lower with top 270°
and the original display master check succeeding. It records Home/library
frames with settings closed. No extra polling, sleep, device access, lease,
kernel modes, scanout or queue changes. Nothing is installed by this branch.

The UI's `home-timing` stderr summaries use its existing write channel, up to
one rollup per two seconds when ordinary UI work or events occur (and a final
partial rollup on normal teardown):

- `copy_*_us` is CPU-side time inside the software scanout copy. `pixels`
  is the physical output words that copy wrote, not the canvas area; divide
  by `copy_n` for words per copy.
- `submit_mean_us` is elapsed time of the original nonblocking flip ioctl
  call plus measurement overhead. It is separate from copying.
- `dispatch_*_us` is successful queue-return to callback delivery **on the
  same userspace monotonic clock**. It includes any additional thread,
  libdrm and dispatch delay; this is not the exact hardware refresh time.
- `pair_wait_*_us` is end of both submissions to delivery of the last
  callback when both panels submitted in that frame. The
  `*_dispatched_last` counters are event dispatch order, not physical vsync
  order. Single-panel frames are counted apart.
- `outstanding` means at least one opposite event is still pending at an
  existing logging opportunity; a hard stall does not start a new log
  timer. `ambiguous` means a wait sample was refused. Unknown CRTC, event
  mismatch, or a reset/restore/blank/failure/lease with uncertain ownership
  retires measurement for the current DRM fd. An ordinary reopen is needed
  before trusting a fresh sample. This never clears the presenter's own
  counter or affects the original decrement or buffer lifetime.

## Reproducible comparison

`sh tools/duolite-home-timing/test-home-timing.sh --synthetic-only /path/to/pinned/BananaLinux`
runs two separately compiled presenters: the exact uninstrumented
[alpha.65 source](https://github.com/dj5927/bananaos_duo/tree/4e1a00505dc23f505001aeccf03e8934ed9e9840)
(with the matching first 12 patch inputs), and this opt-in branch. Both are
built from [upstream 54123092](https://github.com/JorreFog/BananaLinux/tree/54123092f4cb8195d01b82ad12c880d35de059d0).
The tests send synthetic KMS event bytes through a pipe to the actual linked
libdrm decoder. The stock and instrumented presenters both refuse a new
present until both previously submitted events reach that waiting frame. In
the scripted trace, either callback can be delayed, but pair wait stays
8.100 ms in both copy modes; the scripted clock timings are injected test
values, not performance measurements.

Separately a real-clock, synthetic-canvas run of 36 frames per mode on x86-64
measured mean **upper CPU copy** 2,525 µs with full rendering vs 110 µs with
partial rendering, and 2,073,600 vs 108,900 physical pixels per copy for the
tested 430×200 rectangle. Exact uninstrumented alpha.65 averaged 2,446 µs
for the entire userspace present in that same fixture. These are local host RAM
results under mock flips, not Duo Lite timings and not a frame rate claim.
Cortex-A73-targeted ARM64 under QEMU reproduced the counts and event schedule
using the libdrm from the unchanged alpha.65 root filesystem. No physical KMS,
cached/dumb memory, controller, display or GPU was accessed. The existing
2,560-case pixel/ownership regression and front-end syntax checks also passed.

On the actual device, combine paired summaries and the existing
`BANANA_FRAME_STATS` in one controlled same-list A/B. If copying drops but
pair wait stays consistently high, further work is around the barrier, not a
second copy tweak. Removing it separately needs causally associated CRTC
events, buffer retirement and preserved resume/lease transitions; this
observer intentionally does not attempt any of those.
