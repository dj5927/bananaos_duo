# Duo Lite: single-track PCE-CD ISO

The PC Engine CD shelf now scans `.iso` case-insensitively via the existing
scanner. It still launches the original path using `mednafen_pce_fast`. The
core accepts a single 2048-byte MODE1 data track with the PC Engine IPL
signature (sector 1, byte 32) or an ISO-9660 primary volume descriptor.
Geometry-only matches and mislabeled raw images fail without falling through
to HuCard handling. An M3U can reference a supported ISO.

A lone ISO cannot carry CD audio, pregap positions, or mixed-mode track
layout. Use the original CUE/complete tracks or CHD for those games, and
keep using a legitimate user-provided System Card BIOS as before. No
content files or save paths are rewritten.

Source: existing GPL-2.0 Beetle PCE Fast core at
`2e08e70fdb558ad865b738d48ffab5b03c4716e7`, existing Buildroot package.
Verification:
- `python3 -B tests/test-pce-cd-iso-registry.py build/source` verifies the
  actual final Duo registry and scopes the change to the PC Engine CD shelf.
- Compile `tests/pce-cd-iso-smoke.c` with the core SDK headers and link it
  with the same object list as the core, without shared-object-only linker
  mode or symbol export restrictions. Run `sh tests/test-pce-cd-iso.sh` with
  the executable, or with the emulator command and executable for AArch64.
  The tests use a synthetic zero-byte-pattern System Card stand-in only to
  exercise loading, never to execute firmware. No game or vendor assets
  are used. Tests compare raw sector payloads against the existing CUE path
  in both cache modes and reject invalid images through the Libretro API.

Verified AArch64 compile/link and Cortex-A72 QEMU loading; no Duo hardware,
real commercial games or complete firmware release are implied.
