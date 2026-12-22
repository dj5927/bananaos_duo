# Duo Lite Alpha.3: guarded menu latency measurement
Source-only diagnostic for the pinned safe candidate 2cabe0cdd7d4c7372960a8542e97284b9feccabb.
Do not distribute this as a performance fix. No traces are enabled by the image or settings defaults.

## What is covered
- `BANANA_DUO_HOME_INDEPENDENT_FLIP=1` already opts into separate submission ownership for HOME
  only, after its first boot framebuffer was confirmed and only with separate Duo CRTCs and no
  lease or retained F return. The ROM library list stays paired; the old dirty-copy optimization
  applies to HOME and LIBRARY separately. One UI thread still composes and dispatches both.
- `/run/banana/duo-fmenu-return-trial` already opts into distinct retained F buffers for qualifying
  RetroArch top leases. The original lens shows only while the game is paused. Only after the
  child is reaped cleanly, its old lease is gone, and **both** new HOME flips have completed can
  the old F buffers be freed and independent HOME eligible. Failure uses the stock reopen path.
- The existing ALSA non-blocking recovery fix avoids repeated suspend retry in favor of a bounded
  prepare attempt; it does not measure or change amplifier/DSP start time. Menu prewarm already
  requires `BANANA_DUOLITE_MENU_AUDIO_PRIME=1`, queues **silent** output after a verified game
  return/setup or true menu resume signal, and drops an unused warm stream after 1.2 s.
  Ordinary idle backlight undim has no resume signal, and this diagnostic does not mask or fix it.

## Opt-in data
On a dedicated test SD only, with access explicitly approved, create the volatile
`/run/banana/duo-menu-latency-trial` file before starting the normal UI session;
bananad checks it on each ordinary undim. Disable by removing it and returning to a
regular UI launch. Reboot naturally clears the marker. Do not change signed boot images,
write audio mixer/ASoC controls, persist device routes, or cue the device during a game.
Use the separate pre-existing flags/marker only for their respective treatment arms.

Logs: `duo-flip` is **per CRTC** DRM event intervals for the accepted view (paired HOME,
independent HOME, paired LIBRARY). 120 valid gaps per report, per lane, up to 24 reports per
session. Counts and percentile upper bounds come from the kernel event timestamps; gaps
≥100 ms are treated as breaks instead of silently counting idle as dropped frames. Non-increasing
timestamps, invalid events and transitions reset the sample. A paired callback without CRTC identity
is explicitly not attributed to a lane. These are observed page-flip intervals, not panel photons,
not old aggregate `BANANA_FRAME_STATS` submission attempts, and not one-source FPS.
`duo-latency` logs game return, actual suspend resume, ordinary backlight undim, and whether the
F-menu paired return was confirmed. ALSA reports cue queue-to-first-accepted-write separately; log
clock is CLOCK_MONOTONIC for alignment and never substituted for actual speaker latency.

## Decision and acceptance
- On the same physical device/SD/catalog and unchanged refresh settings, record alternating
  off/on runs for HOME and ROM LIBRARY separately, 3 × 15-second sequences of identical sustained
  D-pad input, lower panel held on, and one phone high-speed capture with both panels and input.
  Compare top and bottom collection independently, sample counts, p95 and ≥25 ms intervals; a
  change from paired to independent does not imply a better ROM list. Flag visibly long gaps
  beyond the reporting window separately and keep all fallback/failed-set diagnostics.
- F test all four HOME/F flag combinations: game without F, F open/close/reopen, direct F Quit,
  emulator exit after F was closed, terminate, suspend/menu resume, subsequent launch, touch
  and screen-color settings. Under a matching camera compare if either panel shows a stale frame,
  loses ownership or goes black. A clean paired-return log alone does not prove zero flicker.
- Audio split true sleep, ordinary dim-only wake, game quit with and without F, headphone and
  speaker routes; same clip and volume. At least 10 attempts per treatment, alternate prime
  off/on on the same route. Use camera/mic or button+audio capture (do not expose input logs from
  personal entry screens). If the ALSA write is prompt and recorded acoustic onset remains late,
  isolate codec/amp routing next. If only warm PCM helps and game/standby/route checks pass,
  consider a targeted prewarm pilot, not always-on silence. Ordinary dim is measured independently
  before changing it; the first key that undims may race the UI, so simply notifying the latter
  cannot guarantee prewarm before that same cue.

Host/source smoke:
```sh
make prepare
c++ -std=c++17 -O2 -Ibuild/source/ui/src \
  build/source/ui/tests/duo-display-trace-test.cpp -o /tmp/duo-display-trace-test
/tmp/duo-display-trace-test
```
Re-run the existing separate-lane, F handoff and combined-display host/A73 mock test cases.
Neither those tests nor QEMU with a mocked ALSA sink demonstrate physical behavior.
