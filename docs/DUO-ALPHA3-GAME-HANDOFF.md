# Duo Lite game start and return, deliberately not an FPS claim

The shipped RetroArch 1.22.2 KMS path saves the current CRTC's **framebuffer ID**
before the game, then restores that ID before destroying its GBM framebuffer.
Without F it can briefly show the genuinely old highlighted game preview. On
the old shared-buffer F path that same ID can have been painted over with the
previous Quick Settings overlay. Neither is the final fresh HOME/library frame.

`0020-duolite-verified-game-display-handoff.patch` and RetroArch package patch
`0012-duolite-final-lease-frame.patch` are a paired source candidate. Start
won't lease a display with pending ordinary or independent menu flips; it waits
up to 250 ms after a normal paired start, or defers cleanly on an undrained
handoff. It doesn't write into an outstanding framebuffer or seize a lease.
On the exact Duo DSI-1/rotated upper and DP-1 lower single-top lease, the retained
return is enabled for supported RetroArch routes by default, and can be disabled
from **Game display handoff**. It is not applied to unleased fullscreen,
unconfirmed/disappeared devices, stand-alone emulators, or another board.

On final process exit only (never a mode switch/reinit), a RetroArch renderer
with an exact live lease and confirmed current framebuffer retains that frame
using the kernel's CLOSEFB contract, then transfers its typed ID on the private
per-launch socket. An already visible F shadow can be preserved without
attempting to close another owner's framebuffer. The parent waits for process
and lease release, checks that the exact framebuffer is still on the original
upper CRTC and is not either old menu buffer, and only then submits a fresh
paired menu generation without resetting the lower. The old pregame preview,
an older F shadow that is not current, and unrelated CRTC/frame acknowledgments
are never treated as the new frame. A current legitimate same-title game-info
preview may reappear normally after the two new flip completions. On bad receipt,
kernel close-unsupported/failure, inconsistent lease, partial or missing return
flip, or emulator crash, the prior safe reopen/reset fallback remains in use.
The video branch does not skip the game’s save or quit path.

Evidence in source review: AArch64 actual RetroArch process-entry/KMS compile
and link-symbol proof, host and AArch64 production Display mocks with distinct
prelaunch/game/F/new-frame IDs and wrong/duplicate/stale callbacks. Controlled
renderer logic tests include normal quit, reinit, invalid or pending lease,
old preview, current F ownership, CLOSEFB failure, receipt peer loss, and
retained guest. No physical DRM or game/driver behavior has been measured yet.
On the trial device compare no-F quit, F open-close then quit, direct quit from
F, start, relaunch and failure/recovery for matched RetroArch native and
BananaFront/noneligible cases. Capture both panels, confirm no transient old
preview or F image, and compare the final expected correct game-info preview.
