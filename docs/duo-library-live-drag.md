# Duo Lite library touch parity trial

Only the native Rnds game strip and JSON-theme game lists adopt RG DS v0.8.0.38 live-drag behavior. The Home UI, Cart theme, D-pad repeat timings, motion speed, and display timing are unchanged.

- Rnds moves one game per 56 logical pixels of horizontally dominant motion while the touch is held. Releasing after a drag does not open anything or advance again. The existing list wrap, rail, taps, and B continue to work.
- JSON themes with active game lists follow the finger only after it exceeds the normal 24px tap threshold in an allowed direction. Edge lists stay within their content; center lists settle on an item on release. Only menus which already render such lists are affected.
- Host test renders the stock Rnds layout and synthetic JSON center/edge lists through the real software backend at both 640×480 and Duo's 1280×960. It tests in-gesture rendered pixel changes, normal row taps/B, cancellation, direction and thresholds, matching duplicate-free release, and list endpoints.

From the fork root run `make prepare`, then `bash tests/test-duo-library-drag.sh`. The link uses the host C++ compiler, FreeType and zlib.
Physical touch/scroll latency and visual pacing on Duo Lite are not yet verified. Keep separate from gameplay or default theme changes until the test is performed on the device.
