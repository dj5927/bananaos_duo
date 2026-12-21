#!/bin/sh
# Use only the stock Duo runtime and synthetic audio. Never opens a physical audio device.
# Usage: run.sh ABS_UI_SOURCE ABS_AARCH64_CXX ABS_QEMU ABS_STOCK_ROOT ABS_ALSA_INCLUDE
set -eu
[ "$#" -eq 5 ] || { echo "usage: $0 ABS_UI_SOURCE ABS_AARCH64_CXX ABS_QEMU ABS_STOCK_ROOT ABS_ALSA_INCLUDE" >&2; exit 2; }
for path do case "$path" in /*) ;; *) exit 2;; esac; done
ui=$1 cxx=$2 qemu=$3 stock=$4 alsa=$5
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
test -f "$stock/usr/lib/libasound.so.2"
test -f "$ui/assets/rnds/sounds/scroll.wav"
build() {
    "$cxx" -O2 -std=c++17 -DBANANA_ALSA -I"$ui/src" -I"$ui/rnds" -I"$alsa" \
        "$here/$1-smoke.cpp" "$ui/src/$2.cpp" -L"$stock/usr/lib" \
        "-Wl,-rpath-link,$stock/usr/lib:$stock/lib" -l:libasound.so.2 -lpthread -o "$tmp/$1"
}
run() {
    timeout 10s "$qemu" -cpu cortex-a72 -L "$stock" \
        -E "LD_LIBRARY_PATH=$stock/usr/lib:$stock/lib" -E "ALSA_CONFIG_PATH=$tmp/$1.conf" "$tmp/$@"
}
build pcm sound
build mic mic_test
cat > "$tmp/pcm.conf" <<CONF
pcm.duonull { type null }
pcm.!default { type file slave.pcm duonull file "$tmp/capture.raw" format raw }
CONF
cat > "$tmp/mic.conf" <<CONF
pcm.duonull { type null }
pcm.duoin { type file slave.pcm duonull file "/dev/null" infile "$tmp/test-mic-input.raw" format raw }
pcm.duoout { type file slave.pcm duonull file "$tmp/test-mic-output.raw" format raw }
pcm.!default { type asym playback.pcm duoout capture.pcm duoin }
CONF
python3 - "$tmp" <<'PY'
from pathlib import Path
import struct, sys
(Path(sys.argv[1]) / "test-mic-input.raw").write_bytes(struct.pack("<hh", 1000, -1000) * 240_000)
PY
run pcm "$ui/assets/rnds/sounds"
run mic
python3 - "$tmp" <<'PY'
from pathlib import Path
import struct, sys
work = Path(sys.argv[1])
def samples(name):
    return tuple(value for (value,) in struct.iter_unpack("<h", (work / name).read_bytes()))
click = samples("capture.raw")
assert len(click) > 480 and sum(x != 0 for x in click) > 100
mic = samples("test-mic-output.raw")
assert len(mic) == 480_000, len(mic)
expected = (1000, 1000, -1000, -1000) * 120_000
assert mic == expected
print("Stock ALSA: non-silent menu PCM and exact synthetic mono capture-to-stereo playback passed")
PY
