#!/bin/sh
# SPDX-License-Identifier: MIT
# Compile only the frontend, two-output probe and synthetic test Libretro core.
set -eu
files=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
src=$(realpath "${1:?require exact Peel source tree}")
out=$(realpath -m "${2:?require build output directory}")
mkdir -p "$out"
tmp=$(mktemp -d "$out/work.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1797559680
CC=${CC:-cc}
CXX=${CXX:-c++}
PYTHON=${PYTHON:-python3}
PC=${PKG_CONFIG:-pkg-config}
cflags=$($PC --cflags egl glesv2 gbm libdrm freetype2 alsa libpng)
libs=$($PC --libs egl glesv2 gbm libdrm freetype2 alsa libpng)
# Keep the full source input untouched: apply only recorded frontend diffs.
# relative includes in the frontend expect both root state and standalone/state.
cp -R "$src/front" "$tmp/front"
ln -s "$src/standalone/state" "$tmp/state"
mkdir "$tmp/standalone" "$tmp/zest"
ln -s "$src/standalone/state" "$tmp/standalone/state"
patch --batch --fuzz=0 -d "$tmp/front" -p1 < "$src/standalone/play-card/front.patch"
for f in "$files"/patches/*.patch; do patch --batch --fuzz=0 -d "$tmp/front" -p1 < "$f"; done
cp "$files/duo_touch.h" "$files/duo-route.h" "$files/duo-peel-compose.h" "$tmp/front/"
for f in "$src"/zest/light/*.comp; do
    "$PYTHON" -c 'import json,pathlib,sys; print(json.dumps(pathlib.Path(sys.argv[1]).read_text()))' "$f" > "$tmp/zest/$(basename "$f" .comp).inc"
done
inc="$src/core/externals/libretro-common/libretro-common/include"
arch="-march=armv8-a -mtune=cortex-a73"
repro="-ffile-prefix-map=$src=peel-source -ffile-prefix-map=$tmp=peel-build -ffile-prefix-map=$files=duo-patches"
$CC ${CPPFLAGS:-} ${CFLAGS:-} $arch $repro -std=gnu11 -O2 $cflags -I"$src/standalone/play-card" -I"$src/zest" -I"$src/core/externals/xxHash" -I"$inc" -c "$tmp/front/peel.c" -o "$tmp/peel.o"
$CC ${CPPFLAGS:-} ${CFLAGS:-} $arch $repro -std=c11 -O2 $cflags -c "$files/duo-peel-compose.c" -o "$tmp/compose.o"
$CC ${CPPFLAGS:-} ${CFLAGS:-} $arch $repro -std=c11 -O2 $cflags -c "$files/duo_blit.c" -o "$tmp/blit.o"
$CXX ${CPPFLAGS:-} ${CXXFLAGS:-} $arch $repro -std=c++17 -Os -c "$src/standalone/play-card/card.cpp" -o "$tmp/card.o"
$CXX ${CPPFLAGS:-} ${CXXFLAGS:-} $arch $repro -std=c++20 -Os -I"$src/core/src" -I"$src/core/externals/fmt/include" -c "$src/standalone/play-card/keyboard.cpp" -o "$tmp/keyboard.o"
$CXX ${CPPFLAGS:-} ${CXXFLAGS:-} $arch $repro -std=c++17 -Os -I"$src/core/externals" -c "$src/standalone/play-card/rooms.cpp" -o "$tmp/rooms.o"
$CC ${CPPFLAGS:-} ${CFLAGS:-} $arch $repro -Os -I"$tmp/zest" -I"$src/zest" -c "$src/zest/light/framegen.c" -o "$tmp/framegen.o"
$CXX ${LDFLAGS:-} "$tmp/peel.o" "$tmp/compose.o" "$tmp/blit.o" "$tmp/card.o" "$tmp/keyboard.o" "$tmp/rooms.o" "$tmp/framegen.o" $libs -ldl -lm -pthread -o "$out/peel-duo-display"
$CC ${CPPFLAGS:-} ${CFLAGS:-} $arch $repro -std=gnu11 -O2 $cflags ${LDFLAGS:-} "$files/probe_adreno.c" "$tmp/blit.o" $libs -ldl -lm -pthread -o "$out/peel-duo-display-probe"
$CC ${CPPFLAGS:-} ${CFLAGS:-} $arch $repro -std=c11 -O2 $cflags ${LDFLAGS:-} -I"$inc" -shared -fPIC "$files/pattern.c" -lGLESv2 -o "$out/peel-duo-display-pattern.so"
