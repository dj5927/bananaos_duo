# Duo Lite F-menu return trial

Source-only trial, off by default. It addresses a transient upper image that
matches the **BananaOS F-key in-game menu**, seen only when it was opened during
the game, and the associated lower-panel flicker. This does not change the
RetroArch quick menu or any input, save, state-slot, or power settings.

The native RetroArch KMS path restores the original framebuffer ID at shutdown.
Previously the OS F menu painted into the ordinary Home framebuffers while the
game's top plane was paused. If one of those IDs was restored, its contents
could instead be the old F menu. The trial allocates separate F menu buffers and
keeps the lower panel active until the next Home frame if the old lease is gone,
all outstanding flips are drained, and the last game was cleanly reaped.
Unqualified paths retain the old recovery route. The prototype won't forcibly
revoke a lease or suppress logs to hide a bad handoff.

Only in a separately built **trial image**, create the empty file
/run/banana/duo-fmenu-return-trial before launching a game to opt in. Remove it
to disable; reboot also clears it. Compare the same stock RetroArch game with
(A) no F, (B) open F, close it, continue playing, then quit, and (C) quit straight
from F. Keep brightness and dim timing unchanged and check both panels.
Qualifying exits log "F menu return: lower panel kept scanning". Check a native
game as a negative control. A failure logs the reason and uses the old recovery.

After make prepare, run sh tests/test-fmenu-return.sh. The mock reproduces the
legacy shared-buffer alias, then checks dedicated F frames, the ordinary
no-F route, top-only fallback, and kernel handoff checks. Host and ARM/QEMU
mocks do not substitute for hardware measurements.
