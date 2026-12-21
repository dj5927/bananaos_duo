#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# No native firmware install, device access, stock app or game launch.
set -eu
umask 077
[ "$#" -eq 5 ] || { echo "usage: $0 official-v0211-archive scratch exact-stock-root absolute-A73-CC absolute-QEMU" >&2; exit 2; }
[ ! -e /dev/dri ] && [ ! -e /dev/kgsl-3d0 ] && [ ! -e /dev/mali0 ] || exit 2
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
repo="$base/../.."
stock=$(realpath -- "$3"); qemu=$(realpath -- "$5"); cross=$(realpath -- "$4")
stage=$("$base/prepare-input-qa.py" "$1" "$2")
p="$stage/core/externals/libretro-common/libretro-common/include"
duo="$repo/overlay/buildroot/package/peel-duo-display-test/files"
compile() {
    cc=$1; target=$2; shift 2
    "$cc" -std=c11 -O2 -Wall -Wextra -Werror "$@" -I"$stage" -I"$p" -I"$duo" -I"$stage/standalone/play-card" \
        "$base/test-v0211-input.c" -Wl,-z,defs -lm -o "$target"
}
compile "${CC:-cc}" "$stage/input-host"
compile "$cross" "$stage/input-a73" -march=armv8-a -mtune=cortex-a73
"$stage/input-host" >"$stage/host.log"
env -i PATH=/usr/bin:/bin timeout 10s "$qemu" -strace -cpu cortex-a72 -L "$stock" \
    -E LD_BIND_NOW=1 -E LD_LIBRARY_PATH="$stock/usr/lib:$stock/lib" "$stage/input-a73" >"$stage/a73.log" 2>"$stage/a73.trace"
cmp "$stage/host.log" "$stage/a73.log"
grep -Fx 'PEEL0211_INPUT_OK cases=27 official_cstick=yes lower_touch_callback=yes physical_io=not_tested' "$stage/a73.log"
if grep -E '"/dev/(dri|input|snd|mali)| (socket|connect)\(' "$stage/a73.trace"; then exit 9; fi

gles=$("$base/plan-stock-cache.py" freedreno-gles "$stock")
turnip=$("$base/plan-stock-cache.py" turnip-vulkan "$stock")
[ "$gles" != "$turnip" ]
[ "$gles" = "$("$base/plan-stock-cache.py" freedreno-gles "$stock")" ]
if "$base/plan-stock-cache.py" mali-panfrost "$stock" >/dev/null 2>&1; then exit 8; fi
printf 'PEEL0211_CACHE_PLAN_OK separate_stock_gles_and_turnip=yes mali_rejected=yes writes=no\n'

mkdir "$stage/gles-software-cache" "$stage/home"
for label in cold warm; do
    env -i PATH=/usr/bin:/bin HOME="$stage/home" \
        GLES_EGL_CFLAGS="${GLES_EGL_CFLAGS:-}" GLES_EGL_LIBS="${GLES_EGL_LIBS:--l:libEGL.so.1 -l:libGLESv2.so.2}" \
        MESA_SHADER_CACHE_SHOW_STATS=true MESA_SHADER_CACHE_DIR="$stage/gles-software-cache" \
        sh "$repo/tests/run-peel-duo-pattern-startup.sh" "$p" >"$stage/mesa-$label.log" 2>&1
    grep -F 'surfaceless GLES: llvmpipe' "$stage/mesa-$label.log"
    grep -F 'PASS: synthetic plugin load, two frames, lower input, oriented first output, teardown' "$stage/mesa-$label.log"
    grep -E 'disk shader cache:[[:space:]]*hits = [0-9]+, misses = [0-9]+' "$stage/mesa-$label.log"
done
coldmiss=$(sed -nE 's/.*disk shader cache: *hits = [0-9]+, misses = ([0-9]+).*/\1/p' "$stage/mesa-cold.log")
warmmiss=$(sed -nE 's/.*disk shader cache: *hits = [0-9]+, misses = ([0-9]+).*/\1/p' "$stage/mesa-warm.log")
[ "$coldmiss" -gt 0 ] && [ "$warmmiss" -eq 0 ]
printf 'PEEL0211_GLES_SOFTWARE_CACHE_OK cold_misses=%d warm_misses=%d physical_adreno=not_tested\n' "$coldmiss" "$warmmiss"
printf 'Private output: %s\n' "$stage"
