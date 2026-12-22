# Duo Lite EasyRPG source-built pilot
This adds an **opt-in lab build**, not a firmware release or a declaration that
hardware works. The normal Duo defconfig is unchanged. The Add-ons/other
systems EasyRPG shelf and its existing standalone settings appear only after
the fresh lab image has packaged both ARM64 artifacts and the three notices.
The real launch refuses to display without the menu's inherited lease and
control FIFO. No RG DS runtime, Mali driver, game, RTP, or SoundFont is copied.

## Reproduction
1. Prepare the exact wrapper with its pinned submodules: `make prepare`.
2. Use a **new Buildroot output directory for the pilot**. Run the prepared
   Buildroot's `banana_duolite_defconfig` and enable
   `BR2_PACKAGE_DUO_EASYRPG_PLAYER=y` under **Banana**. Retain the toolchain and board pins. Run
   `olddefconfig`, then confirm the option remains selected. An ordinary build
   should not reuse a pilot output directory.
3. Build `duo-easyrpg-player` first; player selection brings in the private SDL2
   and liblcf plus source-built Buildroot dependencies. Then build the full
   lab image and run `legal-info`, package/image verifier, and the tests.
   `python3 -B build/source/tools/duolite/test-easyrpg-pilot.py` exercises the
   actual shell entry point, emitted shelf and actual shared settings policy
   against scratch fixtures; this is not a fake claimed physical lease.
4. In Cortex-A72/ARMv8.0 QEMU against the exact image root, run both pinned
   [official TestGames](https://github.com/EasyRPG/TestGame/tree/4bbedb73492c80b79d8290e0b06ea86875b0bdc8)
   with dummy video/audio and the lab image's private SDL, count presents,
   pause/resume and quit over the real FIFO. Do not package TestGame files.
5. **Then require real Duo Lite**: top DSI-1 upright and lower DP-1 held;
   confirm a real 2000 and 2003 game, physical control, overlay/menu touch,
   scaling/encoding, PCM and MIDI audio, suspend/resume if offered, and clean
   Home/KMS restoration. A compiled SDL KMS backend and an emulated dummy
   renderer do not establish real GPU scanout or sound.

## Pinned corresponding source and notices
- [EasyRPG Player 409a0bf](https://github.com/EasyRPG/Player/tree/409a0bff37f0049f93286ee2019d851301eb7506), GPL-3.0-or-later. The four exact
  source patches are carried in the prepared tree at
  `buildroot/patches/easyrpg-player`. The runtime contains `PLAYER-COPYING`.
- [liblcf 016847f](https://github.com/EasyRPG/liblcf/tree/016847fb32496c167eba6b2494e7f7867c87b339), MIT, is source-built and linked statically; its
  notice is installed as `LIBLCF-COPYING`.
- [SDL2 release-2.32.10](https://github.com/libsdl-org/SDL/tree/release-2.32.10), Zlib; exact `system/rpg/patches/sdl2-native-drm-lease.patch`
  is applied only to its private package. Its notice is installed as
  `SDL2-LICENSE.txt`. No replacement of the system SDL or PortMaster SDL.
- Package-specific source/license hashes are in each Buildroot recipe. The
  selected Buildroot tree supplies and pins the dependent libraries (ICU,
  libinih, Expat, Font/ALSA/MIDI codecs etc.) and collects their license texts
  and corresponding source. Keep **both** the prepared tree containing exact
  scripts/patches and Buildroot `legal-info` with any distributed lab binary.
  Do not substitute a bare binary ZIP or only link to third-party websites.
- Source-family proof used the exact patched engine/liblcf and baseline private
  SDL in QEMU. Its dependency versions may differ from this Buildroot package's
  closure. Repeat the functional tests against an actual built lab image.

## Rollback and failure behavior
The package is disabled by default. A disabled image assembly prunes only its
own stale private runtime, notices and marker from the staged root; it never
touches `/data`, user saves/settings, BIOS/RTP files or the global SDL.
A lab device can simply boot its previously known-good firmware/slot. Missing
package bytes/notes, bad architecture, unqualified board and stale runtime fail
image registration; missing lease or FIFO fails before the engine launches.

## Compact menu trial
The Kyuhachi-style pause/settings shell applies only to EasyRPG in the Duo
Lite trial: the launcher must have both verified image receipts, the exact
upper-screen lease and private FIFO, and a separately provided temporary
trial marker. Normal boot creates no runtime opt-in marker. It does not
alter the game's own menus or saves; other engines retain their own menus.
The native patch recognizes explicit PAUSE/RESUME only in this trial,
retains the existing commands, and avoids a stale RESUME after RESET/QUIT.

Cloud review combines the verified standalone Buildroot base with a bounded
rebuild of the two affected ARM Player objects and the combined ARM UI
regression, not a cold combined firmware build or a physical device test.
Require a fresh combined package/image plus legal-info and real Duo display,
touch, control and Home/exit restoration checks before sharing a trial image.
