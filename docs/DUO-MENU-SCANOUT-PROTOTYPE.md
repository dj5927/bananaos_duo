# Duo Lite menu scanout experiment

Local prototype only: keep the two native modes, clock policy, existing
per-panel double buffers, and existing page-flip scheduling. Do not install
as a validated firmware update yet.

The 270-degree top panel previously reconstructed an entire 1080×1920 native
buffer when any logical pixel changed. The software menu's 1707×960 top
canvas is unchanged. Cache the rotation/scaling coordinates and project
small damage rectangles into the native buffer. Include each back buffer's
missed damage as before; initialize both buffers after reopen/blank/restore.
Keep the existing exact full projection for first-frame and broad changes
(75% or more of logical area). Unrotated/natively-sized panels retain
their existing damage-copy path.

Run make prepare, then tests/test-duo-menu-scanout.sh for host parity and
copy-time measurements. The old full path is included as an independent
reference test only. Test cases cover narrow/large damage, separate damage
accumulated by two buffers, four rotations, native and scaled panels,
downsampling, padded stride and blank/reconfigure. This test does not
measure panel refresh or real device menu frame pacing.

Do not infer touch scrolling from this change: the existing Duo list input
differs from the later RG DS fork. Touch behavior is a separate decision.
