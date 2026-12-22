# Duo Lite: combined HOME and F-menu display trial

This is a source-only candidate for the exact post-alpha.2 wrapper
`f09f6aa6c810e16dc5948f2b5d890ceae694850a`. It combines the independent HOME
review `492f88454e1ca3d768deb2181f7255e3c7206c5e` and the isolated F-menu review
`566fee82f98f4e4d1a6f688b8d1901466165d604` with an explicit shared KMS hand-off.
Install the **single** combined patch as `patches/0011-duolite-home-fmenu-integrated-trial.patch`
on that base. Do not stack it on either individual 0011 patch.
The original alpha.2 artifact is unchanged.

Both gates remain off by default. An authorized tester can set
`BANANA_DUO_HOME_INDEPENDENT_FLIP=1` in the UI process environment to try only
independent HOME, or create the volatile `/run/banana/duo-fmenu-return-trial`
marker to try only the isolated RetroArch F menu. Removing the marker and
restarting the UI without the variable returns to the ordinary path. Testing
all four gate combinations is recommended. No games or user data are changed.

The independent lanes are only used for the initial confirmed Duo HOME.
They never enter the leased game, F-menu, or first post-game render. All
accepted HOME tickets must settle before a game can acquire a lease. A
retained F return additionally requires a reaped, clean child, disappearance
of its old lease from the kernel roster, and the original master. Both fresh
ordinary scanouts must be accepted and their callbacks drained before dropping
the isolated F buffers and making independent HOME eligible again. If either
fresh flip is rejected or fails to complete, there is no per-panel modeset
fallback next to an outstanding return flip and the launcher uses stock KMS
reopen/repaint. The old fd is closed before unmapping possibly active buffers
on an abandoned return. The F fallback may still use a top-only modeset while
showing the overlay itself, when no other paired event is pending.

Host/A73 driver-boundary tests cover separate lanes, paired-to-independent
transitions, wrong/stale events, delay, failed modeset prerequisites, successful
lease, F only in isolated top buffers, successfully retaining the lower, and
rejected first return without unsafe buffer reuse. These imply no physical
performance or flicker result. First physical pass must check game without F,
F open/resume/reopen/quit, repeated game transitions, touch, and suspend/resume;
compare four enablement combinations with a matching lower screen held on.

Source/host reproduction (Debian `g++`, `pkg-config`, `libdrm-dev`):
```sh
make prepare
src=build/source/ui
dir=$(mktemp -d)
c++ -O2 -std=c++17 -I"$src/src" "$src/tests/home-independent-scheduler-test.cpp" -o "$dir/scheduler"
"$dir/scheduler"
for test in home-independent-kms-test duolite-fmenu-return-test duolite-home-fmenu-combined-test; do
    c++ -O2 -std=c++17 -I"$src/src" $(pkg-config --cflags libdrm) \
        "$src/tests/$test.cpp" "$src/src/kms.cpp" "$src/src/colors.cpp" \
        $(pkg-config --libs libdrm) -o "$dir/$test"
    "$dir/$test"
done
```
