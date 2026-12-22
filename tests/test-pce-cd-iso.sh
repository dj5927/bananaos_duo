#!/bin/sh
# Call with a native smoke executable or with its QEMU command followed by
# the AArch64 executable. Fixture files are synthetic, private, and removed.
set -eu
ROOT=$(mktemp -d)
trap 'rm -r -- "$ROOT"' EXIT HUP INT TERM
python3 -B - "$ROOT" <<'PY'
import pathlib, sys
r = pathlib.Path(sys.argv[1])
iso = bytearray(i % 239 for i in range(24*2048))
iso[16*2048:16*2048+7] = b"\x01CD001\x01"
(r / '공백 있는 Track.ISO').write_bytes(iso)
(r / 'reference.cue').write_text('FILE "공백 있는 Track.ISO" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n')
(r / 'disc-list.m3u').write_text('공백 있는 Track.ISO\n')
ipl = bytearray(24*2048)
ipl[2080:2103] = b'PC Engine CD-ROM SYSTEM'
(r / 'pce-ipl.iso').write_bytes(ipl)
raw = bytearray(128*2352)  # divisible by 2048 as well as 2352
raw[:12] = bytes([0] + [255]*10 + [0])
raw[2080:2103] = b'PC Engine CD-ROM SYSTEM'  # raw sync must take precedence
(r / 'raw-2352.iso').write_bytes(raw)
(r / 'misaligned.iso').write_bytes(iso[:-1])
(r / 'unrecognized.iso').write_bytes(bytes(24*2048))
# Empty synthetic instruction store only to satisfy firmware file I/O;
# the smoke never executes it. No vendor firmware or user BIOS read.
(r / 'syscard3.pce').write_bytes(bytes(8192))
PY
"$@" "$ROOT" through-sector
"$@" "$ROOT" through-core
