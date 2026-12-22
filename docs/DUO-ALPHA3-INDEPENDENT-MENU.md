# Duo Lite: independent Home and game-list updates
For the exact Duo DSI-1 top at 270° and DP-1 lower panel, with different CRTCs, original DRM master
and no active or returning lease, Home and the game list may advance a ready lane without waiting
for the other to confirm its own frame. There is still one render thread; this does not skip a canvas
redraw, put gameplay on a new compositor, or promise panel FPS. Startup, Settings, other views,
unsupported layouts and the separately paired first return from a game retain the established guard.

The **Independent menu displays** option defaults on only for the verified Duo topology and can be
turned off on the next frame with no restart; `BANANA_DUO_HOME_INDEPENDENT_FLIP=0` is the equivalent
administrator fallback for a diagnosis session. A rejected or timed-out transfer still defers safely.
On an accepted independent page-flip completion, only the actual freed lane breaks the idle
throttle; a wrong/stale callback cannot clear it. The timing trial distinguishes Home/list paired
and independent reports. Neither diagnostic marker nor audio routing enables these frames.

Host/AArch64 controlled driver tests cover ambiguous/unsupported profile, valid per-lane completion,
wrong-CRTC and stale sequence, safe drain/lease, paired first-frame return, aborted release, and
separate library interval sampling. Test on a real Duo in both Home and game list with `On/Off`, the
same game catalog, repetitions, and lower mode, then exit to the menu both with and without F.
