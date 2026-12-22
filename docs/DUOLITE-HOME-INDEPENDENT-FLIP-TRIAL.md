# Duo Lite independent Home presentation trial
This source-only change is off by default. There is no new release or
firmware update. In a future dedicated tester build, set
BANANA_DUO_HOME_INDEPENDENT_FLIP=1 in banana-ui's environment to enable.
It only applies to Duo HOME after normal boot/UI confirmation; Library,
settings, first boot, RG DS, and running games retain paired presentation.
Unset the variable and restart the menu to restore the ordinary paired path.

Each CRTC can queue at most one ordinary vblank event flip, using its own
two framebuffers and completion ticket. The lower LCD stays on; if its
previous flip is still pending, it keeps that frame and merges skipped
damage for the latest canvas instead of blocking upper presentation.
No tearlines are requested. A rejected flip drains accepted events before
fallback; missing/stale events must never free a pending scanout buffer or
authorize a modeset. Changes to display ownership, gamma, blanking, restore
and shutdown keep drained handoff semantics.

An offline native and Cortex-A73/QEMU comparison on published alpha.2 source
covered separate events and buffer ownership. In a deliberately delayed lower
mock, upper maximum gap fell from 34 ms to 18 ms and both variants queued the
same lower frame count. In the normal mock it gave no frame-count increase.
This does not measure Duo hardware performance. Real driver overlapping
flips, sleep/resume, colors, physical touch and repeated game exits are
unverified; do not enable automatically.

From prepared source, the test files are
ui/tests/home-independent-scheduler-test.cpp and
ui/tests/home-independent-kms-test.cpp. Compile the former against ui/src;
compile the latter with ui/src/kms.cpp and ui/src/colors.cpp and libdrm.
