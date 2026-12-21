#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Exact official .11 frontend + public UI compile, full link, and guarded
# QEMU entry. No emulator core, real graphics device, game, or installation.
set -eu
umask 077
[ "$#" = 8 ] || { echo "usage: $0 official-v0211-archive scratch stock-root A73-CC A73-CXX QEMU drm-include-root distro-include-root" >&2; exit 2; }
[ ! -e /dev/dri ] && [ ! -e /dev/kgsl-3d0 ] && [ ! -e /dev/mali0 ] || exit 2
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
repo="$base/../.."; duo="$repo/overlay/buildroot/package/peel-duo-display-test/files"
stock=$(realpath -- "$3"); cc=$(realpath -- "$4"); cxx=$(realpath -- "$5"); qemu=$(realpath -- "$6")
drm=$(realpath -- "$7"); dev=$(realpath -- "$8")
"$base/plan-stock-cache.py" freedreno-gles "$stock" >/dev/null
: "${GLES_EGL_CFLAGS:?supply verified Khronos EGL/GLES3 development headers}"
stage=$("$base/prepare-graphics-qa.py" "$1" "$2")
src="$stage/front"
abi="$stage/core/externals/libretro-common/libretro-common/include"
c_inc="-I$drm -I$drm/libdrm -I$dev -I$dev/freetype2 -I$dev/aarch64-linux-gnu"
build_front() {
    "$cc" -march=armv8-a -mtune=cortex-a73 -O2 -std=gnu11 -fPIC $GLES_EGL_CFLAGS $c_inc \
        -I"$src" -I"$stage/standalone/play-card" -I"$stage/zest" -I"$stage/zest/light" \
        -I"$stage/core/externals/xxHash" -I"$abi" -c "$src/$1" -o "$stage/$2"
}
build_front peel.c peel-a73.o
build_front peel-link-qa.c peel-link-qa-a73.o
"$cc" -march=armv8-a -mtune=cortex-a73 -std=c11 -O2 -Wall -Wextra -Werror \
    -c "$base/qa-front-link-gate.c" -o "$stage/link-gate-a73.o"
for n in duo-peel-compose duo_blit; do
    "$cc" -march=armv8-a -mtune=cortex-a73 -std=c11 -O2 $GLES_EGL_CFLAGS $c_inc \
         -c "$duo/$n.c" -o "$stage/$n-a73.o"
done
"$cc" -march=armv8-a -mtune=cortex-a73 -std=gnu11 -O2 $GLES_EGL_CFLAGS $c_inc -I"$src/zest" -I"$stage/zest" \
    -c "$stage/zest/light/framegen.c" -o "$stage/framegen-a73.o"
for n in card rooms keyboard; do
    "$cxx" -march=armv8-a -mtune=cortex-a73 -std=c++20 -Os $c_inc -I"$stage/core/externals" \
        -I"$stage/core/externals/fmt/include" -I"$stage/core/src" \
        -c "$stage/standalone/play-card/$n.cpp" -o "$stage/$n-a73.o" >"$stage/$n-build.log" 2>&1 ||
        { cat "$stage/$n-build.log" >&2; exit 4; }
done
exe="$stage/peel-v0211-duo-link-proof-a73"
"$cxx" -march=armv8-a -mtune=cortex-a73 \
    "$stage/peel-link-qa-a73.o" "$stage/link-gate-a73.o" "$stage/duo-peel-compose-a73.o" \
    "$stage/duo_blit-a73.o" "$stage/framegen-a73.o" "$stage/card-a73.o" "$stage/rooms-a73.o" "$stage/keyboard-a73.o" \
    -Wl,-z,defs,-rpath-link,"$stock/usr/lib:$stock/lib" -L"$stock/usr/lib" \
    -l:libEGL.so.1 -l:libGLESv2.so.2 -l:libgbm.so.1 -l:libdrm.so.2 -l:libasound.so.2 -l:libpng16.so.16 \
    -l:libfreetype.so.6 -l:libzstd.so.1 -ldl -lm -pthread -o "$exe"
readelf -h "$exe" | grep 'Machine:.*AArch64' >/dev/null
readelf -d "$exe" >"$stage/link-abi.log"
if grep -Ei 'Mali|RPATH|RUNPATH' "$stage/link-abi.log"; then exit 5; fi
nm -D "$exe" | grep -Eq ' U drmModeAtomicCommit( |$)'
mkdir "$stage/scratch-home" "$stage/software-cache"
run() {
    have=0; label=$1; want=$2; shift 2
    env -i PATH=/usr/bin:/bin HOME="$stage/scratch-home" XDG_CONFIG_HOME="$stage/scratch-home" \
      XDG_DATA_HOME="$stage/scratch-home" timeout 10s "$qemu" -strace -cpu cortex-a72 -L "$stock" \
      -E LD_BIND_NOW=1 -E LD_LIBRARY_PATH="$stock/usr/lib:$stock/lib" "$exe" "$@" \
      >"$stage/$label.out" 2>"$stage/$label.trace" || have=$?
    [ "$have" = "$want" ]
}
run good 0 --duolite-front-link-proof
run none 64
run fake_content 64 not-a-core.so not-a-game.synthetic
run extra 64 --duolite-front-link-proof not-a-game.synthetic
run hardware 64 --hardware-offscreen
grep -Fx 'PEEL0211_DUO_FRONT_LINK_OK original_entry=disabled physical_adreno=not_tested' "$stage/good.out"
for n in none fake_content extra hardware; do
    grep -Fq 'PEEL0211_DUO_FRONT_LINK_DENIED no_game_or_device_entry' "$stage/$n.trace"
done
if grep -Eh '"/dev/(dri|input|snd|mali)|not-a-(core|game)| (socket|connect|ioctl)\(' "$stage/"*.trace |
    grep -Ev '^[0-9]+ ioctl\(1,TCGETS,0x[0-9a-f]+\) = -1 errno=25 \(Inappropriate ioctl for device\)$'; then exit 6; fi
[ -z "$(find "$stage/scratch-home" -mindepth 1 -print -quit)" ]

"$base/emit-graphics-fixture.py" "$src/peel.c" "$stage/graphics-fixture.c"
hostlibs=${GLES_EGL_LIBS:--l:libEGL.so.1 -l:libGLESv2.so.2}
"${CC:-cc}" $GLES_EGL_CFLAGS -std=c11 -Wall -Wextra -Werror -I"$duo" -I"$abi" \
    "$stage/graphics-fixture.c" "$duo/duo_blit.c" "$duo/duo-peel-compose.c" $hostlibs -ldl -o "$stage/graphics-fixture"
"${CC:-cc}" $GLES_EGL_CFLAGS -std=c11 -Wall -Wextra -Werror -I"$abi" -fPIC -shared "$duo/pattern.c" $hostlibs \
    -o "$stage/pattern.so"
env -i PATH=/usr/bin:/bin HOME="$stage/scratch-home" LIBGL_ALWAYS_SOFTWARE=1 MESA_SHADER_CACHE_DIR="$stage/software-cache" \
    "$stage/graphics-fixture" "$stage/pattern.so" >"$stage/graphics-fixture.log"
grep -F 'surfaceless GLES: llvmpipe' "$stage/graphics-fixture.log"
grep -Fx 'PEEL0211_GRAPHICS_CALLBACK_OK exact_frontend=yes synthetic_frames=2 physical_adreno=not_tested' "$stage/graphics-fixture.log"
sha256sum "$exe"
printf 'PASS complete A73 frontend link, 4 startup denials and exact synthetic Duo graphics callbacks. Private output: %s\n' "$stage"
