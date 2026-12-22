# EasyCast 0.3.3 upper-lease architecture: isolated lower VMU transport

This is a default-off source candidate only. No EasyCast executable is
installed, no UI or launch rule is changed, and no Mali module, DRM device,
BIOS, ROM, save, or game profile is accessed. It cannot start a game.
The old RG DS r3 installer/artifact and marker are not accepted as Duo support.

[Official EasyCast v0.3.3 GPL asset](https://github.com/artmanul7/easycast/releases/tag/v0.3.3)
SHA-256 `290194a5c07080b0c96b101b475ab784a2c816af8a51381142ad9b54fb2e24ee`.
On that pinned tree, the patch leaves the publisher used by the original
display path unchanged. A Linux standalone-only compile flag adds a tee in
the real `push_vmu_screen` callback. That tee is inert until a qualified
renderer explicitly arms it with the directory FD and owner-appointed
session identifier. There is intentionally no arm or publish call in any
shipped presenter, launcher or firmware entry.

The tee decodes A1 only, reverses bottom-first guest row storage once,
and maps black = 1. The guest callback only copies a bounded in-process
buffer; it never performs file I/O. The future upper presenter can pass
the latest frame to BananaUI via an owner-scoped, collision-resistant
temporary file and same-directory rename, no more than the existing
20 Hz reader cadence. BananaUI keeps DP-1, lower touch and Home. The
writer rejects pre-existing outputs on arm and leaves removal to the owner.
The old UI reader already validates exactly 1537 bytes; no reader changes
are needed for this candidate packet format.

Host UBSan and AArch64 QEMU (actual published alpha.2 glibc) both run the
exact upstream Maple decode -> SetImage -> patched OSD callback -> atomic
file publication -> exact prepared alpha.2 `Settings::easyVmuUpdate` body.
The fixture covers asymmetric polarity/row order, default off, A2 and B1
isolation, owner target collision refusal, no I/O on the guest callback,
unchanged-frame coalescing, UI poll throttling and disarm. It is not a
complete standalone build, live game VMU, lower touch, or display proof.

Next Trust Boundary: only a proven Adreno DSI-1-only presenter may arm
the writer. It must receive the lease, the trusted directory and the token
through the same existing display-owner session instead of opening card0,
guessing identity from environment or granting lower DRM access. In the
first actual test: qualify upper scanout/rotation/fence/return; keep lower
VMU and Home in BananaUI; then qualify LCD/touch/pad/audio using homebrew
and a separate disposable config/data path. Continue to preserve stock
Flycast while EasyCast gameplay is still unavailable.
