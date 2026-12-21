# Duo Lite: Dreamcast cutover (not enabled)

Goal: **one Dreamcast runtime, EasyCast only, after physical acceptance**.
Until then, keep shipped Flycast and the existing menu/launch path. This
folder installs nothing and never changes firmware or user data.

## Frozen baseline

The alpha.65 image's `[dreamcast]` entry launches
`/usr/libexec/banana/run-retroarch flycast %ROM%`. The wrapper delegates to
`run-retroarch-duolite` with the installed `flycast_libretro.so` (unless the
user overrode the core). Keep the Dreamcast platform name, `dreamcast` folder,
extensions `chd gdi cdi cue m3u`, visibility and performance profile.
In the source, the focused cutover touchpoints are:

- `overlay/buildroot/board/duolite/systems-extra.conf`: replace the Dreamcast
  launch command in the same entry, never add a second Dreamcast tile.
- `overlay/buildroot/configs/banana_duolite_defconfig`: remove only
  `BR2_PACKAGE_LIBRETRO_FLYCAST=y` after packaging and testing the working
  EasyCast launcher/runtime. The current Flycast recipe installs
  `/usr/lib/libretro/flycast_libretro.so`.
- `overlay/tools/duolite/check-image.py`: replace the Flycast core assertion and
  Dreamcast route expectation, then run the final offline audit below. Keep
  shared RetroArch, `run-retroarch`, `run-retroarch-duolite` and unrelated
  cores. Preserve source provenance/third-party notices for components still
  used or shipped; do not copy the RG DS Mali wrapper onto the Duo.

Proposed final names for image checks: `/usr/libexec/banana/run-easycast-duolite`
invokes `/usr/libexec/banana/easycast-duolite` and returns its own result.
No automatic fallback to Flycast in the final image. Test builds may still
retain Flycast temporarily; they are not final images.

## Preserve and assess the data

| Item | Current default layout and what can carry over |
| --- | --- |
| Game files | Keep `/data/roms/dreamcast` and original filenames, subdirectories, track files and M3U order. Validate format parity in the launcher; don't fetch or ship ROMs. |
| BIOS and Flash | The pinned libretro core adds `dc/` to the effective RetroArch system directory (`/data/bios/dc` by default). EasyCast already lists `/data/bios/dc` as a BIOS search path. Never package user BIOS, move/delete the directory, or expose it as an interchangeable writable EasyCast data directory. The first test should use legal homebrew and sanitized copies; keep writable DC flash/config and NVRAM isolated for rollback. |
| Shared VMU | Flycast uses `/data/bios/dc/vmu_save_<port>.bin` in shared mode; standalone uses the same filename in its writable data/settings hierarchy. Both source trees read raw 128 KiB VMUs, so shared VMUs are promising copy candidates, not proven migrations. Read only from backup, write a nonconflicting copy at the standalone destination, and verify actual in-game save/load. Do not symlink; the VMU loader can remove an old readable file after writing it at a new default location. |
| Per-game VMU | Flycast looks for `<serial>.<port>.bin` then old `<ROM basename>.<port>.bin` under the effective RetroArch save directory (`/data/saves` by default); standalone's per-game mode handles **A1 only** with `<serial>_vmu_save_A1.bin`. Preserve every card and report exact matches, conflicts, old basenames, and non-A1 cards separately. Don't mix shared and per-game cards, bulk-rename from guessed serials, or claim that multi-port saves were moved. |
| Quick/automatic saves | Keep all of `/data/states` and its state thumbnails. Both codebases declare core serializer V59, but RetroArch wraps core serialization independently while standalone writes its own header/PNG/RZip envelope and naming scheme. No automatic restore or conversion; use regular in-game VMU saves for the first migration. |
| Settings and inputs | Keep `/data/retroarch`, `/data/home/.config/retroarch`, `/data/banana/settings.conf`, and screenshots. RetroArch configs, per-game/core overrides, controller mappings and hotkeys are not EasyCast's INI. Don't copy them wholesale into `emu.cfg`; port only explicitly mapped display, VMU, controls and menu settings. Do not clear a downloaded user core or override while switching the firmware route. |

These are defaults, not an inventory of a user's storage. Before migrating
anything, record the actual effective RetroArch configuration and VMU mode,
which may specify alternative paths. Start with a backup of the named data
and profiles, use cloned cards and a distinct EasyCast XDG config/data home
for the trial, and never overwrite an existing EasyCast VMU. The first rollback
keeps existing RetroArch files byte-identical and preserves the trial's new
EasyCast saves separately. Do not promise that progress made during a trial
will automatically appear again in Flycast.

Source references:
[pinned Flycast build](https://github.com/flyinghead/flycast/tree/7adbf3caef251b153e348df3f469a0f35878339d),
[RetroArch directory selection](https://github.com/flyinghead/flycast/blob/7adbf3caef251b153e348df3f469a0f35878339d/shell/libretro/libretro.cpp),
[Flycast VMU paths](https://github.com/flyinghead/flycast/blob/7adbf3caef251b153e348df3f469a0f35878339d/shell/libretro/oslib.cpp),
and [official EasyCast v0.3.3 GPL release](https://github.com/artmanul7/easycast/releases/tag/v0.3.3)
(archive SHA-256 `290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee`;
`source/core/oslib/oslib.cpp`, `source/core/hw/maple/maple_devs.cpp`,
`source/core/nullDC.cpp`, `source/core/linux-dist/main.cpp`,
`bananaos/runtime/defaults/emu.cfg`).

## Acceptance sequence (not a launchable test bundle)

1. Keep alpha.65 as the recovery baseline. Make the first candidate a split
   private test against the same boot geometry and independent data, with
   fingerprinted build, ROM-free Adreno two-panel scanout and release/restore
   proof before an EasyCast game test. Verify top rotation once, lower VMU,
   no connector left occupied, no kernel-driver swap, and full Home recovery.
2. For physical gameplay, verify the exact kernel and EasyCast executable,
   each advertised format including multi-disc M3U, actual launch from
   Dreamcast, top rotation, lower VMU LCD/touch, audio and usable pacing.
   Exercise F menu/shortcuts, exit/Home, repeated launches, and suspend/resume.
3. Use copied test VMUs: load an existing normal save, make a different save,
   restart and actually load it, then verify originals unchanged. Include
   shared and per-game A1, with multi-port unsupported until proven; do not
   count a matching file size or save icon alone as a successful import.
4. Only after hardware and saves pass, build an exclusive candidate. Check
   that the packaged loader and AArch64 binary exist with the one Dreamcast
   entry, old Flycast core/route absent, unrelated core discovery/launch
   unchanged, and rollback can boot the old slot with its saves intact.
   Review the image and reproduction results separately before any OTA writes.

Use `python3 audit_cutover.py legacy /path/to/frozen/rootfs.squashfs` to
audit the current edition and `candidate` for the **future** final layout.
Those checks inspect a local image only; a PASS is package evidence, never
hardware acceptance or deployment authorization.

### Active route qualification (source-only)

Before format negotiation, the borrowed KMS descriptor must report a connected, active
DSI-1 on the caller's top CRTC (1080x1920 physical) and DP-1 on its bottom CRTC
(1280x960). Connector IDs are enumerated; encoder masks use the resource table
index, not the numeric CRTC ID. A possible route or matching sysfs mode alone is
not proof of the active assignment. Disconnected, swapped, blanked and ambiguous
routes fail closed. The check uses current connector state without forced probing,
modesetting, leasing, or DRM-master changes. This diagnostic snapshot does not
reserve the route or prove real import, scanout, frame pacing or VMU rendering.
