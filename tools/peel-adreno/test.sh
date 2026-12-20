#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
out=${1:?give an output directory}
mkdir -p -- "$out"
out=$(realpath -- "$out")
export TMPDIR="$out"
common=(-Wall -Wextra -Werror -std=c11 -O2)
gcc "${common[@]}" duo_blit.c test_duo_blit.c -lEGL -lGLESv2 -o "$out/test-host"
EGL_PLATFORM=surfaceless LIBGL_ALWAYS_SOFTWARE=1 "$out/test-host"
sh test-env.sh
gcc -Wall -Wextra -Werror -std=c11 -O2 test_duo_touch.c -o "$out/test-touch"
"$out/test-touch"
gcc "${common[@]}" -I/usr/include/libdrm duo_blit.c probe_adreno.c -lEGL -lGLESv2 -lgbm -ldrm -o "$out/probe-host"
r=0; "$out/probe-host" /dev/dri/card0junk || r=$?
test "$r" -eq 2
aarch64-linux-gnu-gcc "${common[@]}" duo_blit.c test_duo_blit.c -lEGL -lGLESv2 -o "$out/test-aarch64"
aarch64-linux-gnu-gcc "${common[@]}" -I/usr/include/libdrm duo_blit.c probe_adreno.c -lEGL -lGLESv2 -lgbm -ldrm -o "$out/peel-duo-adreno-probe"
file "$out/peel-duo-adreno-probe"
aarch64-linux-gnu-objdump -p "$out/peel-duo-adreno-probe" | grep -E 'NEEDED|GLIBC_'
